"""Actual Vulkan trials. Lock choice before generating any fresh test references."""
from common import *
from player import Player,timing,fingerprint,track
import subprocess,statistics,platform
from evaluate import dilation
FRAMES=['flow03','flow08','flow12','flow17','flow22','flow28','flow33','flow38','flow42','flow47',
        'cross13_-23','cross16_23','power0','power5','gloss-28','gloss14','gloss28','seal16_3','seal17_7']
WEIGHTS=dict(gloss=.46,peak=.19,lip=.18,roi=.12,edge=.05)
def status():
    return subprocess.check_output(['nvidia-smi','--query-gpu=clocks.sm,clocks.mem,utilization.gpu,memory.used','--format=csv,noheader'],text=True).strip()
def inputs(folder,row):
    path=folder/(row['name']+'.exr')
    A,_=layers(path)
    assert digest(path)==row['hash']
    m=footprint(A)
    X,Y,Z=[A['Position.'+k]*1000 for k in 'XYZ']
    codes=A['Object Index.X']
    mask=((codes==1)&(abs(X-.5)<26)&(abs(Z-746)<19)&(Y<-65))|((codes>=2)&(codes<=5))|(codes==7)
    mask|=(codes==6)&(abs(X-.5)<26)&(abs(Z-746)<20)&(Y<-52)
    target=spec(A)
    bright=m&(target.mean(2)>=np.percentile(target[m].mean(1),90))
    edge=dilation(m,2)&dilation(~m,2)&mask
    pose=[row[k] for k in ('i','j','t','yaw','phi','gain')]
    return dict(name=row['name'],pose=pose,roi=mask,lip=m,peak=bright,edge=edge,
                target=target.copy(),ref=A['Combined'][...,:3].copy())

def compare(p,inputs,save=None):
    pix=np.empty((480,640,4),'<f4')
    records=[]
    for item in inputs:
        p.render(item['pose'],dst=pix.ctypes.data)
        assert np.isfinite(pix).all()
        name=item['name']
        rgb=pix[:,:,:3]
        if save:
            from evaluate import write_exr
            write_exr(save/(name+'.exr'),rgb)
        err=np.mean(np.abs(rgb-item['ref']),axis=2)
        record={k:float(err[item[k]].mean()) for k in ('roi','lip','edge')}
        record['negative']=int((rgb[item['roi']]<0).sum())
        record['empty']=int((pix[...,3][item['roi']]==0).sum())
        p.render(item['pose'],mode=3,dst=pix.ctypes.data)
        assert np.isfinite(pix).all()
        err=np.mean(np.abs(rgb-item['target']),axis=2)
        record.update(name=name,gloss=float(err[item['lip']].mean()),peak=float(err[item['peak']].mean()))
        records.append(record)
    return records
def avg(rows):
    return {k:float(np.mean([r[k] for r in rows])) for k in WEIGHTS}
def quality(values,base):
    return sum(w*values[k]/base[k] for k,w in WEIGHTS.items())
def run(pool,out):
    checked_dir(out)
    f=x/'Base01'
    meta=read(f/'controls.json')
    scene=(f/'scene.bin').read_bytes()
    assert sha(scene)==meta['scene_sha256']
    variants=read(pool/'programs.json')
    plan={r['name']:r for r in read(p3/'Trial02/scores.json')['rows']}
    assert not set(FRAMES)&set(read(x/'Samples/inputs.json'))
    tests=[inputs(p3/'Light03',plan[n]) for n in FRAMES]
    bridge=p3/'VK02'
    frag=(bridge/'frag.spv').read_bytes()
    rule=dict(quality=WEIGHTS,timing_weight=.025,p95_saturation=2.,discard='negative or uncovered in ROI',
              test_names=FRAMES,source=digest(Path(__file__)),pool=digest(pool/'programs.json'))
    store(out/'rule.json',rule)
    table={}
    rng=np.random.default_rng(33)
    for name in rng.permutation(list(variants)).tolist():
        code=(pool/name/'vert.spv').read_bytes()
        assert sha(code)==variants[name]['spv']
        before=status()
        with Player(meta,scene,bridge/'draw.dll',code,frag) as p:
            runs=[timing(p,222,48) for _ in range(3)]
            p95=statistics.median(r['p95'] for r in runs)
            after=status()
            rows=compare(p,tests)
        store(out/(name+'.json'),dict(runs=runs,rows=rows))
        table[name]=dict(metrics=avg(rows),p95=p95,before=before,after=after,spv=sha(code),
                         rejects=sum(r['negative']+r['empty'] for r in rows))
        print(name,round(p95,4),round(table[name]['metrics']['gloss'],7),table[name]['rejects'],flush=True)
    base=table['p03']
    typical=statistics.median(v['p95'] for v in table.values())
    for name,r in table.items():
        r['quality']=quality(r['metrics'],base['metrics'])
        r['cost']=min(2,r['p95']/typical)
        r['objective']=r['quality']+.025*r['cost']
    valid=[k for k in table if not table[k]['rejects']]
    best=min((k for k in valid if k.startswith('s')),key=lambda k:table[k]['objective'])
    top=min(valid,key=lambda k:table[k]['objective'])
    store(out/'lock.json',dict(table=table,median_p95=typical,rule=digest(out/'rule.json'),
          programs=digest(pool/'programs.json'),scene=sha(scene),top=top,search=best,
          finalists=list(dict.fromkeys(['manual','fit','p03',best,'s0_soft','s0_prior']))))
    print('locked',best,top)
if __name__=='__main__':run(x/sys.argv[1],x/sys.argv[2])

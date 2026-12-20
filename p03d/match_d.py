from fit_d import *
import ctypes as C
from player import load,fingerprint
import shutil
base=x/'Release01'
meta=read(base/'controls.json')
def scene(name):
    b=bytearray((base/'scene.bin').read_bytes())
    assert sha(b)==meta['scene_sha256']
    if name!='p03':
        info=read(D/name/'params.json')
        pos=0
        for key,size in meta['sizes'].items():
            if key in ('wet','views'):
                buf=(D/name/key).read_bytes()
                assert len(buf)==size and sha(buf)==info[key]
                b[pos:pos+size]=buf
            pos+=size
    return bytes(b)
def shader_dir(n):return base if n=='p03' else D/n
def tests(root,names):
    out=[]
    for name in names:
        m=read(root/(name+'.json'))
        out.append(inputs(root,dict(name=name,i=m['start'],j=m['end'],t=m['fraction'],yaw=m['yaw'],phi=m['lighting'],gain=m['gain'],hash=m['exr_sha256'])))
    return out
def assess(p,ts,save=None):
    rows=compare(p,ts,save)
    assert not sum(a['empty']+a['negative'] for a in rows)
    pix=np.empty((480,640,4),'<f4')
    last=None;delta=[]
    for t in ts:
        p.render(t['pose'],mode=3,dst=pix.ctypes.data)
        err=pix[:,:,:3]-t['target']
        if last is not None:
            m=prev&t['lip']
            assert m.any()
            delta.append(float(abs(err[m]-last[m]).mean()))
        prev=t['lip'];last=err
    return dict(**avg(rows),temporal=float(np.mean(delta)),rows=rows,delta=delta)
def measure(n,ts):
    code=(shader_dir(n)/'vert.spv').read_bytes()
    with Player(meta,scene(n),x/'Stamp01/single.dll',code,(base/'frag.spv').read_bytes()) as p:
        runs=[timing(p,444,74) for _ in range(3)]
        assert p.copies==0
        q=p.lib.batch_ns;q.argtypes=[C.c_void_p,C.c_uint32]
        a=np.empty(p.count,'<f8')
        assert q(a.ctypes.data,p.count)==0 and np.all(a>0)
        gpu=np.quantile(a.reshape(3,-1)[:,74:]*1e-6,.95,axis=1,method='inverted_cdf')
        details=assess(p,ts)
        stats=dict(**details,gpu=float(np.median(gpu)),times=gpu.tolist(),wall=[r['p95'] for r in runs],spv=sha(code))
        store(D/(n+'.json'),stats)
        return {k:v for k,v in stats.items() if k not in ('rows','delta')}
def seal(n,slot):
    out=checked_dir(D/slot)
    for f in ['player.py','draw.dll','msaa.dll','frag.spv']:shutil.copyfile(base/f,out/f)
    for f in ['vert.spv','formula.vert']:
        src=shader_dir(n)/('vert.vert' if f=='formula.vert' and n!='p03' else f)
        shutil.copyfile(src,out/f)
    b=scene(n)
    (out/'scene.bin').write_bytes(b)
    store(out/'controls.json',dict(meta,scene_sha256=sha(b)))
    store(out/'structure.json',dict(candidate=n,lock=digest(D/'lock.json'),parameters=read(base/'structure.json' if n=='p03' else D/n/'params.json')))
    with Player(meta,b,out/'draw.dll',(out/'vert.spv').read_bytes(),(out/'frag.spv').read_bytes()) as p:checks=fingerprint(p)
    store(out/'manifest.json',dict(format='ASR-03C-v1',files={f.name:digest(f) for f in out.iterdir()},checks={'0':checks}))
def main():
    rule=dict(peak=.32,temporal=.25,gloss=.20,roi=.08,lip=.10,gpu=.05)
    store(D/'rule.json',rule)
    ts=tests(p3/'Light03',[f'flow{i:02}' for i in range(48)])
    rr={}
    def add(n):
        r=rr[n]=measure(n,ts)
        r['score']=sum(v*r[k]/rr['p03'][k] for k,v in rule.items())
        print(n,r['score'],r['gpu'],flush=True)
    names=['raw1','raw2','raw3','raw4','half','key','halfMix','keyMix']
    add('p03')
    for n in np.random.default_rng(20).permutation(names).tolist():add(n)
    # Actual composite fitness feeds back into the next generation.
    parent=min(names,key=lambda n:rr[n]['score'])
    ops=read(D/parent/'params.json')['ops']
    seen={tuple(sorted(map(term,read(D/n/'params.json')['ops']))) for n in names}
    fit=Fit()
    for i,t in enumerate([['n','v+l',1,'half'],['n','l',1,'key'],['n','v',1,1],['l','n+v',1,1]]):
        child=[k for k in ops if k!=t] if t in ops else ops+[t]
        key=tuple(sorted(map(term,child)))
        if key and key not in seen:
            seen.add(key)
            n='child'+str(i);fit.build(n,child);add(n)
    rank=sorted(rr,key=lambda n:rr[n]['score'])
    best=next(n for n in rank if n!='p03')
    store(D/'lock.json',dict(top=rank[0],best=best,parent=parent,rule=rule,table=rr,scene=sha(scene(best)),source=digest(Path(__file__))))
    seal(best,'Candidate')
    print(rank)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main()

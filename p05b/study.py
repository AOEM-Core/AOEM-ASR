"""Offline selection, sealing and independent reference evaluation."""
import shutil,ctypes as C
from run import *
from compile_b import x,p3,here,checked_dir,store,digest,layers,np
from evaluate import write_exr
from motion import schedule

def regions(a):
    index=a['Object Index.X']
    face=index>0
    interior=np.zeros_like(face)
    interior[1:-1,1:-1]=np.logical_and.reduce([face[y:y+1078,x:x+1918] for x in range(3) for y in range(3)])
    z=a['Position.Z']*1000
    u=abs(a['Position.X']*1000-.5)
    skin=index==1
    return dict(face=face,forehead=skin&(z>840)&(u<53),nose=skin&(z>758)&(z<786)&(u<15),
        lower=skin&(z>744)&(z<776)&(u>23)&(u<49),chin=skin&(z<726)&(z>705)&(u<22),
        mouth=face&(u<23)&(z>726)&(z<756),eyes=face&(u>12)&(u<41)&(z>790)&(z<810),
        skin=skin,lips=skin&(u<21)&(z>730)&(z<754),edge=face&~interior,globe=index==8)

def measure(rgb,target,masks):
    e=rgb-target
    err=abs(e).mean(2)
    result={k:float(err[m].mean()) for k,m in masks.items() if m.any()}
    m=masks['skin']
    result['bias']=float(e.mean(2)[m].mean())
    return result

def train(src,asset,build,out):
    assert read(src/'complete.json')['source_unchanged']
    pixels=np.empty((1080,1920,4),'f')
    samples=[]
    with Face(asset,build) as p:
        for name,j,k,t,y,l,seed,split,g in schedule('train')[6:]+schedule('middle'):
            a,_=layers((src if name.startswith('a') else p3/'EyeMid01')/(name+'.exr'))
            m=regions(a)
            target=a['Combined'][:,:,:3]
            row={}
            for mode,label in enumerate(MODES[:-1]):
                p.draw(p.controls((j,k,t,y,l,g),mode),pixels)
                assert np.isfinite(pixels).all()
                row[label]=measure(pixels[:,:,:3],target,m)
            samples.append(row)
            print(name,row['eye']['eyes'],row['exp']['eyes'],flush=True)
    regions_used=list(m)[:7]
    # Equal calibration-frame weights. The eye layer is evaluated in a separate ablation.
    losses={r:[float(np.mean([f[k][r] for f in samples])) for k in MODES[:8]] for r in regions_used}
    rules=[int(np.argmin(v)) for v in losses.values()]
    print(dict(zip(regions_used,[MODES[i] for i in rules])))
    # Test the movable optical layer against the same exp substrate.
    rules.append(int(sum(f['eye']['eyes']-f['exp']['eyes'] for f in samples)<0))
    for source in [asset/'face.bin',asset/'meta.json',build/'face.dll',build/'vert.spv',build/'frag.spv',
                   here/'run.py',here/'motion.py']:
        shutil.copyfile(source,out/source.name)
    store(out/'program.json',dict(rules=rules,files={f.name:digest(f) for f in out.iterdir()}))
    store(out/'selection.json',dict(regions=regions_used,rules=rules,losses=losses,programs=MODES,
                                   samples=samples,policy='min equal-weight mean absolute error',frame_count=27))

def timing(f):
    wall={k:[] for k in MODES}
    solve=[];submit=[];order=[]
    for i in [*range(10),*reversed(range(10))]:
        for j in range(-12,144):
            start=time.perf_counter_ns()
            pc=f.controls(motion(13-13*math.cos(j*math.pi/72)),i)
            end=time.perf_counter_ns()
            f.draw(pc)
            dt=time.perf_counter_ns()-start
            order.append(i if j>=0 else -1)
            if j>=0:
                wall[MODES[i]].append(dt/1e6)
                solve.append((end-start)/1e6)
                submit.append(f.lib.submit_time()/1000)
    gpu=np.zeros(f.count)
    assert f.lib.batch_ns(gpu.ctypes.data,len(gpu))==0 and not f.copies and min(gpu)>0
    def stats(a):return np.percentile(a,[50,95]).tolist()
    return dict(animation=stats(solve),submit=stats(submit),
        modes={k:dict(wall=stats(wall[k]),gpu=stats(gpu[np.array(order)==i]/1e6)) for i,k in enumerate(MODES)})

def test(src,asset,out):
    start=time.perf_counter()
    with load(asset) as f:
        init=(time.perf_counter()-start)*1000
        perf=timing(f)
        print('init',init,'timing',perf,flush=True)
        pixels=np.empty((1080,1920,4),'f')
        prev={};rows=[];noise=[]
        assert read(src/'complete.json')==dict(count=32,source_unchanged=True)
        assert read(src/'plan.json')['source_sha256']==f.meta['source']
        for i in range(27):
            name=f'b{i}'
            a,_=layers(src/(name+'.exr'))
            row=read(src/(name+'.json'))
            assert np.allclose(motion(i),[row[k] for k in ['start','end','fraction','yaw','lighting','gain']])
            target=a['Combined'][:,:,:3]
            m=regions(a)
            if (src/f'r{i}.exr').exists():
                other,_=layers(src/f'r{i}.exr')
                noise.append(measure(other['Combined'][:,:,:3],target,m))
            current={}
            for mode,label in enumerate(MODES):
                f.draw(f.controls(motion(i),mode),pixels)
                assert np.isfinite(pixels).all()
                rgb=pixels[:,:,:3];hit=pixels[:,:,3]>.5
                scores=measure(rgb,target,m)
                scores['holes']=int((m['face']&~m['edge']&~hit).sum())
                scores['iou']=float((hit&m['face']).sum()/(hit|m['face']).sum())
                err=rgb-target
                if i:
                    old,mask=prev[label]
                    scores['td']=float(np.abs((err-old)[mask&m['face']]).mean())
                prev[label]=(err,m['face'])
                current[label]=scores
                if label in ['auto','exp','eye','physical']:
                    write_exr(out/(label+'_'+name+'.exr'),np.where(hit[:,:,None],rgb,[.5,.51,.61]))
            print(i,current['auto']['eyes'],current['auto']['holes'],flush=True)
            rows.append(current)
        store(out/'scores.json',dict(timing=perf,init_ms=init,allocation=f.sizes[:4],noise=noise,rows=rows))

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    args=sys.argv[1:]
    if args[0]=='train':train(p3/args[1],x/args[2],x/args[3],checked_dir(x/args[4]))
    elif args[0]=='test':test(p3/args[1],x/args[2],checked_dir(p3/args[3]))
    else:raise ValueError()

"""Measured wall latency. No image readback, no file IO in the measured intervals."""
from runtime import *
from factor import store
import argparse,statistics,subprocess,platform
def gpu():
    return subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.used,utilization.gpu','--format=csv,noheader'],text=True).strip()
def stats(v):
    return {str(i):float(np.percentile(v,i)) for i in (0,50,95,99,100)}|{'mean':statistics.mean(v),'count':len(v)}

def arguments():
    p=argparse.ArgumentParser()
    for n in ('studio','aoem','asset','vk','out','run'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--rig',type=Path)
    p.add_argument('--anchors',type=Path)
    p.add_argument('--locked',type=Path)
    return p.parse_args()

def open_scene(args,report):
    report.update(files={f.name:digest(f) for f in Path(__file__).parent.iterdir() if f.suffix in ('.vert','.frag','.py','.cpp')},
                  system=platform.platform(),before=gpu(),precompute={},vk={})
    tic=time.perf_counter()
    mesh=Surface(args.asset,args.rig,args.anchors)
    if args.anchors:report['anchors']=digest(args.anchors/'anchors.json')
    if args.rig:report['rig']=digest(args.rig/'rig.json')
    report['load_ms']=1000*(time.perf_counter()-tic)
    tic=time.perf_counter()
    lut=material(args.studio,args.aoem,mesh.w,report['precompute'])
    report['project_ms']=1000*(time.perf_counter()-tic)
    tic=time.perf_counter()
    vk=Draw(args.vk,report['precompute']['prepare']['device_uuid'],mesh,lut,report['vk'])
    report['init_vk_ms']=1000*(time.perf_counter()-tic)
    report['ready']=gpu()
    return mesh,vk,lut

def track(frame):
    # 37 off-grid samples per segment. Light and camera oscillations are independent of the mouth.
    i=(frame//37)%6
    return (12+i,12+(i+1)%6,(frame%37)/37,27*np.sin(frame*.066),115*np.cos(frame*.043)-13)

def run(args):
    report={}
    args.out.mkdir(exist_ok=False)
    mesh,vk,lut=open_scene(args,report)
    with vk:
        for label in ['resident','simple','live']:
            group=report[label]={}
            warm=16;count=444 if label!='live' else 222
            recorded=[]
            with (projection(args.studio,args.aoem,mesh.w,1,group) if label=='live' else contextlib.nullcontext()) as project:
                if project:
                    assert group['prepare']['device_uuid']==report['vk']['device_uuid']
                    report['live_ready']=gpu()
                for q in range(-warm,count):
                    start=time.perf_counter_ns()
                    pose=track(q)
                    pc,rng,_=mesh.control(*pose)
                    coef=None
                    if project:
                        x=control(pose[-1],pc[12])[None,:]
                        coef,meta=project(x)
                    mid=time.perf_counter_ns()
                    vk.frame(pc,rng,mode=2 if label=='simple' else 0,coeff=coef)
                    end=time.perf_counter_ns()
                    row=dict(frame=q,ms=(end-start)/1e6,draw_ms=(end-mid)/1e6,control_ms=(mid-start)/1e6)
                    if project:
                        diff=float(np.max(abs(coef-x@mesh.w.T)))
                        assert diff<.035
                        row.update(execute_ms=meta['execute_ms'],wire_to_result=meta['entry_to_result_ms'],max_fp64_delta=diff,
                            upload=meta['input_upload_bytes'],read=meta['final_readback_bytes'],sequence=meta['sequence'])
                        if q==0:group['example']=meta
                    recorded.append(row)
            group.update(samples=recorded,warmup=warm,first_ms=recorded[0]['ms'],push_bytes=96 if label=='live' else 64,
                         pixel_readback_bytes=0,after=gpu())
            group['quantiles']={k:stats([s[k] for s in recorded[warm:]]) for k in recorded[0] if k not in ('frame','sequence')}
            store(args.out/(label+'.json'),group)
            print(label,group['quantiles']['ms'],flush=True)
    report['after']=gpu()
    for k in ('live','resident','simple'):
        report[k].pop('samples')
    store(args.out/'bench.json',report)

if __name__=='__main__':
    run(arguments())

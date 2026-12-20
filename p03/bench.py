"""Queue-complete resident timing, without readbacks, followed by separate bidirectional checks."""
import time,sys,subprocess
from pathlib import Path
import numpy as np
from resident import startup,read,digest
from factor import store

def status():
    return subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.used,utilization.gpu','--format=csv,noheader'],text=True).strip()

def route(k):
    i=(k//37)%6
    return 12+i,12+(i+1)%6,(k%37)/37,28*np.sin(k*.055),145*np.cos(k*.031),1+.95*np.sin(k*.074)

def bench(studio,aoem,oral,fit,build,out):
    out.mkdir(exist_ok=False)
    log=dict(before=status(),host_parameter_bytes=64,frame_readback_bytes=0,warmup=48)
    mesh,draw=startup(studio,aoem,oral,fit,build,log)
    with draw:
        log['ready']=status()
        times=[]
        for i in range(-48,666):
            t0=time.perf_counter_ns()
            pc,span,_=mesh.params(*route(i))
            t1=time.perf_counter_ns()
            draw.frame(pc,span)
            t2=time.perf_counter_ns()
            if i>=0:times.append([(t2-t0)*1.e-6,(t2-t1)*1.e-6])
        a=np.array(times)
        np.save(out/'wall_ms.npy',a)
        log.update(measured=len(times),p50_p95_p99_ms=np.percentile(a,[50,95,99],axis=0).tolist(),
                   worst_ms=a.max(0).tolist(),after=status())
        # Inspect all 15 directions, including hard-to-interpolate near-closure and exact endpoints.
        count=maximum=0;changed=0
        for i in range(12,18):
            for j in range(i+1,18):
                for q in (0,1,3,7,11,23,32,51,63,64):
                    t=q/64
                    a1=mesh.params(i,j,t,-17,35,1.25)
                    a2=mesh.params(j,i,1.-t,-17,35,1.25)
                    f=draw.frame(*a1[:2],True)
                    b=draw.frame(*a2[:2],True)
                    assert np.isfinite(f).all() and np.isfinite(b).all()
                    maximum=max(maximum,float(abs(f-b).max()))
                    changed+=int(not np.array_equal(f,b))
                    count+=1
        log.update(reverse_tests=count,reverse_diff_frames=changed,max_reverse_diff=maximum)
    store(out/'bench.json',log)
    print(log['graphics']['scene_upload'],log['p50_p95_p99_ms'],count,changed,maximum)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    bench(*map(Path,sys.argv[1:]))

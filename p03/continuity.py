"""Temporal validation only. These readbacks are excluded from the resident render benchmark."""
from pathlib import Path
import sys,numpy as np
from resident import startup,read
from factor import store

def check(studio,aoem,oral,fit,build,out):
    out.mkdir(exist_ok=False)
    log={}
    mesh,draw=startup(studio,aoem,oral,fit,build,log)
    count=0
    def image(*args,mode=0):
        nonlocal count
        count+=1
        pc,span,_=mesh.params(*args)
        pix=draw.frame(pc,span,True,mode)
        assert np.isfinite(pix).all()
        return pix[98:382,128:512,:3].copy()
    with draw:
        # Close the phase circle, including the representation change from last pair to first pair.
        frames=[]
        for k in range(385):
            i=(k//64)%6
            a=k*np.pi/192
            p=(i+12,(i+1)%6+12,k%64/64,28*np.sin(a),360*k/384,1+.90*np.sin(3*a))
            # Exactly wrap to zero, avoiding a roundoff-only offset.
            if k==384:p=(12,13,0.,0.,360.,1.)
            frame=image(*p)
            if not k:first=frame
            else:frames.append(float(np.mean(abs(frame-prev))))
            prev=frame
        log.update(intervals=len(frames),loop_max_abs=float(abs(first-prev).max()),
                   median_step_mae=float(np.median(frames)),p95_step_mae=float(np.percentile(frames,95)),
                   peak_step_mae=max(frames),peak_transition=int(np.argmax(frames)))
        # Seam test using two independently specified controls for the same endpoint.
        seams=[]
        for i in range(6):
            j=12+(i+1)%6
            for view in [-28,0,28]:
                first=image(12+i,j,1,view,-15,1.2)
                last=image(j,12+(i+2)%6,0,view,-15,1.2)
                seams.append(float(abs(first-last).max()))
        log.update(seams=len(seams),seam_max=max(seams))
        for v in (-30,0,30):
            d=image(12,12,0,v,-17,.7,mode=2)
            log.setdefault('closed_oral_pixels',[]).append(int((d[...,0]>1.5).sum()))
        # With fixed pose and lights, increasing key intensity should increase total radiance.
        power=[]
        for k in range(33):
            frame=image(13,13,0.,11,14,k/16)
            power.append(float(frame.mean()))
        log['power_sweep']=power
        log['power_monotone']=bool((np.diff(power)>0).all())
        log['diagnostic_readbacks']=count
    store(out/'continuity.json',log)
    print('Loop max',log['loop_max_abs'],'seams',max(seams),'teeth at m',log['closed_oral_pixels'],'power',log['power_monotone'])
if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))

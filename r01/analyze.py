"""Offline CPU analysis of telemetry. Includes stalls and window message handling."""
from pathlib import Path
import sys,json
import numpy as np

def analyze(path):
    with path.open() as log:
        values=log.readline().strip('# \n').split(',')
        info=dict(zip(values[::2],map(float,values[1::2])))
        cols=log.readline().strip().split(',')
        d=np.loadtxt(log,delimiter=',').T
    if not np.isfinite(d).all() or not (np.diff(d[0])>0).all():
        raise ValueError('invalid wall time or nonfinite measurements')
    def summary(a):
        return dict(zip(('p50','p95','p99','max'),np.percentile(a,[50,95,99,100]).tolist()))
    dt=np.diff(d[0])*1000
    span=float(d[0,-1]-d[0,0])
    fps=len(dt)/span
    seconds=np.histogram(d[0]-d[0,0],bins=np.arange(int(span)+1))[0]
    result=dict(info=info,frames=d.shape[1],elapsed_s=span,fps=fps,
                minimum_frames_in_full_second=int(seconds.min()),late=int((dt>16.67).sum()),
                intervals_ms=summary(dt),gpu_total_ms=summary(d[4:9].sum(axis=0)),
                parts={k:summary(a) for k,a in zip(cols[1:-1],d[1:-1])},
                pose_ids=np.unique(d[-1].astype(int)).tolist(),
                timing_pass=bool(span>=1800 and fps>=60 and np.percentile(dt,95)<=16.67))

    window=path.with_name("window.csv")
    if path.name=="soak.csv" and window.is_file():
        ts,vis,mini,w,h,ref,action=np.loadtxt(window,delimiter=",",skiprows=1,ndmin=2).T
        gap=np.diff(np.r_[0,ts,d[0,-1]])
        ok=(vis==1)&(mini==0)&(w==1920)&(h==1080)&(ref==0)
        actions=sorted(np.unique(action).tolist())
        result['window']=dict(samples=len(ts),invalid=int((~ok).sum()),max_gap_s=float(gap.max()),
                              all_actions=actions==list(range(26)))
        result['window_pass']=bool(result['timing_pass'] and ok.all() and gap.max()<1.
             and gap.min()>=-.01 and result['window']['all_actions']
             and result['pose_ids']==list(range(24)) and seconds.min()>=60
             and not path.with_name("interrupted.log").exists()
             and not path.with_name("failure.log").exists())
    return result

if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2))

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
    return dict(info=info,frames=d.shape[1],elapsed_s=span,fps=fps,
                minimum_frames_in_full_second=int(seconds.min()),late=int((dt>16.67).sum()),
                intervals_ms=summary(dt),gpu_total_ms=summary(d[4:9].sum(axis=0)),
                parts={k:summary(a) for k,a in zip(cols[1:-1],d[1:-1])},
                pose_ids=np.unique(d[-1].astype(int)).tolist(),
                timing_pass=bool(span>=1800 and fps>=60 and np.percentile(dt,95)<=16.67))

if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2))

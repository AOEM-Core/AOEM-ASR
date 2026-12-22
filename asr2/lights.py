"""Offline discrete power distribution with one guaranteed bucket per emitter."""
import numpy as np


def build(faces, positions, power):
    count=len(faces)
    bins=1<<24
    if not 0<count<=bins:raise ValueError("emitter count exceeds discrete sampler")
    peak=np.zeros(count)
    for pose in positions:
        a,b,c=pose[faces].astype(np.float64).transpose(1,0,2)
        peak=np.maximum(peak,np.linalg.norm(np.cross(b-a,c-a),axis=1))
    weights=peak*np.mean(power[faces],axis=1)
    if not np.all(np.isfinite(weights)):raise ValueError("invalid light weights")
    if not weights.any():weights.fill(1.)
    cumulative=np.cumsum(weights)
    ends=np.floor((bins-count)*(cumulative/cumulative[-1])).astype(np.int64)+np.arange(1,count+1)
    if ends[-1]!=bins or np.any(np.diff(ends)<=0):raise ValueError("invalid light intervals")
    return np.column_stack((faces,ends)).astype('<u4')

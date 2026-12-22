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
    # Balanced heap, centroid split across the longest axis. Bounds span all poses.
    centers=positions.astype(np.float64).mean(axis=0)[faces].mean(axis=1)
    lo=np.full_like(centers,np.inf)
    hi=-lo
    for pose in positions:
        lo=np.minimum(lo,pose[faces].min(axis=1))
        hi=np.maximum(hi,pose[faces].max(axis=1))
    width=1<<(count-1).bit_length()
    nodes=np.zeros((2*width,2,4),dtype='<f4')
    lookup=np.zeros(count,dtype='<u4')
    def split(ids,k):
        if k>=width:
            lookup[ids]=k
            nodes[k,1,3]=ids[0]
        else:
            axis=np.ptp(centers[ids],axis=0).argmax()
            a,b=np.array_split(ids[np.argsort(centers[ids,axis],kind='stable')],2)
            split(a,k*2)
            if len(b):split(b,k*2+1)
        lower,upper=lo[ids].min(axis=0),hi[ids].max(axis=0)
        nodes[k,0,:3]=(lower+upper)/2
        nodes[k,0,3]=weights[ids].sum()/cumulative[-1]
        nodes[k,1,0]=np.linalg.norm(upper-lower)/2
        nodes[k,1,1]=len(ids)
        if k>=width:nodes[k,1,2]=lookup[ids[0]]
    split(np.arange(count),1)
    nodes[0,0,0]=width
    records=np.column_stack((faces,ends)).astype('<u4')
    # Reverse index from lexicographic triangle ID to heap leaf.
    nodes[width:width+count,1,2]=lookup
    return np.vstack((records,nodes.reshape(-1,4).view('<u4')))

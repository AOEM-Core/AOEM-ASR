from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03c'))
from tournament import *
from calibrate import sample,fill
from search import compile_shader
D=x/'D01'
def raw(n,v,suns):
    return np.column_stack([n,np.broadcast_to(v,n.shape)]+[np.tile([*np.array(s['matrix'])[:3,2],s['energy']],(len(n),1)) for s in suns])
def collect():
    rig=np.load(p2/'Rig02/rig.npy',mmap_mode='r')[:6]
    samples=[];data={}
    for name,h in read(p3/'Fit02/fit.json')['calibration'].items():
        if not name.startswith(('anchor','side','b','fill')):continue
        file=next(d/(name+'.exr') for d in [p3/'Light03',p3/'Coat03',p2/'Run02'] if (d/(name+'.exr')).exists())
        assert digest(file)==h
        A,_=layers(file)
        meta=read(file.with_suffix('.json'));yaw=meta['yaw']
        m=footprint(A)
        n=np.stack([A['Normal.'+k][m] for k in 'XYZ'],1)
        ids=np.flatnonzero((np.linalg.norm(n,axis=1)>.99)&(n@camera(yaw)>.18))[::12]
        samples.append(np.c_[raw(n[ids],camera(yaw),meta['suns']),spec(A)[m][ids]])
        if not name.startswith(('anchor','side')):continue
        i=meta['start']-12
        r,g=A['Diffuse Color'][...,:2].transpose(2,0,1)
        X,Y,Z=[1000*A['Position.'+k] for k in 'XYZ']
        mask=np.clip((.495-g/np.maximum(.001,r))/.1,0,1)*np.clip(25-abs(X-.5),0,1)*np.clip(19-abs(Z-746),0,1)*(Y<-65)
        a,ok=sample(A,rig[i,:,:3],yaw,1,np.dstack([spec(A),mask]))
        data[f'{i}_{int(yaw)}']=np.c_[a,ok]
        data['lamps']=raw(rig[i,:1,3:],camera(yaw),meta['suns'])[0,6:]
    assert len(data)==19
    np.savez(D/'obs.npz',obs=np.concatenate(samples),rig=rig,**data)
    print(len(samples),np.concatenate(samples).shape)
if __name__=='__main__':collect()

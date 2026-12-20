"""Linear gloss and illumination observations for structure proposals. Calibration split only."""
from common import *
def run(out):
    checked_dir(out)
    S=[];G=[];K=[]
    hashes={}
    for name,h in read(p3/'Fit02/fit.json')['calibration'].items():
        root=p2/'Run02' if name.startswith('b') else (p3/'Light03' if (p3/'Light03'/(name+'.json')).exists() else p3/'Coat03')
        file=root/(name+'.exr')
        meta=read(file.with_suffix('.json'))
        assert meta['split'] in ('anchor','basis','side','isolate','gap') and digest(file)==h
        hashes[name]=h
        A,_=layers(file)
        x0,y0,z=[A['Position.'+k]*1000 for k in 'XYZ']
        m=footprint(A)&(z<759)
        v=camera(meta['yaw'])
        n=np.stack([A['Normal.'+k][m] for k in 'XYZ'],axis=1)
        good=(np.linalg.norm(n,axis=1)>.99)&(n@v>.18)
        chosen=np.where(good)[0][::5]
        n=n[chosen];g=spec(A)[m][chosen]
        V=np.clip(n@v,0,1)
        feat=[V]
        for k,lamp in enumerate(meta['suns']):
            L=np.array(lamp['matrix'])[:3,2]
            half=(L+v)/np.linalg.norm(L+v)
            feat.extend([n@L,np.clip(n@half,0,1),V*0+lamp['energy']])
        S.append(np.stack(feat,axis=1));G.append(g)
        if meta['split']=='basis':
            off,_=layers(p3/'Light03'/('fill'+name[1:]+'.exr'))
            face=(A['Object Index.X']==1)&(abs(x0-.5)<26)&(abs(z-746)<19)&(y0<-65)&(off['Object Index.X']==1)
            L=np.array(meta['suns'][0]['matrix'])[:3,2]
            n=np.stack([A['Normal.'+k][face] for k in 'XYZ'],axis=1)[::15]
            frac=(1-off['Combined'][face,:3][::15]/np.maximum(A['Combined'][face,:3][::15],.001)).mean(axis=1)
            K.append(np.c_[n@L,frac])
    s=np.concatenate(S);g=np.concatenate(G);k=np.concatenate(K)
    # Estimate broad-sun response using the 8 angular pairs with the key present and isolated.
    np.savez(out/'train.npz',s=s,g=g,k=k)
    print(s.shape,g.shape,k.shape)
    store(out/'inputs.json',hashes)
if __name__=='__main__':run(x/sys.argv[1])

from common_f import *
def run():
    old=read(OLD/'lock.json')
    names=['p03','exp','rational','continuous','multiply']
    for n in names[1:]:shutil.copytree(OLD/n,F/n)
    hashes=pins(names)
    assert hashes=={n:old['programs'][n] for n in names}
    assert read(OLD/'rule.json')['weights']==W.tolist()
    for n in names[1:3]:
        r=read(OLD/('blind_'+n+'.json'))
        a=W*(vec(r)/vec(read(OLD/'blind_p03.json'))-1)
        print(n,a*100,1+a.sum())
        for m in ['p03',n]:
            s=read(OLD/(m+'.json'))
            print(m,s['original']['motion'][:4])
    rng=np.random.default_rng(81309)
    pairs=[]
    gains=rng.permutation([.32,.6,.86,1.14,1.4,1.68])
    for k,g in enumerate(gains):
        for _ in range(12):
            t,y,l=rng.uniform([.09,-25,-131],[.82,25,131])
            pairs.append([[12+k,12+(k+1)%6,t+.08*j,y+3*j,l+9*j,g] for j in range(2)])
    pix=np.empty((480,640,4),'<f4')
    preds=[]
    for n in names[1:]:
        with player(n) as pl:
            vals=[]
            for pair in pairs:
                for pose in pair:
                    pl.render(pose,mode=3,dst=pix.ctypes.data)
                    vals.append(pix[110:380:4,110:530:4,:3].mean(-1).flatten())
            preds.append(vals)
    a=np.array(preds).reshape(len(preds),72,2,-1)
    relative=a.std(0)/(.004+a.mean(0))
    boundary=np.abs(np.diff((a>.016).mean(-1),axis=2)).std(0).ravel()
    info=np.quantile(relative,.98,axis=(1,2))+boundary
    active=np.arange(6)*12+info.reshape(6,-1).argmax(1)
    random=np.arange(6)*12+rng.integers(12,size=6)
    jobs=[]
    for arm,idx in [('active',active),('random',random)]:
        for i,q in enumerate(idx):
            for j,(a,b,t,y,l,g) in enumerate(pairs[q]):
                jobs.append([arm+str(2*i+j),a,b,t,y,l,712300+2*i+j,arm,g])
    print(active,random,gains)
    store(F/'design.json',dict(jobs=jobs,programs=hashes,pairs=pairs,active=active.tolist(),random=random.tolist(),info=info.tolist(),weights=W.tolist()))
if __name__=='__main__':run()

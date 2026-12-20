from common_g import *
from time import perf_counter
def run():
    old=read(F/'lock.json')
    for n in pool[1:]:shutil.copytree(F/n,G/n)
    hashes=pins(pool)
    assert hashes==old['programs']
    assert W.tolist()==old['weights']
    jobs=[];details=[]
    for run_id,seed in enumerate(SEEDS):
        rng=np.random.default_rng(seed)
        pairs=[]
        for k,(y,l,g) in enumerate(zip(rng.permutation([-26,-16,-6,6,16,26]),
                rng.permutation([-118,-69,-23,23,69,118]),rng.permutation([.28,.58,.86,1.14,1.42,1.72]))):
            # Swap the direction of motion independently. Same pose distribution per stratum.
            dy,dl=rng.choice([-1,1],2)
            for t in (np.arange(8)+rng.uniform(.08,.92,8))*.112+.012:
                pairs.append([[12+k,12+(k+1)%6,float(t+.08*j),float(y+dy*(2*j-1)*2),
                               float(l+dl*(2*j-1)*6),float(g)] for j in range(2)])
        start=perf_counter()
        rand=(np.arange(6)*8+rng.integers(8,size=6)).tolist()
        rand_time=perf_counter()-start
        start=perf_counter()
        preds=[]
        pix=np.empty((480,640,4),'<f4')
        for n in ['exp','rational','field1','continuous']:
            with player(n) as pl:
                vals=[]
                for pair in pairs:
                    for pose in pair:
                        pl.render(pose,mode=3,dst=pix.ctypes.data)
                        vals.append(pix[110:380:4,110:530:4,:3].mean(-1).flatten())
                preds.append(vals)
        a=np.array(preds).reshape(len(preds),48,2,-1)
        relative=a.std(0)/(.004+a.mean(0))
        boundary=np.abs(np.diff((a>.016).mean(-1),axis=2)).std(0).ravel()
        info=np.quantile(relative,.98,axis=(1,2))+boundary
        active=(np.arange(6)*8+info.reshape(6,-1).argmax(1)).tolist()
        elapsed=perf_counter()-start
        for i in range(6):
            for arm,idx in [('active',active),('random',rand)][::(-1)**(i+run_id)]:
                label=arm+str(run_id)
                for j,(aa,b,t,y,l,g) in enumerate(pairs[idx[i]]):
                    jobs.append([label+'_'+str(2*i+j),aa,b,t,y,l,seed+2*i+j,label,g])
        print(seed,active,rand,elapsed,flush=True)
        details.append(dict(seed=seed,pairs=pairs,active=active,random=rand,info=info.tolist(),seconds=[elapsed,rand_time]))
    store(G/'design.json',dict(jobs=jobs,programs=hashes,trials=details,weights=W.tolist(),source=digest(Path(__file__))))
if __name__=='__main__':run()

"""Derive aggregate supervision from completed earlier rounds only."""
from local_k import *
from probes_k import frame
from features_j import features
from audit_i import check_rows


def signed(frames):
    # Shared visible Cycles surface between neighbours. Sign is never an input.
    out=[]
    for (a,x),(b,y) in zip(frames,frames[1:]):
        both=x&y
        assert both.sum()>40
        out.append(float(np.quantile(b[both].mean(1),.95)-np.quantile(a[both].mean(1),.95)))
    return out


def reference(folder,loc,index,jobs):
    cache=read(index)
    refs=[]
    for tag,a,b,t,y,l,seed,split,g in jobs:
        pose,h,k=cache[tag]
        f=loc/(tag+'.npz')
        assert pose==[a,b,t,y,l,g] and h==read(folder/(tag+'.json'))['exr_sha256'] and k==digest(f)
        with np.load(f,allow_pickle=False) as z:
            refs.append((z['arr_0'],z['arr_1']))
    return signed(refs)


def rows(split,r):
    values=[]
    for name in names:
        a=r[name][split]
        check_rows(a,len(a['rows']))
        values.append([[*v[:2],*d[:4]] for v,d in zip(a['rows'],a['seq']+[[0.]*4],strict=True)])
    return np.array(values).transpose(1,0,2).tolist()


def build():
    old=read(PUBLIC/'P03J-groups.json')
    out=[]
    for i,folder in enumerate(HISTORY):
        if i<3:
            loc=I/('cache','holdout','Rapid03I')[i]
            index=loc/'cache.json' if i==2 else loc.with_suffix('.json')
            def get(n):
                if i==0:
                    return read(I/(n+'.json'))['tracks']
                return read(I/('blind_'+n+'.json')) if i==1 else read(loc/(n+'.json'))
        else:
            loc=J/folder
            index=loc/'cache.json'
            def get(n):
                return read(loc/(n+'.json'))
        records={n:get(n) for n in names}
        plan=read(p3/folder/'plan.json')['tasks']
        for s in records['p03']:
            jobs=[j for j in plan if j[7]==s]
            poses=[j[1:6]+[j[8]] for j in jobs]
            assert len(jobs)==(24 if i<3 else 16)
            track=folder+'-'+s
            phase=folder+'-'+({'b':'a','d':'c'}.get(s,s) if i==1 else s)
            samples=rows(s,records)
            for q in range(0,len(jobs)-15,4):
                original=old['held'][int(s[1])] if i==4 else next(
                    r['values'] for r in old['training'] if r['track']==s and r['offset']==q)
                assert {n:stats(records[n][s],n,q) for n in names}==original
            out.append(dict(track=track,phase=phase,probe=[frame(t) for t in poses],
                            steps=samples,signal=reference(p3/folder,loc,index,jobs)))
    assert len(out)==20 and len({r['phase'] for r in out})==18
    return dict(names=names,cost=[gpu(n) for n in names],tracks=out)


if __name__=='__main__':
    result=build()
    if sys.argv[1:] == ['save']:
        assert not B.exists()
        store(K/'training.json',result)
    else:
        assert read(K/'training.json')==result
    print(len(result['tracks']),sum(len(r['probe']) for r in result['tracks']))

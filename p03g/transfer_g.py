from transfer import *
def test():
    lock=read(freeze)
    assert lock['script']==digest(Path(__file__).with_name('transfer.py')) and lock['source']==digest(lip)
    d=p3/'Blind03G'
    assert read(d/'complete.json')['source_unchanged']
    assert freeze.stat().st_mtime_ns<(d/'plan.json').stat().st_mtime_ns
    ids=[f'g{k:02}' for k in range(24)]
    assert set(ids)<={t[0] for t in read(d/'plan.json')['tasks']}
    assert len(ids)==len(set(ids))==24
    start=clock()
    obs,meta=frames([d/(i+'.exr') for i in ids],512)
    loaded=clock()-start
    assert not {r[1] for r in meta}&{r[1] for r in lock['train']+lock['dev']}
    results={}
    for arm,rows in lock['curves'].items():
        buf=[]
        for size,curve in rows.items():
            for trials,item in curve.items():
                start=clock()
                scores=error(obs,item['program'])
                elapsed=clock()-start
                count=int(size)
                refs=lock['train'][:count]+lock['dev'] if arm!='B' else []
                buf.append(dict(train=count,dev=12 if arm!='B' else 0,searches=int(trials),seconds=item['seconds'],
                    equivalent_cycles_s=sum(r[3] for r in refs),mae=float(scores.mean()),scores=scores.tolist(),
                    inference_s=elapsed,hit=bool(scores.mean()<=lock['threshold'])))
        results[arm]=buf
        print(arm,buf[-1]['mae'],buf[-1]['seconds'],buf[-1]['equivalent_cycles_s'])
        print('hit',[(z['train'],z['searches'],round(z['seconds'],4),round(z['mae'],7)) for z in buf if z['hit']])
    print('test',loaded,sum(r[3] for r in meta))
    store(out/'blind.json',dict(script=digest(Path(__file__)),results=results,lock=digest(freeze),observations=meta,load_seconds=loaded))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions')
    test()

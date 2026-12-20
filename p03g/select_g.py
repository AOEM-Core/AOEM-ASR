"""Select per arm, fix deployment and all holdout scoring code, then allow new arcs."""
from common_g import *
from rank_g import panel,WEIGHTS
from time import perf_counter
import itertools
names=pool+['alphaFit','half','onlyA','onlyB','swapB']
rules=['design_g.py','programs_g.py','common_g.py','cycles_g.py','arcs_g.py','rank_g.py',
       'select_g.py','blind_g.py','transfer.py','transfer_g.py','metrics_g.py',
       '../p03e/score_e.py','../p03e/variants.py','../p03f/structure.py','../p03f/common_f.py',
       '../p03/reference.py','../p03c/tournament.py','../p03/calibrate.py']
def description(n):
    if n=='p03':return None
    r=read(G/n/'params.json')
    # Canonical program representation. Shared operator library / runtime tables excluded.
    recipe={k:r[k] for k in ['ops','weights','modulation'] if k in r}
    return len(json.dumps(recipe,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def panels(records):
    lengths={n:r['description'] for n,r in records.items()}
    return {arm:panel({n:np.array([vec(dict(p,gpu=r['gpu'])) for p in r[arm]]) for n,r in records.items()},lengths) for arm in arms}
def prerequisites():
    d=read(G/'design.json')
    assert digest(G/'design.json')==read(G/'Design03G_bind.json')['lock']
    assert digest(HERE/'design_g.py')==d['source']
    assert d['jobs']==read(p3/'Design03G/plan.json')['tasks']
    assert W.tolist()==d['weights']==WEIGHTS.tolist()
    assert read(p3/'Design03G/complete.json')['source_unchanged']
    assert pins(pool)==d['programs']==read(F/'lock.json')['programs']
    assert all((HERE/k).is_file() for k in rules)
    assert (G/'Nose/lock.json').is_file() and not (p3/'Blind03G').exists()
def run():
    prerequisites()
    sets={};cost={}
    for a in arms:
        ids=[a+'_'+str(i) for i in range(12)]
        root=p3/'Design03G'
        cost[a]=sum(read(root/(k+'.json'))['seconds_with_exr'] for k in ids)
        sets[a]=frames(root,ids)
    results={}
    for n in np.random.default_rng(40971).permutation(names).tolist():
        path=G/(n+'.json')
        if path.exists():
            results[n]=read(path)
            assert results[n]['pin']==pins([n])[n]
            continue
        start=perf_counter()
        r=bench(n)
        r.update(description=description(n),pin=pins([n])[n])
        with player(n) as pl:
            for arm,ts in sets.items():
                r[arm]=[evaluate(pl,ts[j:j+2],True) for j in range(0,12,2)]
        r['seconds']=perf_counter()-start
        store(path,r)
        results[n]=r
        print(n,r['gpu'],r['seconds'],flush=True)
    rankings=panels(results)
    winners={k:v['order'][0][1] for k,v in rankings.items()}
    # Deploy the best mean risk across three active repeats only.
    top=min((np.mean([rankings[a]['scores'][n]['pre'] for a in arms if a.startswith('active')]),n)
            for n in names if n!='p03')[1]
    files=['design.json','Design03G_bind.json','Nose/lock.json']+[n+'.json' for n in names]
    files+=[n+'/'+k for n in names[1:] for k in ['vert.vert','params.json','vert.spv','wet','views']]
    files+=['../Release01/'+k for k in ['frag.spv','draw.dll','controls.json','player.py']]
    store(G/'lock.json',dict(rank=rankings,top=top,weights=W.tolist(),programs={n:results[n]['pin'] for n in names},
          cost=cost,winners=winners,files={k:digest(G/k) for k in files},
          code={k:digest(HERE/k) for k in rules}))
    print(winners,top,flush=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run()

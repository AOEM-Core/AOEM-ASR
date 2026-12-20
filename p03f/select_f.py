from common_f import *
from structure import risk
def run():
    names=['p03','exp','rational','continuous','multiply','field1','field4','field8']
    design=read(F/'design.json')
    assert digest(F/'design.json')==read(F/'Design03F_bind.json')['lock']
    assert design['jobs']==read(p3/'Design03F/plan.json')['tasks']
    assert pins(design['programs'])==design['programs']
    arms=['active','random']
    sets={a:frames(p3/'Design03F',[a+str(i) for i in range(12)]) for a in arms}
    groups={a:{} for a in arms}
    for n in np.random.default_rng(51021).permutation(names).tolist():
        r=bench(n)
        with player(n) as pl:
            for arm,ts in sets.items():
                pairs=[evaluate(pl,ts[j:j+2],True) for j in range(0,12,2)]
                r[arm]=pairs
                groups[arm][n]=np.array([vec(dict(p,gpu=r['gpu'])) for p in pairs])
        store(F/(n+'.json'),r)
        print(n,r['gpu'],flush=True)
    rank={k:sorted([risk(g,gs['p03'],W)[0],n] for n,g in gs.items() if n!='p03') for k,gs in groups.items()}
    print(rank)
    store(F/'lock.json',dict(rank=rank,top=rank['active'][0][1],weights=W.tolist(),programs=pins(names),
          files={str(s.relative_to(F)):digest(s) for s in F.glob('*.json')},
          code={s.name:digest(s) for s in here.glob('*.py')}))
if __name__=='__main__':run()

from family import *
from search import run
from ggx import fit as prior_fit
import hashlib

def launch(out,seed):
    out.mkdir()
    _,sample=extract(out)
    raw=(ROOT/'reports/P06E-formula.json').read_bytes()
    data=json.loads(raw)
    hist=json.loads((ROOT/'reports/P06D-gpu.json').read_text())['pick']
    start=time.perf_counter()
    _,acquired,_=prior_fit(sample,.556**4)
    acquisition=1000*(time.perf_counter()-start)
    assert (hist['degree'],hist['power'])==(acquired['degree'],acquired['power'])
    tasks=dict(optics=lambda x,y:1/(1+x*y)**2, # inverse square falloff with variable length scale
               geometry=lambda x,y:np.hypot(x,y),
               audio=lambda x,y:x/(1+x*y), # gain compression
               numeric=lambda x,y:1/(1+x*x+y*y)) # reciprocal quadratic
    batch=[run(sample,seed+i,hist) for i in range(20)]
    other={k:[run(sample,seed+100+10*j+i,hist,f) for i in range(4)] for j,(k,f) in enumerate(tasks.items())}
    report=dict(formula_sha=hashlib.sha256(raw).hexdigest(),seed=seed,
                acquisition_ms=acquisition,amortized_ms=acquisition/20,
                family=check(data,sample,seed+500),ggx=batch,transfer=other)
    for key,rows in [('ggx',batch),*other.items()]:
        print(key,[(arm,*[sum(q['arms'][arm][b]['ok'] for q in rows) for b in ('80','460')]) for arm in 'ABCDEF'])
    print(report['family'])
    (out/'exam.json').write_text(json.dumps(report,allow_nan=False)+'\n',newline='\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    launch(Path(sys.argv[1]),int(sys.argv[2]))

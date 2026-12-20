"""Post-lock timing diagnostics. The driver sends back a timestamp array only after the batch."""
from tournament import *
import ctypes as C
def run(out):
    checked_dir(out)
    scene=(x/'Base01/scene.bin').read_bytes()
    meta=read(x/'Base01/controls.json')
    lock=read(x/'Select01/lock.json')
    assert sha(scene)==lock['scene']
    frag=(p3/'VK02/frag.spv').read_bytes()
    modes=[(v,'single') for v in ['manual','fit','p03',lock['search'],'s0_broad','s7_soft']]
    modes.extend([(v,'multi') for v in ('p03',lock['search'])])
    rows=[]
    for name,samples in modes:
        path=x/'Stamp01'/(samples+'.dll')
        spv=(x/'Pool01'/name/'vert.spv').read_bytes()
        assert sha(spv)==lock['table'][name]['spv']
        with Player(meta,scene,path,spv,frag) as p:
            before=status()
            runs=[timing(p,444,74) for _ in range(3)]
            after=status()
            assert p.copies==0
            stamp=p.lib.batch_ns
            stamp.argtypes=[C.c_void_p,C.c_uint32]
            a=np.empty(p.count,'<f8')
            assert stamp(a.ctypes.data,p.count)==0
            assert np.all((a>0)&np.isfinite(a))
            ticks=a.reshape(3,-1)[:,74:]*1.e-6
            for k,r in enumerate(runs):
                r['gpu_ms']=ticks[k].tolist()
                r['gpu_p95']=float(np.quantile(ticks[k],.95,method='inverted_cdf'))
                r['gpu_p50']=float(np.median(ticks[k]))
                r['slow_over_1ms']=int((np.array(r['raw'])>1).sum())
                r['gpu_over_1ms']=int((ticks[k]>1).sum())
            record=dict(name=name,variant=samples,before=before,after=after,
                        gpu=[r['gpu_p95'] for r in runs],wall=[r['p95'] for r in runs],program=sha(spv),bridge=digest(path))
            rows.append(record)
            store(out/(name+'_'+samples+'.json'),runs)
            print(name,samples,record['gpu'],record['wall'],after,flush=True)
    store(out/'summary.json',rows)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run(x/sys.argv[1])

"""Cross-check AA on the legacy 36 frames. Exercise packaging and control equivalence."""
from tournament import *
from player import params,load
from itertools import product
import shutil
def run(out,centroid,dest):
    checked_dir(out)
    base=x/'Release01'
    scene=(base/'scene.bin').read_bytes()
    m=read(base/'controls.json')
    lock=read(x/'Select01/lock.json')
    assert sha(scene)==lock['scene']
    ref=mesh()
    from math import cos,sin
    count=0;worst=0.
    for i,j,k in product(range(12,18),range(12,18),range(65)):
        pose=i,j,k/64.,29*sin(k*.1),145*cos(k*.47),1+sin(k*.53)
        a,b=params(m,*pose)
        c,d,_=ref.params(*pose)
        assert list(b)==list(d) and len(bytes(a))==64
        delta=abs(np.array(a)-c)
        worst=max(worst,float(delta.max()))
        assert np.allclose(a,c,rtol=1.e-6,atol=1.e-7)
        count+=1
    tests=[inputs(p3/'Unseen03',r) for r in read(p3/'Test02/scores.json')['rows']]
    results={}
    for label in ('single','multi','centroid'):
        lib=base/('draw.dll' if label=='single' else 'msaa.dll')
        frag=centroid/'centroid.spv' if label=='centroid' else base/'frag.spv'
        with Player(m,scene,lib,(base/'vert.spv').read_bytes(),frag.read_bytes()) as p:
            rr=compare(p,tests)
            stats=dict(metrics=avg(rr),negative=sum(r['negative'] for r in rr),empty=sum(r['empty'] for r in rr))
            results[label]=stats
            store(out/(label+'.json'),rr)
            print(label,stats,flush=True)
    store(out/'summary.json',dict(controls=count,max_abs=worst,scores=results))
    if results['centroid']['negative'] or results['centroid']['empty']:return
    checked_dir(dest)
    manifest=read(base/'manifest.json')
    for name,expected in manifest['files'].items():
        assert digest(base/name)==expected
        shutil.copyfile(centroid/'centroid.spv' if name=='frag.spv' else base/name,dest/name)
    manifest['files']['frag.spv']=digest(dest/'frag.spv')
    for i,lib in enumerate(('draw.dll','msaa.dll')):
        with Player(m,scene,dest/lib,(dest/'vert.spv').read_bytes(),(dest/'frag.spv').read_bytes()) as p:
            manifest['checks'][str(i)]=fingerprint(p)
    assert manifest['checks']['0']==read(base/'manifest.json')['checks']['0']
    assert manifest['checks']['1']==read(centroid/'scores.json')['summary']['p03_centroid']['checks']
    manifest['variant']='post-lock centroid AA experiment'
    store(dest/'manifest.json',manifest)
    print(count,worst,sum(f.stat().st_size for f in dest.iterdir()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run(*(x/v for v in sys.argv[1:]))

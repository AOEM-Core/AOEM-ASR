"""Reproduce the old constrained search separately. No output from this audit feeds discovery."""
from variants import *
import discover
def run():
    f=x/'D01'
    obs=np.load(f/'obs.npz')['obs']
    history=list(fit_d.propose(obs))
    assert json.loads(json.dumps(history))==read(f/'proposals.json')
    ops=fit_d.grammar()
    target=('n','v+l',1,4)
    assert target in ops and target in history[1][0]
    assert digest(f/'raw2/vert.spv')==read(f/'lock.json')['table']['raw2']['spv']
    archive=checked_dir(E/'History')
    paths=[f/'proposals.json',f/'raw2/vert.vert',f/'raw2/vert.spv',f/'raw2/params.json',f/'raw2.json',repo/'p03d/fit_d.py',repo/'p03d/data_d.py']
    for path in paths:shutil.copyfile(path,archive/path.name)
    assert json.loads(json.dumps(discover.search(obs)))==read(E/'recipes.json')
    hashes=read(p3/'Fit02/fit.json')['calibration']
    hashes={k:v for k,v in hashes.items() if k.startswith(('anchor','side','b','fill'))}
    assert len(hashes)==50
    store(archive/'provenance.json',dict(inputs=hashes,archive={a.name:digest(a) for a in paths},
        raw=digest(f/'obs.npz'),ordinal=ops.index(target),bank=len(ops),rows=len(obs)))
    print('history reproduced',ops.index(target),len(ops))
if __name__=='__main__':run()

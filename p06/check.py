"""Verify a pinned local header and reject invalid specialization domains."""
import sys,hashlib
from graph import *

header=Path(sys.argv[1])/'kernel/closure/bsdf_util.h'
assert hashlib.sha256(header.read_bytes()).hexdigest()=='ba6651bd7bba8dcea200a34828fab72a074885d542ecff634f0b67466bf0d421'
root,_=parse(header.read_text())
for eta in [1.,0.,.76,2.5]:
    try:specialize(root,eta)
    except ValueError:pass
    else:raise AssertionError('domain')
g=dag(root)
u=np.r_[np.float32([0,1]),np.random.default_rng(605).random(100000,dtype='f')]
for eta in [1.01,1.343,1.5,2.]:
    e=float(np.float32(eta))
    reduced=dag(specialize(root,e))
    y=run(g,cosi=u,eta=np.float32(e))
    z=run(reduced,cosi=u)
    assert np.array_equal(y,z) and (y>=0).all() and (y<=1).all()
    print(eta,len(g),len(reduced),np.abs(y-z).max())

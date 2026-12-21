"""Public offline vectors. No private traces or external calls."""
import json,sys
from pathlib import Path
from search import *
VERSION='asr.scalar-binding/1'

def execute(v):
    if v['format']!=VERSION:raise ValueError('version')
    if set(v['slots'])!={'s','t'} or len(v['slots'])!=2:raise ValueError('unknown variable')
    inp=np.array([v['input'][k] for k in v['slots']],float)
    points=np.array([v['test'][k] for k in v['slots']],float)
    terms=v['terms']
    c,_,rank,_=np.linalg.lstsq(matrix(inp,terms),v['observations'],rcond=None)
    assert rank==len(c)
    program=json.loads(json.dumps(dict(coeff=c.tolist(),terms=terms,power=1.)))
    return predict(program,points)

def generate():
    data=dict(format=VERSION,slots=['s','t'],terms=[[0,0],[1,0],[-1,1]],
              input=dict(s=[1,2,3,4,2,1],t=[2,3,2,5,7,6]),test=dict(s=[5,2],t=[2,8]),
              observations=[9,9.5,9,12.75,15.5,21],expected=[12.2,17.])
    return [data,dict(data,slots=['t','s'],status='mismatch'),
            dict(data,slots=['t','q'],status='unknown variable'),
            dict(data,test=dict(s=[0,1],t=[1,1]),status='inverse domain')]

def verify(rows):
    for v in rows:
        try:value=execute(v)
        except ValueError as e:
            assert str(e)==v['status']
            continue
        good=np.allclose(value,v['expected'],rtol=0,atol=1e-10)
        assert good==(v.get('status') is None)
    for value in (0.,1e-12,np.inf,np.nan,1e100):
        try:matrix(np.array([[value]]),[(-2,),(2,)])
        except (ValueError,FloatingPointError):continue
        raise AssertionError('missing domain rejection')
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    rows=generate() if len(sys.argv)==1 else json.loads(Path(sys.argv[1]).read_text())
    verify(rows)
    print(json.dumps(rows,indent=2))

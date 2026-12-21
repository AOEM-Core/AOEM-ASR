import os,sys
from discover import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p06'))
from graph import parse

def training():
    file=Path(os.environ['ASR_CYCLES'])/'kernel/closure/bsdf_util.h'
    assert hashlib.sha256(file.read_bytes()).hexdigest()=='ba6651bd7bba8dcea200a34828fab72a074885d542ecff634f0b67466bf0d421'
    root,_=parse(file.read_text())
    eta=np.float32(1.343)
    return root,{'cosi':(np.float32(0),np.float32(1)),'eta':(eta,eta)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    t,d=training()
    v,r=search(t,d)
    print(r)
    r.update(format='ASR-MRB-0.1',z3=z.get_version_string(),seed=813)
    file=Path(sys.argv[1])
    with file.open('x',newline='\n') as f:print(json.dumps(r,indent=2),file=f)
    sha=hashlib.sha256(file.read_bytes()).hexdigest()
    assert search(t,d,load(file,sha))[0]==v
    print(sha)

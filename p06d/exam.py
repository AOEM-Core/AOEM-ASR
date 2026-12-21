from freeze import *
import graph
ROOT=Path(__file__).resolve().parents[1]
SHA='b5b975468a2c8c590ac585d451484ef7e6cf6d7749823db081532babf03acac2'
def bank():
    return load(ROOT/'reports/P06D-bank.json',SHA)

def tasks():
    yield 'training',training()
    src=Path(os.environ['ASR_CYCLES'])/'kernel/closure/bsdf_ashikhmin_shirley.h'
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='140ed37289a41043e66a572d2929b0656b09388ecc4a370390144b224f9a00fa'
    import re
    op,arg,eps=re.search(r'HdotI = (fmaxf)\((fabsf)\(dot\(H, wi\)\), ([\de.-]+)f\)',src.read_text()).groups()
    x=('input','x')
    c=lambda v:('const',float(v))
    t=({'fmaxf':'max'}[op],({'fabsf':'abs'}[arg],x),c(eps))
    def test(t,a,b):return t,{'x':(np.float32(a),np.float32(b))}
    yield 'Shirley.front',test(t,0,1)
    yield 'Shirley.signed',test(t,-1,1)
    yield 'audio.envelope',test(('/',('abs',x),('+',c(1),x)),0,2)
    yield 'distance',test(('abs',('sqrt',('+',('*',x,x),c(4)))),-10,10)
    yield 'voltage',test(('select',('>',x,c(2.7)),('*',x,c(.25)),c(0)),3,4.2)
    yield 'voltage.low',test(('select',('>',x,c(2.7)),('*',x,c(.25)),c(0)),2,4.2)

def test():
    rules=bank()
    out={}
    for name,(t,d) in tasks():
        a,b=search(t,d)
        r,s=search(t,d,rules)
        assert r==a
        if name.endswith((".signed",".low")):assert r==t
        inputs={k:np.linspace(lo,hi,65537,dtype='f') for k,(lo,hi) in d.items()}
        y=evaluate(t,inputs)[t]
        errors=int((~identical(y,evaluate(r,inputs)[r])).sum())
        assert errors==0
        out[name]=dict(nodes=[b['before'],b['after']],cold_hot_trials=[b['trials'],s['trials']],
                       cold_hot_ms=[b['ms'],s['ms']],reused=[q['op'] for q in s['rules']],
                       cold_rejections=len(b['counterexamples']),errors=errors)
    t,d=training()
    out['manual_nodes']=len(nodes(graph.specialize(t,float(d['eta'][0]))))
    assert not prove('abs',0,[('ge0',0)])[0]
    assert not search(('abs',('input','x')),{'x':(-0.,1.)},rules)[1]['rules']
    assert abstract(('*',('input','x'),('input','x')))!=abstract(('*',('input','x'),('input','y')))
    with np.errstate(all='ignore'):
        q=BOUND
        assert np.isinf((q*q)[7]) and (q*q)[9]==0 and np.isnan(np.sqrt(q)[3])
        assert np.isneginf((1/q)[1]) and not identical(q[0],q[1])
        assert (np.float32(1)+np.float32(2**-24))==1
        mask=(q>=0)&~np.signbit(q)
        assert identical(abs(q[mask]),q[mask]).all()
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    print(json.dumps(test(),indent=2))

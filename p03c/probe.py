"""Infer bounded angular subgraphs from physical measurements through an external search adapter."""
from common import *
import subprocess
Q=1000
POWERS=[1,2,3,4,5,6,'sat2','sat3']
class SSA:
    def __init__(self,n,constants):
        self.n=n;self.constants=list(map(str,constants));self.ops=[]
    def op(self,opcode,l,r):
        self.ops.append(dict(opcode=opcode,left=int(l),right=int(r),failure='abort'))
        return self.n+len(self.constants)+len(self.ops)-1
    def finish(self,y):
        return dict(input_roles=list(range(self.n)),constants=self.constants,instructions=self.ops,outputs=[y])
def power(p):
    if isinstance(p,str):
        k=int(p[-1])
        s=SSA(1,[k*Q,Q,k-1])
        den=s.op('add',2,s.op('multiply',0,3))
        return s.finish(s.op('floor_divide',s.op('multiply',1,0),den))
    s=SSA(1,[Q**(p-1)])
    y=0
    for _ in range(p-1):y=s.op('multiply',y,0)
    return s.finish(s.op('floor_divide',y,1))
def condition(xs,ys,epsilon):
    # Only x is supplied to the candidate. The checker independently compares to measured bins.
    s=SSA(2,[int(ys[0]),epsilon**2]+[int(a) for pair in zip(xs[1:],np.diff(ys)) for a in pair])
    u=2
    for j in range(4,4+2*(len(xs)-1),2):
        u=s.op('add',u,s.op('multiply',s.op('less_equal',j,0),j+1))
    d=s.op('subtract',u,1)
    return s.finish(s.op('less_equal',s.op('multiply',d,d),3))
def job(xs,ys,epsilon):
    program=dict(parameter_count=1,result_count=1,call_count=2,call_count_is_bound=True,
                 observation_count=3,observation_capacity=8,verification_count=len(xs),
                 verification_budget=256,proposal_budget=4096,signature_capacity=512,
                 bank=[power(p) for p in POWERS],checkers=[condition(xs,ys,epsilon)])
    return [program,[[[str(x)] for x in [xs[0],xs[len(xs)//2],xs[-1],*xs]]]]
def profiles(train):
    s,g,k=[train[t] for t in ('s','g','k')]
    def make(d,y,bins,width):
        med=np.array([np.median(y[abs(d-b)<width]) for b in bins])
        assert np.isfinite(med).all() and med[-1]>med[0]
        target=np.clip((med-med[0])/(med[-1]-med[0]),0,1)
        return [np.rint(bins*Q).astype(int).tolist(),np.rint(target*Q).astype(int).tolist(),med.tolist()]
    on=(s[:,3]>0)&(s[:,0]>.55)
    return dict(half=make(s[on,2],g[on].mean(1),np.array([.53,.68,.76,.82,.88,.93,.968,.996]),.012),
                key=make(np.clip(k[:,0],0,1),k[:,1],np.array([0,.15,.30,.45,.60,.75,.90,.982]),.024))
def invoke(jobs):
    cmd=[str(x/'target/debug/asr_component_adapter.exe'),str(area.parent/'AOEM170c38b0/diagnostic/aoem_ffi.dll')]
    proc=subprocess.run(cmd,input=json.dumps(jobs).encode(),capture_output=True,cwd=x)
    if proc.returncode:raise RuntimeError(proc.stderr.decode(errors='replace')[-750:])
    return json.loads(proc.stdout)
def run(src,out):
    p=profiles(np.load(src/'train.npz'))
    print(p,flush=True)
    report={}
    for key,(xs,ys,medians) in p.items():
        limits=list(range(10,251,20))
        results=invoke([job(xs,ys,e) for e in limits])
        attempts=[]
        for e,[row] in zip(limits,results):
            attempts.append(dict(tolerance=e,**row))
            if row['status']==0:
                chain=[POWERS[c['program']] for c in row['calls']]
                samples=np.array(xs,dtype=object)
                for exponent in chain:
                    if isinstance(exponent,str):
                        m=int(exponent[-1]);samples=m*Q*samples//(Q+(m-1)*samples)
                    else:samples=samples**exponent//(Q**(exponent-1))
                assert max(abs(samples-np.array(ys)))<=e
                print(key,e,chain,row)
                report[key]=dict(xs=xs,ys=ys,medians=medians,attempts=attempts,chain=chain)
                break
        assert key in report,attempts[-1]
    store(out,report)
if __name__=='__main__':run(x/'Samples',x/sys.argv[1])

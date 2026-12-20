"""Diagnostic only. Run the external Matrix Program encoder on a copy of the AOEM table."""
from common import *
import subprocess
out=checked_dir(x/sys.argv[1])
lut=np.load(x/'Base01/table.npy').astype('<f4').ravel()
a=np.pad(lut,(0,(-len(lut))%64)).reshape(-1,64)
s=abs(a).max(axis=1)/7
q=np.rint(a/np.where(s>0,s,1)[:,None]).clip(-7,7).astype('i1')
n=q.view('u1')&15
packed=n[:,::2]|(n[:,1::2]<<4)
raw=np.c_[s.copy().view('u1').reshape(-1,4),packed].tobytes()
(out/'blocks.q4').write_bytes(raw)
dest=out/'program.bin'
subprocess.run([str(x/'target/debug/asr_matrix_adapter.exe'),'encode',str(out/'blocks.q4'),str(dest)],check=True)
err=abs((q*s[:,None]).ravel()[:len(lut)]-lut)
stats=dict(fp32=lut.nbytes,q4=len(raw),program=dest.stat().st_size,q4_mae=float(err.mean()),
           q4_max=float(err.max()),relative_l2=float(np.linalg.norm(err)/np.linalg.norm(lut)),deployed=False)
store(out/'stats.json',stats)
print(stats)

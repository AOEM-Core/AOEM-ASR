"""Clean-process, isolated Python runs. Diagnostic frames follow each measured interval."""
import sys,json,os,subprocess,statistics,hashlib
from pathlib import Path
x=Path(sys.argv[1]).resolve()
out=x/sys.argv[2]
out.mkdir(exist_ok=False)
env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','AOEM','ASR_'))}
def status():
    return subprocess.check_output(['nvidia-smi','--query-gpu=clocks.sm,clocks.mem,utilization.gpu,memory.used','--format=csv,noheader'],text=True).strip()
modes=[(n,b) for b in (False,True) for n in sys.argv[3:]]
rows=[]
for idx in range(3):
    for n,b in (modes if idx!=1 else modes[::-1]):
        root=x/n
        lock=(root/'manifest.json').read_bytes()
        manifest=json.loads(lock)
        for k,h in manifest['files'].items():
            if hashlib.sha256((root/k).read_bytes()).hexdigest()!=h:raise ValueError(k)
        cmd=[sys.executable,'-I','-S','-B',str(root/'player.py'),'--check','--frames','1110']
        before=status()
        row=json.loads(subprocess.check_output(cmd+(['--aa'] if b else []),cwd=out,env=env))
        row.update(before=before,after=status(),run=idx,package=n,aa=b,manifest=hashlib.sha256(lock).hexdigest())
        if row['diagnostic']!=manifest['checks'][str(int(b))]:raise ValueError(n)
        print(n,b,idx,row['p95'],row['device_alloc'],row['after'],flush=True)
        rows.append(row)
with (out/'isolation.json').open('x') as f:json.dump(rows,f,indent=2)

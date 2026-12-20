"""Measure single-frame D103 FFI transfers including verification, not graphics FPS."""
from light_control import default_aoem_root, fetch, checked_client, multiply, errors, store, read
import numpy as np
import argparse, time, OpenEXR
from pathlib import Path

def profile(t):
    return {'median_ms':float(np.median(t)),'p95_ms':float(np.percentile(t,95)),'n':len(t)}

def main(args):
    folder=args.studio/'Scratch/YA-001/v009/ASR/P01'/args.run
    bundle=args.studio/'Scratch/YA-001/v009/AOEM170c38b0'
    test=read(folder/'control.json')
    assert test['targets']==[.45,1.55]
    args.out.mkdir(exist_ok=False)
    records=[]
    frozen={}
    for pose in 'au':
        # All EXR I/O and basis assembly are outside the online measurement.
        frozen[pose]=np.stack([fetch(folder,pose,'key'+str(i))[0]['Combined'].reshape(-1)
                                for i in (0,200)])
    with checked_client(args.aoem,bundle) as c:
        for i in range(24):
            name=('a','u','u','a')[i%4]
            pct=(45,155,45,155)[i%4]
            # One 640x480 RGB frame per public request. Warmup covers all four cases.
            b=frozen[name]
            t=time.perf_counter_ns()
            k=pct/200
            u=np.array([[1-k,k]],'f')
            result,receipt=multiply(c,u,b)
            t1=time.perf_counter_ns()
            control=np.array([[1-pct/200,pct/200]],'f') @ b
            t2=time.perf_counter_ns()
            assert np.isfinite(result).all() and np.max(abs(control-result)) < 1e-5
            records.append(dict(index=i,pose=name,key=pct,backend=receipt['backend'],
                                verified_path_ms=(t1-t)/1e6,host_matmul_ms=(t2-t1)/1e6))
            if i>=20:
                linear=result.reshape(480,640,3).copy()
                # AOEM output, scene-linear FP32. No clipping or viewer transform here.
                OpenEXR.File({}, {'RGB':linear}).write(str(args.out/f'{name}_key{pct}.exr'))
                real,skin=fetch(folder,name,'key'+str(pct))
                mae=errors(linear[skin],real['Combined'][skin])['mae']
                expected=test['poses'][name]['Combined']['evaluation'][f'key{pct}']['transfer']['mae']
                assert abs(mae-expected)<1e-6
    rows=records[4:]
    report={'method':'D103 diagnostic, auto policy, includes reference check and readback',
            'first_ms':records[0]['verified_path_ms'],'warmup':4,'frames':records,
            'verified_path':profile([r['verified_path_ms'] for r in rows]),
            'host_matmul_only':profile([r['host_matmul_ms'] for r in rows]),
            'bytes_in':int(b.nbytes+u.nbytes),'bytes_out':int(result.nbytes)}
    store(args.out/'bench.json',report)
    print({k:v for k,v in report.items() if k!='frames'})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks disabled')
    p=argparse.ArgumentParser()
    p.add_argument('--studio',type=Path,required=True)
    p.add_argument('--run',required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--aoem',type=Path,default=default_aoem_root())
    args=p.parse_args()
    assert args.run.isalnum()
    main(args)

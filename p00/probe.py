"""ASR-P00. Analytic unoccluded diffuse response. No fitting or image capture."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
from aoem_wire import default_aoem_root, checked_client, multiply

IDS = ['10_01 m', '10_02 a', '10_03 i', '10_04 o', '10_05 u', '10_06 f']


def unit(v):
    mag = np.linalg.norm(v, axis=-1, keepdims=True)
    if np.min(mag) < 1e-10:
        raise ValueError('singular direction')
    return v / mag


def normals(lab):
    # Stable triangles from the shared open surface. Exclude the optional closure strip.
    faces = np.load(lab/'topo87_3.npy')
    def read(j):
        with np.load(lab/'ue87'/f'p{j}.npz') as obj:
            return obj['v13'].astype(float)
    p = read(12)
    roi = (np.abs(p[:,0])<26) & (p[:,1]<-83) & (p[:,2]>727) & (p[:,2]<763)
    region = faces[roi[faces].all(axis=1)]
    a,b,c = p[region].transpose(1,0,2)
    cross = np.cross(b-a,c-a)
    candidates = region[cross[:,1] < -1e-6]
    rng = np.random.default_rng(103)
    f = candidates[rng.choice(len(candidates),2048,replace=False)]
    values = []
    for j in range(12,18):
        v = read(j)
        assert v.shape == p.shape
        a,b,c = v[f].transpose(1,0,2)
        values.append(unit(np.cross(b-a,c-a)))
    return np.array(values), hashlib.sha256(f.astype('<i4').tobytes()).hexdigest()


def basis(v):
    # The last five coordinates have inner product P2(n dot w).
    x,y,z = v.T
    r = np.sqrt(3)
    return np.column_stack((np.ones_like(x),x,y,z,(3*z*z-1)/2,
                            r*(x*x-y*y)/2,r*x*y,r*x*z,r*y*z))


def lighting():
    i = np.arange(512) + 0.5
    z = 1 - i/256
    a = i*np.pi*(3-np.sqrt(5))
    r = np.sqrt(1-z*z)
    sphere = np.column_stack((r*np.cos(a),r*np.sin(a),z))
    axes = unit(np.array([[0,-1,0],[1,-1,1],[-1,-1,1],[0,-1,-1],
                          [1,0,0],[-1,0,0],[0,0,1],[0,1,0]],float))
    broad = np.maximum(0,sphere @ axes.T)**2
    broad /= broad.sum(axis=0)
    w = np.vstack((sphere,axes))
    light = np.zeros((len(w),16))
    light[:-8,:8] = broad
    light[-8:,8:] = np.eye(8)
    return w, light


def stats(err):
    return {'mae': float(err.mean()), 'p95': float(np.quantile(err,.95)), 'max': float(err.max())}


def run(args):
    n, index = normals(args.lab)
    w, light = lighting()
    flat = n.reshape(-1,3)
    # Independent direct reference. Same quadrature for both paths.
    direct = np.maximum(0, flat @ w.T) @ light
    left = basis(flat)
    right = np.array([.25]+[.5]*3+[5/16]*5)[:,None] * (basis(w).T @ light)
    assert np.allclose(left[:50] @ basis(w).T, 1 + (flat[:50] @ w.T) + (3*(flat[:50] @ w.T)**2-1)/2)
    with checked_client(args.aoem, args.bundle) as client:
        raw, receipt = multiply(client,left,right)
        # For discrete directional lights the exact cosine uses fewer terms.
        # Keep host clipping explicit; this is not a fused GPU shader.
        dots, dot_receipt = multiply(client,flat,w[-8:].T)
    discrete = stats(abs(dots.clip(0,1) - direct[:,8:]))
    assert discrete['max'] < 1e-6
    shaped = (6,2048,16)
    ref = direct.reshape(shaped)
    estimate = raw.reshape(shaped).clip(0,1)
    report = dict(version='ASR-P00', source='D87 ue87/v13', faces_sha256=index,
                  receipt=receipt, fraction_preclamp_negative=float((raw < 0).mean()), cases={},
                  directional_control={'receipt':dot_receipt, 'all_six':discrete})
    for label,cols in [('broad',slice(0,8)),('directional',slice(8,16))]:
        dynamic = abs(estimate[:,:,cols] - ref[:,:,cols])
        fixed = abs(estimate[:1,:,cols] - ref[:,:,cols])
        report['cases'][label] = dict(dynamic=stats(dynamic[1:]), fixed_m=stats(fixed[1:]),
            per_pose={name:{'dynamic':stats(dynamic[j]),'fixed_m':stats(fixed[j])}
                      for j,name in enumerate(IDS)})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf8') as f:
        json.dump(report,f,indent=2,allow_nan=False)
    print(receipt)
    for key, val in report['cases'].items():
        print(key,val['dynamic'],val['fixed_m'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Checks must be enabled')
    p = argparse.ArgumentParser()
    p.add_argument('--lab',type=Path,default=Path('Scratch/YA-001/v009/face04/detail60'))
    p.add_argument('--aoem',type=Path,default=default_aoem_root())
    p.add_argument('--bundle',type=Path,default=Path('Scratch/YA-001/v009/AOEM170c38b0'))
    p.add_argument('--out',type=Path,required=True)
    run(p.parse_args())

"""Inspect raw multilayer files, driver output and repeated-sample noise."""
import argparse, hashlib, json, statistics
from pathlib import Path
import OpenEXR
import numpy as np

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def store(path,result):
    with path.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)

def layers(path):
    ex=OpenEXR.File(str(path))
    a={key.split('.',1)[1]:ch.pixels for part in ex.parts for key,ch in part.channels.items()}
    return a,ex.header()

def errors(x,y):
    delta=x.astype(float)-y
    return {'mae':float(np.mean(abs(delta))), 'rmse':float(np.sqrt(np.mean(delta*delta))),
            'p95_abs':float(np.percentile(abs(delta),95))}

def verify(folder,preview):
    plan=read(folder/'plan.json')
    complete=read(folder/'complete.json')
    assert complete['source_unchanged'] and complete['count']==len(plan['tasks'])
    assert len(set(t[0] for t in plan['tasks']))==complete['count']
    assert len(set(t[4] for t in plan['tasks']))==complete['count']
    rows={}
    expected={'Combined','Noisy Image','Diffuse Direct','Diffuse Indirect','Diffuse Color',
              'Glossy Direct','Glossy Indirect','Glossy Color','Depth.Z','Object Index.X',
              'Normal.X','Normal.Y','Normal.Z','Position.X','Position.Y','Position.Z','UV.U','UV.V'}
    geometry={}
    for name,j,yaw,light,seed,t,split in plan['tasks']:
        path=folder/(name+'.exr')
        png=preview/(name+'.png')
        row=read(folder/(name+'.json'))
        assert digest(path)==row['exr_sha256'] and digest(png)==row['png_sha256']
        assert [row[k] for k in ('name','pose','yaw','lighting','seed','to_m','split')]==[name,plan['poses'][j-12],yaw,light,seed,t,split]
        if not t:assert row['max_delta_mm']<.0001
        tag=(j,t)
        assert geometry.setdefault(tag,row['vertex_sha256'])==row['vertex_sha256']
        a,header=layers(path)
        assert expected.issubset(a) and int(header['cycles.ViewLayer.samples'])==plan['samples']
        assert all(arr.shape[:2]==(480,640) and arr.dtype==np.float32 and np.isfinite(arr).all() for arr in a.values())
        skin=a['Object Index.X']==1
        assert .35<skin.mean()<=1 and a['Combined'][skin,:3].mean()>.01
        rows[name]=dict(split=split,seconds=row['seconds_with_exr'],skin_fraction=float(skin.mean()),
                        linear_negative_fraction=float((a['Noisy Image'][:,:,:3]<0).mean()),
                        cycles_render=header['cycles.ViewLayer.render_time'],exr_bytes=path.stat().st_size)
    assert len(set(geometry.values()))==len(geometry)
    noise={}
    for letter in ('a','u'):
        if letter+'_noise' not in rows:continue
        a,_=layers(folder/(letter+'_base.exr'))
        b,_=layers(folder/(letter+'_noise.exr'))
        skin=(a['Object Index.X']==1)&(b['Object Index.X']==1)
        noise[letter]={k:errors(a[k][skin,:3],b[k][skin,:3]) for k in ('Noisy Image','Combined')}
    times=[r['seconds'] for r in rows.values()]
    return dict(run=folder.name,source=plan['source_sha256'],count=len(rows),distinct_pose_states=len(geometry),
                max_endpoint_mm=max(read(folder/(k+'.json'))['max_delta_mm'] or 0 for k in rows),
                exr_total=sum(r['exr_bytes'] for r in rows.values()),first_s=times[0],sum_render_s=sum(times),
                median_warm_s=statistics.median(times[1:]),noise=noise,frames=rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks disabled')
    p=argparse.ArgumentParser()
    p.add_argument('--studio',type=Path,required=True)
    p.add_argument('--run',required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    assert args.run.isalnum()
    data=verify(args.studio/'Scratch/YA-001/v009/ASR/P01'/args.run,args.studio/'Review/YA-001/Private/v009/ASR'/args.run)
    store(args.out,data)
    print({k:v for k,v in data.items() if k!='frames'})

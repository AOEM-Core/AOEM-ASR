"""Create a metadata-only summary for sharing. Excludes images, devices IDs and host paths."""
import sys
from pathlib import Path
from check import read,store,digest
from constraints import check

def summarize(folder):
    qa=read(folder/'check.json')
    plan=read(folder/'plan.json')
    control=read(folder/'control.json')
    if digest(Path(__file__).with_name('cycles.py'))!=plan['script_sha256']:
        raise ValueError('Rendering script changed since reference run')
    result={k:qa[k] for k in ['run','count','distinct_pose_states','max_endpoint_mm','exr_total',
                                'first_s','sum_render_s','median_warm_s','noise']}
    result.update({k:plan[k] for k in ['size','samples','blender','gpu','view','exposure','look','denoise']})
    result['light_control']={}
    for key,items in control['poses'].items():
        result['light_control'][key]={channel:dict(backend=m['receipt']['backend'],
          fractions_negative=m['negative_before_clamping'],tests=m['evaluation']) for channel,m in items.items()}
    runs=[folder/f'Perf{i:02d}' for i in range(1,4)]
    result['performance']=[]
    for run in runs:
        b=read(run/'bench.json')
        assert len(b['frames'])==24
        result['performance'].append(dict(backends=sorted(set(r['backend'] for r in b['frames'])),
              **{k:b[k] for k in ('first_ms','warmup','verified_path','host_matmul_only','bytes_in','bytes_out')}))
    result['repeated_exrs_identical']=all(len({digest(run/f'{letter}_key{n}.exr') for run in runs})==1
                                        for letter in 'au' for n in [45,155])
    result['angular_test']=check()
    return result

if __name__=='__main__':
    store(Path(sys.argv[2]),summarize(Path(sys.argv[1])))

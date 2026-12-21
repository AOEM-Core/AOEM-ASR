"""Isolated P03K player checks. Image exports are a separate, offline process."""
import importlib.util
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p03j'))
from local_k import K,B,check
from common_i import (p3,checked_dir,digest,disk_hashes,read,store,tests,hot,
                      np,validate_frames,CENTROID,base)
from blind_i import measure,quality

SHOW=p3/'Show03K'
PROGRAMS=('exp','field1','p03')


def verify_inputs():
    lock=read(K/'lock.json')
    picks=read(K/'decision.json')['picks']
    assert len(picks)==8 and set(picks)<=set(PROGRAMS[:2])
    assert digest(CENTROID/'centroid.spv')==lock['files']['../Centroid01/centroid.spv']
    assert digest(base/'msaa.dll')==lock['files']['../Release01/msaa.dll']
    return picks


def reload_players():
    # Use the exact J exporter, but give this private module its own output root.
    spec=importlib.util.spec_from_file_location('_export_k',HERE.parent/'p03j/package_j.py')
    exporter=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exporter)
    exporter.J=K
    for n in PROGRAMS:
        exporter.package(n)


def paint():
    tasks=check(B)
    validate_frames(B,tasks)
    root=checked_dir(SHOW)
    refs=tests(B,[task[0] for task in tasks])
    results={}
    for n in PROGRAMS:
        with hot(n) as pl:
            rows=measure(pl,refs,n,root)
        store(K/(n+'_images.json'),rows)
        results[n]=quality(rows)
        print(n,results[n],flush=True)
    store(root/'scores.json',dict(quality=results,decision=digest(K/'decision.json')))


def audit_player(n):
    root=K/('Player_'+n)
    manifest=read(root/'manifest.json')
    assert manifest['files']==disk_hashes(root,manifest['files'])
    key=read(K/'lock.json')
    assert [digest(root/f) for f in ('scene.bin','vert.spv')]==key['programs'][n]
    for name,source in [('frag.spv',CENTROID/'centroid.spv'),('msaa.dll',base/'msaa.dll'),
                        ('player.py',base/'player.py')]:
        assert digest(root/name)==digest(source)
    report=read(K/(n+'_runtime.json'))
    assert report['asset_bytes']==sum(f.stat().st_size for f in root.iterdir())
    r,g=report['reload'],report['device']
    assert r['diagnostic']==manifest['checks']['1'] and len(r['diagnostic'])==7
    assert r['upload']==(root/'scene.bin').stat().st_size
    assert (r['control_B'],r['readbacks'],r['samples'],r['warm'])==(64,0,1110,48)
    assert g['readbacks']==0 and len(g['p95_ms'])==3
    assert g['gpu']==np.median(g['p95_ms']) and g['gpu']>0
    print(n,'GPU / host P95 ms',g['gpu'],r['p95'],'allocations',g['allocations'])


def audit(picks):
    tasks=check(B)
    validate_frames(B,tasks)
    show=read(SHOW/'scores.json')
    assert show['decision']==digest(K/'decision.json')
    rows={}
    for n in PROGRAMS:
        audit_player(n)
        rows[n]=read(K/(n+'_images.json'))
        assert [r['name'] for r in rows[n]]==[t[0] for t in tasks]
        assert quality(rows[n])==show['quality'][n]
        print(n,show['quality'][n])
    assert len(tasks)==len(picks)*16
    selected=[rows[picks[i//16]][i] for i in range(len(tasks))]
    print('P03K offline composition',quality(selected))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    choices=verify_inputs()
    {'reload':reload_players,'paint':paint,'audit':lambda:audit(choices)}[sys.argv[1]]()

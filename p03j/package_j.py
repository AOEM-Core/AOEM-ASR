"""Independent centroid-mode reload and offline picture check. No changes to the resident player."""
from local_j import *
from common_i import paths,data,CENTROID,sha,tests
from package_i import measured
from blind_i import measure,quality
import subprocess,shutil,json


def programs():
    return list(dict.fromkeys(read(J/'decision.json')['picks']+['exp','field1','p03']))


def package(n):
    root=checked_dir(J/('Player_'+n))
    src=paths(n)
    raw=data(n)
    assert [sha(raw),digest(src/'vert.spv')]==read(J/'lock.json')['programs'][n]
    (root/'scene.bin').write_bytes(raw)
    store(root/'controls.json',dict(meta,scene_sha256=sha(raw)))
    for k in ('player.py','msaa.dll'):
        shutil.copyfile(base/k,root/k)
    shutil.copyfile(src/'vert.spv',root/'vert.spv')
    shutil.copyfile(CENTROID/'centroid.spv',root/'frag.spv')
    with hot(n) as pl:
        fp=fingerprint(pl)
    store(root/'manifest.json',dict(format='ASR-03C-v1',files={f.name:digest(f) for f in root.iterdir()},
                                    checks={'1':fp}))
    raw=subprocess.check_output([sys.executable,'-I','-S','-B',str(root/'player.py'),
                                 '--aa','--check','--frames','1110'],cwd=root)
    log=json.loads(raw)
    assert log['diagnostic']==fp and (log['control_B'],log['readbacks'],log['samples'])==(64,0,1110)
    store(J/(n+'_runtime.json'),dict(device=measured(n,True),reload=log,
          asset_bytes=sum(f.stat().st_size for f in root.iterdir())))
    print('reload',n,log['p95'],flush=True)


def paint():
    tasks=check(B)
    validate_frames(B,tasks)
    root=checked_dir(p3/'Show03J')
    refs=tests(B,[r[0] for r in tasks])
    out={}
    for n in programs():
        with hot(n) as pl:
            rows=measure(pl,refs,n,root)
        store(J/(n+'_images.json'),rows)
        out[n]=quality(rows)
        print(n,out[n],flush=True)
    store(root/'scores.json',dict(quality=out,decision=digest(J/'decision.json')))


def audit():
    key=read(J/'lock.json')
    show=read(p3/'Show03J/scores.json')
    assert show['decision']==digest(J/'decision.json')
    rows={}
    for n in programs():
        root=J/('Player_'+n)
        manifest=read(root/'manifest.json')
        assert disk_hashes(root,manifest['files'])==manifest['files']
        assert [digest(root/f) for f in ['scene.bin','vert.spv']]==key['programs'][n]
        assert digest(root/'frag.spv')==key['files']['../Centroid01/centroid.spv']
        assert digest(root/'msaa.dll')==key['files']['../Release01/msaa.dll']
        m=read(J/(n+'_runtime.json'))
        r=m['reload']
        assert manifest['checks']['1']==r['diagnostic'] and len(r['diagnostic'])==7
        assert r['upload']==(root/'scene.bin').stat().st_size
        assert (r['control_B'],r['readbacks'],r['samples'])==(64,0,1110)
        assert m['device']['readbacks']==0 and m['device']['gpu']==np.median(m['device']['p95_ms'])
        images=read(J/(n+'_images.json'))
        assert [a['name'] for a in images]==[a[0] for a in check(B)]
        assert show['quality'][n]==quality(images)
        rows[n]=images
        print(n,m['device']['gpu'],r['p95'],m['device']['allocations'],show['quality'][n])
    picks=read(J/'decision.json')['picks']
    selected=[rows[name][16*i+k] for i,name in enumerate(picks) for k in range(16)]
    assert len(selected)==len(check(B))
    print('conditional offline composition',quality(selected))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1]=='reload':
        for n in programs():
            package(n)
    else:
        {'paint':paint,'audit':audit}[sys.argv[1]]()

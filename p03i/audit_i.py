"""Offline integrity checks, independent from selection, rendering and packaging."""
from blind_i import validate, quality, summarize
from common_i import (np, read, digest, disk_hashes, names, I, SRC, DEV, BLIND, G, p3,
                      validate_frames, TRACKS, gpu)
from capture_i import planned
from select_i import policy, costs, inputs, RULES
from design_i import design


def check_rows(r, count):
    assert len(r['rows']) == count and len(r['seq']) == count-1
    a, b = np.asarray(r['rows']), np.asarray(r['seq'])
    assert np.isfinite(a).all() and np.isfinite(b).all()
    assert (a>=0).all() and (b>=0).all() and min(a[:,2])>50 and min(b[:,4])>40
    np.testing.assert_allclose(a.mean(0)[:2], r['mae'], rtol=1e-12)
    np.testing.assert_allclose(b.mean(0), r['motion'], rtol=1e-12)


def references(folder, jobs, cache):
    validate_frames(folder,jobs)
    index = read(I/(cache+'.json'))
    assert list(index)==[j[0] for j in jobs]
    for tag, a,b,t,y,l,seed,split,g in jobs:
        pose,h,k = index[tag]
        assert pose == [a,b,t,y,l,g]
        assert digest(folder/(tag+'.exr')) == h == read(folder/(tag+'.json'))['exr_sha256']
        assert digest(I/cache/(tag+'.npz')) == k


def development(lock):
    d = design()
    assert d == read(I/'design.json')
    assert set(lock['code']) == set(RULES)
    assert set(lock['files']) == set(inputs()+['prereqs.json']+[n+'.json' for n in names])
    assert read(I/'Design03I_bind.json') == dict(lock=digest(I/'design.json'),script=digest(SRC/'cycles_i.py'))
    rec = {n:read(I/(n+'.json')) for n in names}
    for n,r in rec.items():
        old = read(G/(n+'.json'))
        assert old['pin'] == lock['programs'][n]
        assert r['gpu'] == old['gpu'] == np.median(old['times'])
        assert set(r['pairs']) == set(d['pairs']) and list(r['tracks']) == d['tracks']
        for group in r['pairs'].values():
            assert len(group)==12
            for pair in group:
                check_rows(pair,2)
        for track in r['tracks'].values():
            check_rows(track,24)
    assert policy(rec,costs(G,names)) == lock['policy']
    assert lock['policy']['automatic'] != 'p03'
    print('Replayed development policy and 18 settings',lock['policy']['automatic'],flush=True)


def coverage(report, jobs):
    assert set(report['shown']) == set(report['quality'])
    for n in report['shown']:
        measured = read(I/('coverage_'+n+'.json'))
        assert set(measured) == {'single','centroid'}
        for mode,rows in measured.items():
            assert [r['name'] for r in rows]==[j[0] for j in jobs]
            assert all(0 <= r['missing_lip'] <= r['empty'] <= r['roi'] for r in rows)
            assert quality(rows)==report['quality'][n][mode]
    assert report['centroid_passed'] == (not any(q['centroid']['fail'] for q in report['quality'].values()))


def runtime(lock):
    timing = read(I/'timing.json')
    assert set(timing)=={'p03',lock['policy']['automatic'],lock['policy']['deploy']}
    for n,t in timing.items():
        folder = I/('Player_'+n)
        manifest = read(folder/'manifest.json')
        assert disk_hashes(folder,manifest['files']) == manifest['files']
        assert set(f.name for f in folder.iterdir()) == set(manifest['files'])|{'manifest.json'}
        assert sum(f.stat().st_size for f in folder.iterdir()) == t['asset_bytes']
        structure = read(folder/'structure.json')
        assert structure['lock']==digest(I/'lock.json') and structure['candidate']==n
        assert [digest(folder/f) for f in ['scene.bin','vert.spv']] == lock['programs'][n]
        assert digest(folder/'frag.spv') == lock['files']['../Centroid01/centroid.spv']
        assert digest(folder/'msaa.dll') == lock['files']['../Release01/msaa.dll']
        for mode in ('single','centroid'):
            a = t[mode]
            assert len(a['p95_ms']) == len(a['wall_ms']) == 3 and a['readbacks']==0
            assert a['gpu'] == np.median(a['p95_ms']) and min(a['p95_ms'])>0
        log = read(I/('reload_'+n+'.json'))
        assert log['upload']==(folder/'scene.bin').stat().st_size
        assert log['diagnostic']==manifest['checks']['1'] and len(log['diagnostic'])==7
        assert (log['control_B'],log['readbacks'],log['samples'])==(64,0,1110)


def audit():
    lock = validate()
    development(lock)
    references(DEV, design()['jobs'], 'cache')
    jobs = planned()
    references(BLIND, jobs, 'holdout')
    for folder in (DEV,BLIND):
        plan = read(folder/'plan.json')
        assert plan['source_sha256'] == read(p3/'Design03H/plan.json')['source_sha256']
        assert plan['script_sha256'] == lock['code']['../p03/reference.py']
    region = read(I/'Region/test.json')
    assert region['lock']==lock['files']['Region/lock.json'] and region['plan']==digest(BLIND/'plan.json')
    report = read(p3/'Show03I/scores.json')
    assert report['lock']==digest(I/'lock.json')
    series = {n:read(I/('blind_'+n+'.json')) for n in names}
    for n,batch in series.items():
        assert list(batch)==list(TRACKS)
        for s,r in batch.items():
            check_rows(r,24)
            assert r['gpu']==gpu(n)
            assert [v[2] for v in r['rows']]==[v[2] for v in series['p03'][s]['rows']]
            assert [v[4:] for v in r['seq']]==[v[4:] for v in series['p03'][s]['seq']]
    assert summarize(lock,series)==report['result']
    coverage(report,jobs)
    runtime(lock)
    print('Verified',len(names),'programs, 300 references and caches, 96 held-out frames',report['lock'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    audit()

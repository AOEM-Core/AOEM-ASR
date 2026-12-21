"""Replay rankings and re-summarise every held-out program from recorded per-frame metrics."""
from blind_h import *
from select_h import panels
from design_h import experiment


def plain(x):
    return json.loads(json.dumps(x, allow_nan=False))


def rows(r, frames):
    assert len(r['rows']) == frames and len(r['seq']) == frames-1
    np.testing.assert_allclose(np.mean(r['rows'], axis=0)[:2], r['mae'], rtol=1e-12)
    np.testing.assert_allclose(np.mean(r['seq'], axis=0), r['motion'], rtol=1e-12)


def audit():
    root, jobs, lock = validate()
    design = read(H/'design.json')
    assert design == plain(experiment())
    validate_frames(p3/'Design03H', design['jobs'])
    a, b = [read(p3/d/'plan.json') for d in ('Design03H','Blind03H')]
    assert a['source_sha256'] == b['source_sha256'] == read(p3/'Blind03G/plan.json')['source_sha256']
    assert a['script_sha256'] == b['script_sha256'] == lock['code']['../p03/reference.py']
    for label, plan in [('Design03H',a), ('Blind03H',b)]:
        for task in plan['tasks']:
            f = p3/label/(task[0]+'.exr')
            assert digest(f) == read(f.with_suffix('.json'))['exr_sha256']
    assert read(H/'Design03H_bind.json')['lock'] == digest(H/'design.json')
    assert read(H/'Nose/blind.json')['lock'] == digest(H/'Nose/lock.json')
    assert read(H/'Nose/blind.json')['plan'] == digest(root/'plan.json')
    records = {n:read(H/(n+'.json')) for n in names}
    for n, r in records.items():
        old = read(G/(n+'.json'))
        assert old['pin'] == lock['programs'][n]
        assert r['gpu'] == old['gpu'] == np.median(old['times'])
        assert r['description'] == old['description']
        for group in r['groups'].values():
            assert len(group) == 6
            for pair in group:
                rows(pair, 2)
    assert plain(panels(records)) == [lock['rank'], lock['stability']]
    winners = {k:v['order'][0][1] for k, v in lock['rank'].items()}
    winners.update(deploy=lock['rank']['robust']['deploy'], fixed='exp', manual='p03')
    assert winners == lock['winners'] and lock['top'] == winners['deploy']
    official = p3/'Show03H/scores.json'
    stats = read(official if official.exists() else p3/'Show03HInspect/scores.json')
    assert stats['lock'] == digest(H/'lock.json')
    series = {n:read(H/('blind_'+n+'.json')) for n in names}
    if not official.exists():
        assert stats['accepted'] is False and stats['failures']['p03']
        for n, defects in stats['failures'].items():
            assert defects == [r for data in series[n].values() for r in data['failures']]
        edge = read(H/'edge.json')
        assert edge['lock'] == stats['lock']
        assert edge['single']['failures'] == {r['name']:[r['empty'], r['negative']] for r in stats['failures']['p03']}
        aa = read(H/'msaa.json')
        assert aa['diagnostic'] == read(base/'manifest.json')['checks']['1']
        assert aa['samples'] == 1110 and aa['control_B'] == 64 and aa['readbacks'] == 0
    trials = {}
    for k, s in enumerate(FREQUENCIES):
        batch = {n:v[s] for n, v in series.items()}
        for n, r in batch.items():
            rows(r, 24)
            assert r['gpu'] == records[n]['gpu']
        trials[s] = score_trial(batch, jobs[k*24:k*24+24], lock['rank'])
        assert plain(trials[s]) == stats['trials'][s]
    assert plain(summary(lock, trials)) == stats['summary']
    timing = read(H/'recheck.json')
    assert timing['lock'] == stats['lock']
    assert sorted(timing['programs']) == sorted({winners[w] for w in ('manual','legacyG','fixed','robust','deploy')})
    for n, r in timing['programs'].items():
        assert len(r['times']) == 3 and min(r['times']) > 0 and np.median(r['times']) == r['gpu']
    c = H/'Candidate'
    log = read(H/'reload.json')
    manifest = read(c/'manifest.json')
    for f, h in manifest['files'].items():
        assert digest(c/f) == h
    assert log['upload'] == (c/'scene.bin').stat().st_size
    assert read(c/'structure.json')['lock'] == stats['lock']
    assert log['diagnostic'] == manifest['checks']['0'] and len(log['diagnostic']) == 7
    assert log['samples'] == 1110 and log['control_B'] == 64 and log['readbacks'] == 0
    assert read(c/'structure.json')['candidate'] == lock['top']
    assert [digest(c/f) for f in ['scene.bin','vert.spv']] == lock['programs'][lock['top']]
    print('Verified', lock['top'], len(jobs), len(names), log['samples'], stats['lock'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    audit()

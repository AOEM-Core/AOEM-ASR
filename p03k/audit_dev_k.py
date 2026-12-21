"""Development-only audit from the two public group summaries. Requires NumPy."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rank_k as rank
from metrics_k import baselines


def reconcile(data, old):
    """Rebuild all P03J window observations from P03K per-frame summaries."""
    names = data['names']
    tracks = data['tracks']
    assert len(tracks) == 20 and sum(len(t['steps']) for t in tracks) == 400
    assert len(names) == 13 and names[:4] == ['p03', 'exp', 'rational', 'field1']
    history = [r['values'] for r in old['training']] + old['held']
    expected = np.array([[row[n] for n in names] for row in history])
    windows = []
    for track in tracks:
        steps = np.asarray(track['steps'])
        for start in range(0, len(steps)-15, 4):
            v = steps[start:start+16]
            windows.append(np.column_stack((v[:, :, :2].mean(0), v[:-1, :, 2:].mean(0), data['cost'])))
    assert expected.shape == (40, 13, 7)
    np.testing.assert_allclose(windows, expected, rtol=1e-12, atol=1e-14)
    scores = (expected / expected[:, :1]) @ rank.WEIGHTS
    truth, gap, _, phases = rank.truth(tracks, data['cost'])
    np.testing.assert_allclose(scores, truth, rtol=0, atol=1e-12)
    np.testing.assert_allclose(scores[:, 3]-scores[:, 1], gap.sum(1), rtol=0, atol=1e-12)
    print('40 windows x 13 programs, max score difference', abs(scores-truth).max())
    return scores, phases


def check_refits(data, theta):
    """Delete entire phases, including both speeds, then predict with unlabeled probes."""
    tracks = data['tracks']
    train = rank.stack(tracks, True)
    blocks = rank.solve(train, train, theta, holdout=True)
    phases = sorted({t['phase'] for t in tracks})
    assert len(phases) == 18
    maxima = np.zeros(2)
    for phase in phases:
        fit = [t for t in tracks if t['phase'] != phase]
        test = [dict(probe=t['probe']) for t in tracks if t['phase'] == phase]
        refit = rank.solve(rank.stack(fit, True), rank.stack(test, False), theta)
        for j, rows in enumerate(refit):
            original = blocks[j][train[j][1] == phase]
            np.testing.assert_allclose(original, rows, rtol=1e-9, atol=1e-10)
            maxima[j] = max(maxima[j], abs(original-rows).max())
    print('18 refits vs block deletion, max abs diff (frame, transition)', maxima)
    return rank.summarize(blocks, tracks, data['cost'])


def audit():
    def read(stage):
        return json.loads((HERE.parent/'reports'/f'P03{stage}-groups.json').read_text('utf8'))

    old, current = read('J'), read('K')
    data = current['training']
    truth, phases = reconcile(data, old)
    policy = rank.choose(data)
    assert policy['theta'] == current['theta']
    predicted, parts, _ = check_refits(data, policy['theta'])

    # Six earlier J controls and eight new preannounced controls. No K outcomes.
    for label, features in [('J', old['features']), ('K', [p['x'] for p in current['probes']])]:
        ref = baselines(old, features)
        err = max(abs(row['linear']-row['j_gap']) for row in ref)
        assert err < 2e-14
        print(label, 'same-weight linear identity, max abs diff', err)

    delta = parts.sum(1)
    absolute_gap = predicted[:, 3]-predicted[:, 1]
    discrepancy = rank.equal(phases) @ abs(delta-absolute_gap)
    assert discrepancy > 1e-10
    print('K paired vs subtracted predictions, phase-balanced mean abs diff', discrepancy)

    # The offsets were tuned on these same out-of-phase predictions.
    # Report overlapping window counts as calibration diagnostics only.
    bad = truth[:, 1:] > rank.LIMIT
    for label, offset in [('raw', 0), ('calibrated', policy['alarm'])]:
        flags = predicted[:, 1:] + offset > rank.LIMIT
        print(label, 'development FP / FN', int((flags & ~bad).sum()), int((~flags & bad).sum()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    audit()

"""Read-only reconstruction of development choices, without holdout access."""
import numpy as np

import region_i as r


def check():
    lock = r.verify()
    exp, rat, nose = map(r.g.read, r.SOURCE)
    d, f, p = r.restore()
    assert d == [op[0] for source in (exp, rat) for op in source['ops']]
    reused = [v['24']['64']['program']['ops'] for k, v in nose['curves'].items()
              if k == 'D' or k.startswith('D_')]
    assert f == sorted(op[2] for pair in reused for op in pair)
    assert p == sorted(op[1] for pair in reused for op in pair)
    train, t = r.sample([r.g.p3/'Light03'/(row['id']+'.exr') for row in lock['train']], 64)
    dev, v = r.sample([r.g.p3/'Design03F'/(row['id']+'.exr') for row in lock['dev']], 64)
    assert t == lock['train'] and v == lock['dev']
    assert len(t) == 24 and len(v) == 12
    assert not {row['digest'] for row in t} & {row['digest'] for row in v}
    for seed in r.SEEDS:
        proposals = list(r.proposals(seed, (d, f, p)))
        assert len(proposals) == lock['steps']
        for arm in r.ARMS:
            fitted = []
            for j, proposal in enumerate(proposals, 1):
                for slot, terms in enumerate(proposal[arm]):
                    for k, tag in enumerate('DPF'):
                        source = 'DFP' if tag in arm else 'A'
                        assert terms[k] == proposal[source][slot][k]
                model = r.g.fit(train.reshape(-1, 21), proposal[arm])
                loss = float(r.g.error(dev, model).mean())
                assert np.isfinite(loss)
                fitted.append(dict(index=j, loss=loss, program=model))
            assert min(fitted, key=lambda m:m['loss']) == lock['winners'][str(seed)][arm]
    print('Verified', len(r.SEEDS)*len(r.ARMS)*lock['steps'], 'fits and all development selections')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    check()

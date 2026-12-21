"""Replay public P03J transfer decisions using just NumPy and aggregate statistics."""
from pathlib import Path
import json
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from transfer_j_tables import effects

ARMS = ['nose','lip','refitN','refitL','A','D','F','P','DFP']
CAPS = {'64':12, '324':64}
BANDS = ('upper','lower')


def export():
    # Private dependencies are loaded only when explicitly exporting aggregate values.
    from transfer_j import verify, g, TEST, OUT, LOCK, BLIND, SEEDS, STRATEGIES
    state = verify()
    test = g.read(TEST)
    assert list(STRATEGIES)==ARMS and test['lock']==g.digest(LOCK)
    assert test['plan']==g.digest(BLIND/'plan.json')
    times = g.read(OUT/'cost.json')
    out = dict(format='asr.p03j.transfer/1', arms=ARMS)
    for band in BANDS:
        branch, t = state['contest'][band], times[band]
        out[band] = {}
        for budget,cap in CAPS.items():
            rows = []
            for key in map(str,SEEDS):
                selected = branch['branches'][key][str(cap)]
                trial = test['contest'][band][key][str(cap)]
                valid = {**branch['base'],**selected['search']}
                name = selected['pick']
                assert name in ARMS and name==trial['pick']
                cost = [t[k][1] for k in ARMS[:4]]
                cost += [sum(r[1] for r in t[key][k][:cap]) for k in ARMS[4:]]
                rows.append(dict(pick=name, dev=[float(valid[k]['mae']) for k in ARMS],
                                 blind=[float(trial['scores'][k]['mae']) for k in ARMS],
                                 ns=list(map(int,cost)), draw_ns=int(t[key]['draw'][1])))
            out[band][budget] = rows
    out['cells'] = [[float(x[str(i)]['mae']) for i in range(16)] for x in test['attribution'].values()]
    return out


def replay(data):
    assert set(data)=={'format','arms','cells',*BANDS}
    assert data['format']=='asr.p03j.transfer/1' and data['arms']==ARMS
    print('strategy order',*ARMS)
    for band in BANDS:
        assert set(data[band])==set(CAPS)
        reference = np.mean([r['blind'] for r in data[band]['324']],0)
        for total,cap in CAPS.items():
            rows = data[band][total]
            assert len(rows)==6 and 4+5*cap==int(total)
            assert all(set(r)=={'dev','blind','pick','ns','draw_ns'} for r in rows)
            dev,blind,ns = (np.asarray([r[k] for r in rows],float) for k in ('dev','blind','ns'))
            draw = np.asarray([r['draw_ns'] for r in rows],float)
            assert draw.shape==(6,) and np.isfinite(draw).all() and (draw>=0).all()
            for v in (dev,blind,ns):
                assert v.shape==(6,9) and np.isfinite(v).all() and (v>=0).all()
            pick = dev.argmin(1)
            actual = [ARMS[i] for i in pick]
            assert actual==[r['pick'] for r in rows]
            loss = blind[np.arange(len(rows)),pick]
            regret = loss-blind.min(1)
            auto_ms = (ns.sum(1)+draw).mean()/1e6
            standalone = ns.mean(0)
            standalone[4:] += draw.mean()
            print(band,total,'picks',*actual,'oracle',*[ARMS[i] for i in blind.argmin(1)])
            print('arm MAE',blind.mean(0),'ms',standalone/1e6)
            print('auto MAE',loss.mean(),'ms',auto_ms,'regret mean/max',regret.mean(),regret.max())
            print('gain vs A64 and nose (%)',100*(1-loss.mean()/reference[[4,0]]))
    cells = np.asarray(data['cells'],float).T
    assert cells.shape==(16,8) and np.isfinite(cells).all() and (cells>=0).all()
    contribution = effects(cells)
    delta = (cells[0]-cells[15]).mean()
    print('cell MAE',cells.mean(1))
    print('D F P R mean',contribution.mean(1),'min',contribution.min(1),'max',contribution.max(1))
    print('drop (%)',100*delta/cells[0].mean(),'shares (%)',100*contribution.mean(1)/delta)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    if sys.argv[1:]==['--export']:
        out = export()
        print(json.dumps(out,indent=1,allow_nan=False))
    elif not sys.argv[1:]:
        replay(json.loads((HERE.parent/'reports/P03J-transfer.json').read_text('utf8')))
    else:
        raise SystemExit('Expected no arguments or --export')

"""Replay P03K transfer with NumPy and aggregate numbers only."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARMS = ['nose','lip','refitN','refitL','A','D','F','P','DFP']
ZONES = ('chin','nasal','upper','lower')
CAPS = {'64':'12','324':'64'}
FORMAT = 'asr.p03k.transfer/1'


def export():
    from transfer_k import j,g,NEW,verify,LOCK,TEST,COST,BLIND
    lock,old,result = verify(),j.verify(),g.read(TEST)
    assert result['lock']==g.digest(LOCK) and result['plan']==g.digest(BLIND/'plan.json')
    assert ARMS==list(j.STRATEGIES)
    data = dict(format=FORMAT,arms=ARMS,lock=result['lock'],prior=lock['code']['cheek_lock'])
    def tracks(row):
        means = np.asarray(row['frames']).reshape(8,16).mean(1)
        np.testing.assert_allclose(means,row['tracks'],rtol=1.e-12)
        np.testing.assert_allclose(means.mean(),row['mae'],rtol=1.e-12)
        return means.tolist()
    for zone in ZONES:
        src = lock if zone in NEW else old
        state = src['contest'][zone]
        held = result['contest'][zone]
        times = g.read(COST if zone in NEW else j.OUT/'cost.json')[zone]
        target = dict(matched=tracks(held['matched']))
        for budget,cap in CAPS.items():
            rows = []
            for seed in map(str,j.SEEDS):
                dev = state['branches'][seed][cap]
                valid = {**state['base'],**dev['search']}
                scores = {**held['base'],**held['branches'][seed][cap]}
                elapsed = [times[k][1] for k in j.FIXED]
                elapsed += [sum(c[1] for c in times[seed][k][:int(cap)]) for k in j.SEARCH]
                rows.append(dict(pick=dev['pick'],dev=[valid[n]['mae'] for n in ARMS],
                                 tracks=[tracks(scores[n]) for n in ARMS],
                                 ns=elapsed,draw_ns=times[seed]['draw'][1]))
            target[budget] = rows
        data[zone] = target
    return data


def array(values,shape):
    a = np.asarray(values,float)
    assert a.shape==shape and np.isfinite(a).all() and (a>=0).all()
    return a


def summary(rows):
    assert len(rows)==6
    assert all(set(row)=={'pick','dev','tracks','ns','draw_ns'} for row in rows)
    dev = array([row['dev'] for row in rows],(6,9))
    picks = dev.argmin(axis=1)
    assert [ARMS[k] for k in picks]==[row['pick'] for row in rows]
    held = array([row['tracks'] for row in rows],(6,9,8))
    ns = array([row['ns'] for row in rows],(6,9))
    draw = array([row['draw_ns'] for row in rows],(6,))
    # Four fixed programs are reused across seeds. The other five are prefixes.
    for a in (dev,held,ns):
        assert np.all(a[:,:4]==a[0,:4])
    means = held.mean(2)
    oracle = means.argmin(axis=1)
    chosen = held[np.arange(len(rows)),picks]
    regret = chosen.mean(1)-means.min(1)
    return dict(picks=[ARMS[i] for i in picks],oracle=[ARMS[i] for i in oracle],
                regret=regret,terms=means.mean(0),tracks=chosen.mean(0),a=held[:,4].mean(0),
                ns=ns,draw=draw,dev=dev,base=held[0,:4])


def replay(data):
    assert set(data)=={'format','arms','lock','prior',*ZONES}
    assert data['format']==FORMAT and data['arms']==ARMS
    print('strategies',*ARMS)
    for zone in ZONES:
        z = data[zone]
        assert set(z)=={'matched',*CAPS}
        matched = array(z['matched'],(8,))
        s,t = (summary(z[b]) for b in CAPS)
        assert np.all(s['base']==t['base']) and np.all(s['dev']>=t['dev'])
        assert np.all(s['ns']<=t['ns']) and np.all(s['draw']==t['draw'])
        baseline = t['a']
        assert baseline.mean()>0
        print(zone,'A64 MAE and ms',baseline.mean(),(t['ns'][:,4]+t['draw']).mean()/1e6)
        for (budget,cap),r in zip(CAPS.items(),(s,t),strict=True):
            assert 4+int(cap)*5==int(budget)
            loss = r['tracks']
            print('budget',budget,'picks',*r['picks'],'oracle',*r['oracle'])
            print('arm means',*r['terms'])
            print('auto MAE and ms',loss.mean(),(r['ns'].sum(1)+r['draw']).mean()/1e6,
                  'regret mean / max',r['regret'].mean(),r['regret'].max())
            print('gain vs A64 (%)',100*(1-loss.mean()/baseline.mean()),
                  'track wins',sum(loss<baseline),'worst MAE',loss.max())
        print('same frames, nose vs target RGB',matched.mean(),s['base'][2].mean(),
              'source wins',sum(matched<s['base'][2]))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    if sys.argv[1:]==['--export']:
        print(json.dumps(export(),indent=1,allow_nan=False))
    elif not sys.argv[1:]:
        replay(json.loads((ROOT/'reports/P03K-transfer.json').read_text('utf8')))
    else:
        raise SystemExit('Expected no arguments or --export')

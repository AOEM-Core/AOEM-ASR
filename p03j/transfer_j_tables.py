"""Aggregate frozen transfer outcomes. A synthetic decomposition test needs only NumPy."""
from itertools import permutations
import sys

import numpy as np


def effects(loss):
    """Mean marginal loss drop across all orders. Axis zero contains the 16 cells."""
    out = np.zeros((4, *loss.shape[1:]))
    for order in permutations(range(4)):
        old = 0
        for k in order:
            new = old | (1<<k)
            out[k] += (loss[old]-loss[new])/24
            old = new
    np.testing.assert_allclose(out.sum(axis=0),loss[0]-loss[15],rtol=1e-10,atol=1e-12)
    return out


def check():
    # An interaction shared equally between direction and fit region.
    x=np.arange(16)
    loss=np.stack([16-2*(x&1)-3*((x>>2)&1)-8*((x&9)==9), x*0],axis=1)
    np.testing.assert_allclose(effects(loss),[[6,0],[0,0],[3,0],[4,0]])
    print('16-cell contributions and zero-effect check passed')


def tabulation():
    from transfer_j import (verify,TEST,LOCK,OUT,BANDS,STRATEGIES,FIXED,SEARCH,g,BLIND,
                            LIMIT,SEEDS,select)
    lock=verify()
    result=g.read(TEST)
    assert result['lock']==g.digest(LOCK) and result['plan']==g.digest(BLIND/'plan.json')
    time=g.read(OUT/'cost.json')
    for zone in BANDS:
        state=lock['contest'][zone]
        raw=result['contest'][zone]
        print('## '+('上面颊' if zone=='upper' else '下面颊')+'\n')
        print('|策略|开发 MAE|盲测 MAE|胜 A|平 A|盲测六轨中最差均值|构造与开发评价 ms|')
        print('|---|---:|---:|---:|---:|---:|---:|')
        for k in (*STRATEGIES,'auto64','auto324'):
            cap = str(LIMIT) if k=='auto64' else '64'
            vals=[]
            for seed in map(str,SEEDS):
                r=raw[seed][cap]
                dev={**state['base'],**state['branches'][seed][cap]['search']}
                assert r['pick']==select(dev)
                choice = r['pick'] if k.startswith('auto') else k
                arm=r['scores'][choice]
                np.testing.assert_allclose(np.mean(arm['frames']),arm['mae'])
                np.testing.assert_allclose(np.mean(arm['tracks']),arm['mae'])
                cost=time[zone][seed]
                # All stand-alone plans are charged the full common draw when they need it.
                fixed = [k] if k in FIXED else (FIXED if k.startswith('auto') else [])
                draws = [k] if k in SEARCH else (SEARCH if k.startswith('auto') else [])
                elapsed = sum(time[zone][s][1] for s in fixed)
                if draws:
                    elapsed += cost['draw'][1]+sum(v[1] for s in draws for v in cost[s][:int(cap)])
                vals.append([dev[choice]['mae'],arm['mae'],arm['mae']<raw[seed]['64']['scores']['A']['mae'],
                             arm['mae']==raw[seed]['64']['scores']['A']['mae'],elapsed/1.e6,*arm['tracks']])
            a=np.array(vals)
            print(f'|{k}|{a[:,0].mean():.8f}|{a[:,1].mean():.8f}|{int(a[:,2].sum())}|{int(a[:,3].sum())}|'
                  f'{a[:,5:].mean(0).max():.8f}|{a[:,4].mean():.3f}|')
        print()
        print('|总候选数|六个种子的开发首选|六个种子的事后首选|平均遗憾|最差遗憾|')
        print('|---|---|---|---:|---:|')
        for cap,budget in [('12',64),('64',324)]:
            picks,oracle,gaps=[],[],[]
            for seed in map(str,SEEDS):
                trial=raw[seed][cap]
                picks.append(trial['pick'])
                best=select(trial['scores'])
                oracle.append(best)
                gap=trial['scores'][picks[-1]]['mae']-trial['scores'][best]['mae']
                assert abs(trial['regret']-gap)<1.e-12
                gaps.append(gap)
            print(f"|{budget}|{' / '.join(picks)}|{' / '.join(oracle)}|{np.mean(gaps):.8f}|{max(gaps):.8f}|")
        print()

    print('## 归因复核\n')
    print('|方向 D|响应 F|尺度 P|拟合区域 R|上面颊盲测 MAE|')
    print('|---|---|---|---|---:|')
    yy=np.array([[row[str(i)]['mae'] for row in result['attribution'].values()] for i in range(16)])
    for i,a in enumerate(yy):
        bits='|'.join(str((i>>k)&1) for k in range(4))
        print(f'|{bits}|{a.mean():.8f}|')
    print()
    print('|替换项|平均 MAE 降幅|八个配对最小值|最大值|')
    print('|---|---:|---:|---:|')
    for k,v in zip(('方向','响应','尺度','拟合区域'),effects(yy),strict=True):
        print(f'|{k}|{v.mean():+.8f}|{v.min():+.8f}|{v.max():+.8f}|')
    print()
    assert len(result['attribution'])==8
    np.testing.assert_allclose(yy[15],result['contest']['upper'][str(SEEDS[0])]['64']['scores']['nose']['mae'],
                               rtol=1e-9,atol=1e-11)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    if sys.argv[1:] == ['check']:
        check()
    else:
        tabulation()

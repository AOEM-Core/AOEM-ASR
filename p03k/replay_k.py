"""Recompute choices before opening held observations. Needs only public aggregates and NumPy."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
from rank_k import choose,forecast
from metrics_k import baselines,compare

REPORTS=HERE.parent/'reports'


def read(label):
    return json.loads((REPORTS/(label+'.json')).read_text('utf8'))


def matching(a,b):
    if isinstance(b,float):
        np.testing.assert_allclose(a,b,rtol=1e-8,atol=1e-10)
    elif isinstance(b,list):
        assert isinstance(a,list)
        for k,v in zip(a,b,strict=True):
            matching(k,v)
    elif isinstance(b,dict):
        assert a.keys()==b.keys()
        for k in b:
            matching(a[k],b[k])
    else:
        assert type(a)==type(b) and a==b


def replay(d):
    assert d['format']=='asr.p03k.groups/1'
    tr=d['training']
    assert len(tr['tracks'])==20 and len({a['phase'] for a in tr['tracks']})==18
    assert sum(len(a['steps']) for a in tr['tracks'])==400
    policy=choose(tr)
    assert policy['theta']==d['theta']
    pred=forecast(tr,[dict(probe=row['probe']) for row in d['probes']],policy)
    refs=baselines(read('P03J-groups'),[row['x'] for row in d['probes']])
    matching(pred,d['pred'])
    matching(refs,d['refs'])
    assert [p['pick'] for p in pred]==d['picks']
    return policy,pred,refs


def table(labels,rows):
    print('|'+labels.replace(' ','|')+'|')
    print('|'+'---|'*len(labels.split()))
    for row in rows:
        assert len(row)==len(labels.split())
        print('|'+'|'.join(map(str,row))+'|')
    print()


def tables(d,policy,out):
    print('# P03K　相对风险和高光方向复算\n')
    print('[报告](P03K.md) · [预选记录](P03K-groups.json) · [盲测汇总](P03K-held.json) · [复算入口](../p03k/README.md)\n')
    print('## 开发阶段的相位留组结果\n')
    print('每个独立相位总权重相同。pose 是移除候选特征及调制尺度的联合消融，未参与主模型选择。表中的配对遗憾只在 exp 和 field1 中取较优者。开发目标、遗憾和预测差 MAE 为原始 E 单位。\n')
    table('特征 带宽 正则 目标 平均配对遗憾 最坏配对遗憾 排序正确率 涨跌正确率 预测差MAE',
          [[*r['theta'],*[f"{r[k]:.6f}" for k in ('objective','regret','worst','sign','trend','delta_mae')]] for r in policy['grid']])
    print('## 每段的独立结果\n')
    print('所有差值用 field1 减 exp，单位为基准百分点。负值表示 field1 更优。支持数是 18 次删相位后仍与原始判断同向的次数。拒绝时保留 exp。事后最佳含人工。\n')
    table('段 速度 J预测 配对预测 实测 支持数 拒绝 原始 最终 事后最佳 最终遗憾',
          [[i+1,'中' if i in (0,4) else '快',f"{100*b['j_gap']:+.4f}",f"{r['pred']:+.4f}",f"{r['actual']:+.4f}",
            round(18*p['votes']),'是' if p['reject'] else '否',r['raw'],r['pick'],r['winner'],f"{r['regret']:.4f}"]
           for i,(p,b,r) in enumerate(zip(d['pred'],d['refs'],out['segments'],strict=True))])
    print('遗憾以每段全部 13 个程序为参照。切换以 exp 为起点，计入所有改选。固定程序只是对照。\n')
    table('方法 八段程序 平均遗憾 最差遗憾 快速遗憾 改好 改差或持平',
          [[k,' / '.join(v['picks']),*[f"{100*v[n]:.4f}" for n in ('avg','worst','fast')],v['good'],v['bad']]
           for k,v in out['strategies'].items()])
    table('差值方法 优劣方向正确段数 差值MAE百分点',
          [[k,v['hits'],f"{100*v['mae']:.4f}"] for k,v in out['pair'].items()])
    print('## 亮度和时间变化\n')
    print('每段 15 对相邻状态。涨跌以共同可见表面的 P95 变化符号计分，MAE 用线性亮度单位。\n')
    table('方法 总正确数 各段正确数 MAE',[[k,v['hits'],' / '.join(map(str,v['segments'])),f"{v['mae']:.7f}"] for k,v in out['trend'].items()])
    print('下表的 P95 和覆盖指两程序的变化误差之差，采用 P03 单采样口径。数值为已乘权重的基准百分点。\n')
    table('段 P95预测 P95实测 覆盖预测 覆盖实测 可见亮度涨跌命中',
          [[i+1,*[f"{100*x:+.4f}" for k in (4,5) for x in (p['parts'][k],a[k])],
            out['trend']['learned']['segments'][i]] for i,(p,a) in enumerate(zip(d['pred'],out['components'],strict=True))])
    print('## 失效预警\n')
    print('每段检查 12 个自动候选，E 严格大于 1.03 即失效。direct 为程序分值原始预警，guard 为加单侧余量的预警。拒绝切换与预警独立。\n')
    table('预警 命中 正确排除 误报 漏报',[[k,v['tp'],v['tn'],v['fp'],v['fn']] for k,v in out['alarms'].items()])
    table('段 误报 漏报',[[i+1,', '.join(v['fp']) or '—',', '.join(v['fn']) or '—'] for i,v in enumerate(out['segments'])])
    print('## 全部实测综合分和开发期预警余量\n')
    table('程序 1 2 3 4 5 6 7 8 余量',
          [[n,*[f"{r['scores'][n]:.6f}" for r in out['segments']],f"{a:.3f}"]
           for n,a in zip(d['training']['names'],[0]+policy['alarm'],strict=True)])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    data=read('P03K-groups')
    policy,pred,refs=replay(data)
    if '--before' in sys.argv:
        print(policy['grid'][0],policy['reject'],data['picks'])
    else:
        # Use the recorded (pre-capture) values for printed scores after recomputing them above.
        out=compare(data['pred'],data['refs'],read('P03K-held'),data['probes'])
        if '--tables' in sys.argv:
            tables(data,policy,out)
        else:
            for key in ('pair','trend','alarms','hits'):
                print(key,out[key])
            for k,r in out['strategies'].items():
                print(k,r['avg'],r['worst'],r['fast'],r['good'],r['bad'])

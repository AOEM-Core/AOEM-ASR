"""Re-run P03J using public group statistics only. Requires NumPy."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
from selector_j import select,CAP
from metrics_j import compare


def read_public():
    return json.loads((HERE.parent/'reports/P03J-groups.json').read_text('utf8'))


def replay(data):
    if data['format']!='asr.p03j.groups/1':
        raise ValueError('format')
    sel=select(data['training'],data['features'])
    assert sel['theta']==data['theta']
    assert [r['pick'] for r in sel['conditional']]==data['picks']
    assert [r['alerts'] for r in sel['conditional']]==data['alarms']
    for row in sel['conditional']:
        assert max(row['mass'].values())<=CAP+1e-12
    if 'held' not in data:
        return sel,None
    result=compare(sel,data['old'],data['held'])
    for key,row in result['strategies'].items():
        assert abs(data['regret'][key]-row['avg'])<1e-12
    return sel,result


def table(cols,rows):
    print('|'+cols.replace(' ','|')+'|')
    print('|'+'---|'*len(cols.split()))
    for row in rows:
        assert len(row)==len(cols.split())
        print('|'+'|'.join(str(v) for v in row)+'|')
    print()


def dump(d,sel,res):
    print('# P03J　条件化选型复算\n')
    print('[主报告](P03J.md) · [公开汇总](P03J-groups.json) · [预先规定的比较](../p03j/protocol.md)\n')
    print('## 开发阶段\n')
    print('共 45 组规则。每次留出整组相位，按预先规定的目标取最小值。平均遗憾和最坏遗憾对照自动池，保留原始计分单位。\n')
    table('特征 带宽 劣化系数 平均遗憾 最差遗憾 预测MAE 误报占比 漏报占比 目标',
          [[*r['theta'],*[f"{r[k]:.7f}" for k in ('mean','worst','mae','fp','fn','loss')]] for r in sel['cv']])
    print('## 六段盲测前的决定\n')
    table('段 程序 次选 风险差 K权重 最大相位权重 预警程序',
          [[i,r['pick'],r['order'][1],f"{r['risk'][r['order'][1]]-r['risk'][r['pick']]:.6f}",
            f"{100*r['mass']['k']:.2f}%",f"{100*max(r['mass'].values()):.2f}%",', '.join(r['alerts']) or '—']
           for i,r in enumerate(sel['conditional'],1)])
    print('## 完整删除复核\n')
    print('每行给出删去该组全部观测后，固定与重选参数的六段决定。track 只删一条轨迹，phase 同时删同种子的成对轨迹。重选时也重新选择特征集。变动数对比未删时的预选。\n')
    def changes(z):
        return sum(a!=b for a,b in zip(d['picks'],z,strict=True))
    table('删除 固定结果 变动 重选规则 重选结果 变动',
          [[k,' / '.join(r['fixed']),changes(r['fixed']),str(r['theta']),
            ' / '.join(r['refit']),changes(r['refit'])] for k,r in sel['deleted'].items()])
    if res is None:
        return
    print('## 实测\n')
    print('第 1、5 段为中速，其余为快速。下表列出 13 个程序的 E，越小越好。人工每段为 1。\n')
    table('程序 1 2 3 4 5 6 均值',[[n,*[f'{v:.6f}' for v in y],f'{np.mean(y):.6f}'] for n,y in res['E'].items()])
    print('逐段事后最佳依次为 '+'、'.join(res['oracle'])+'。\n')
    print('遗憾单位为基准百分点，基准池含人工。自动池列排除人工重新取事后最优。I 为 P03I 冻结规则，equal 与各特征组均与主规则使用同一份开发资料。\n')
    table('方法 选择 均分 平均遗憾 最差遗憾 快速遗憾 自动池',
          [[k,' / '.join(v['picks']),f"{v['mean']:.6f}",*[f'{100*v[z]:.4f}' for z in ('avg','worst','fast')],
            '—' if v['auto_avg'] is None else f"{100*v['auto_avg']:.4f}"] for k,v in res['strategies'].items()])
    print('## 风险预警\n')
    print('每个方法用相同的 6 × 12 个单段判断。误报、漏报为计数。I 使用冻结的快速报警名单，原始评价单位为两轨中较差者，应用到单段仅作静态对照。\n')
    table('方法 命中 误报 正确排除 漏报 预测MAE',
          [[k,*[v[z] for z in ('tp','fp','tn','fn')],f"{v['mae']:.6f}"] for k,v in res['alerts'].items()])
    table('段 命中 正确排除 误报 漏报',
          [[i,v['tp'],v['tn'],', '.join(v['false']) or '—',', '.join(v['missed']) or '—']
           for i,v in enumerate(res['alerts']['conditional']['rows'],1)])
    print('## 每段预测和实测差值\n')
    print('预测分是已知条件下的邻域均值。差值为条件首选减指数的实际分项贡献，乘以 100，正值使结果变差。\n')
    from selector_j import WEIGHTS
    def one(i,row):
        v=d['held'][i]
        a=row['pick']
        diff=100*WEIGHTS*(np.array(v[a])-v['exp'])/v['p03']
        return [i+1,a,f"{row['forecast'][a]:.6f}",f"{res['E'][a][i]:.6f}",*[f'{t:+.4f}' for t in diff]]
    table('段 选择 预测 实测 光泽 峰区 同点帧差 重心 亮度P95 覆盖 设备',
          [one(i,r) for i,r in enumerate(sel['conditional'])])

    print('## 事后诊断　两个首选程序为什么换位\n')
    print('差值均为 field1 减 exp，以基准百分点表示。负值代表 field1 误差较低。删轨统计按 14 条开发轨迹逐一删除，记录改变主决策的次数。未据此更改策略。\n')
    from selector_j import kernel,matrix
    names,x,y,_,groups=matrix(d['training'])
    mode,h,_=sel['theta']
    test=np.asarray(d['features'])
    weights=kernel(x,groups,test,mode,h)
    diff=100*(y[:,names.index('field1')]-y[:,names.index('exp')])
    keys=sorted(set(groups))
    contrib=np.array([weights[:,groups==k]@diff[groups==k] for k in keys])
    delta=100*(np.asarray(res['E']['field1'])-res['E']['exp'])
    def diagnose(i,p):
        predicted=100*(p['forecast']['field1']-p['forecast']['exp'])
        np.testing.assert_allclose(predicted,contrib[:,i].sum(),atol=1.e-10)
        def flips(attr):
            return sum(v[attr][i]!=p['pick'] for k,v in sel['deleted'].items() if k.startswith('track_'))
        return [i+1,f'{predicted:+.4f}',f'{delta[i]:+.4f}',f'{contrib[keys.index("k"),i]:+.4f}',
                flips('fixed'),flips('refit')]
    table('段 预测差 实测差 K对预测差的贡献 固定删轨改选 重选删轨改选',
          [diagnose(i,p) for i,p in enumerate(sel['conditional'])])
    print('以下逐项列出第六段的预测差和实测差。预测按相同的相位权重分解，单项劣化系数已由开发集选为零。\n')
    def parts(r):
        return 100*WEIGHTS*(np.asarray(r['field1'])-r['exp'])/r['p03']
    expected=weights[5]@np.array([parts(r['values']) for r in d['training']])
    actual=parts(d['held'][5])
    np.testing.assert_allclose([expected.sum(),actual.sum()],[contrib[:,5].sum(),delta[5]],atol=1.e-10)
    table('误差项 预测差 实测差 实测减预测',
          [[name,f'{a:+.4f}',f'{b:+.4f}',f'{b-a:+.4f}'] for name,a,b in
           zip(('光泽','峰区','同点帧差','重心','亮度P95','覆盖','设备'),expected,actual,strict=True)])

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    d=read_public()
    s,r=replay(d)
    if '--tables' in sys.argv:
        dump(d,s,r)
    else:
        print(s['cv'][0],d['picks'])
        if r:
            for k,v in r['strategies'].items():
                print(k,v['avg'],v['worst'],v['fast'])

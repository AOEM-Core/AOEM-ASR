"""Aggregate-only Markdown, no images, asset paths, parameters or calibration arrays."""
from common_h import *
from rank_h import MIX
from arcs_h import FREQUENCIES
from design_h import FACTORS


def row(*args):
    print('|'+'|'.join(f'{x:.6f}' if isinstance(x, (float,np.floating)) else str(x) for x in args)+'|')


def head(*keys):
    print()
    row(*keys)
    row('---', *(['---:']*(len(keys)-1)))


def report():
    lock = read(H/'lock.json')
    official = p3/'Show03H/scores.json'
    tests = read(official if official.exists() else p3/'Show03HInspect/scores.json')
    assert tests['lock'] == digest(H/'lock.json')
    summary = tests['summary']
    trials = tests['trials']
    records = {n:read(H/(n+'.json')) for n in names}
    blind = {n:read(H/('blind_'+n+'.json')) for n in names}
    design = read(H/'design.json')
    ref = read(p3/'Blind03H/plan.json')['tasks']
    print('# P03H　数值附表\n\n[主报告](P03H.md) · [复核步骤](../p03h/README.md)')
    if not official.exists():
        print('\n原单采样验收中止，以下为保留全部帧的诊断结果。程序与排名规则仍取自原锁。')
    print('\n## 速度覆盖\n\n每条轨迹只取 23 个相邻帧对。速度是每帧的绝对步长。括号内为该轨迹超过开发集中最大步长的帧对数。')
    head('轨迹','主灯倍率','灯向 °','偏航 °','口型进度')
    for k, s in enumerate(FREQUENCIES):
        j = ref[24*k:24*(k+1)]
        poses = np.array([[t[8], t[5], t[4], t[1]+t[3]] for t in j])
        delta = abs(np.diff(poses, axis=0))
        row(s, *[f'{a.mean():.4f}（{int((a>b+1e-8).sum())}）'
                 for a,b in zip(delta.T, design['steps']['fast'])])
    print('\n## 相同盲测上的预选表现\n\nE 为三轨平均综合分，低为优。遗憾按 13 个程序计算，固定遗憾与全程最优的单个程序对比。另列排除人工的 12 候选平均遗憾和平均 Kendall τ。开发 τ 是对其余组合环境排名的平均相关，开发分数相同时按程序名排序。')
    head('选型', '程序','E','平均遗憾','最坏遗憾','固定遗憾','12 候选遗憾','盲测 τ','开发 τ')
    for k, r in summary['selectors'].items():
        row(k, r['name'], r['mean'], r['mean_regret'], r['worst'], r['fixed_regret'],
            r.get('auto_regret','—'), r.get('auto_tau','—'), lock['stability'].get(k,'—'))
    print('\n## 每个程序的综合分\n\n开发均分和最坏分只统计六个组合环境。风险包含稳定性和描述长度项。盲测列按原评分，P95 沿用 P03G 的同程序计时。')
    head('程序','开发均分','最坏','删口型最坏','风险','过门槛','P95 ms','a','b','c','平均 E')
    for n in names:
        d = lock['rank']['robust']['scores'][n]
        row(n, d['average'], d['worst'], max(d['loo']), d['pre'], int(d['eligible']),
            records[n]['gpu'], *[r['scores'][n] for r in trials.values()], summary['average'][n])
    print('\n## 独立与组合干预\n\n每行六对。单因素与组合共享起始画面。覆盖误差为亮区比例变化的绝对误差，表内为比例单位。分式相对人工的七项贡献顺序同主报告，单位为基准百分点。')
    def loss(n, g):
        return np.mean([vec(dict(p,gpu=records[n]['gpu'])) for p in records[n]['groups'][g]], axis=0)
    head('开发环境','人工覆盖','分式覆盖','指数覆盖','分式 E','指数 E','光泽','峰区','帧差','重心','峰值','覆盖','成本')
    for g in design['pairs']:
        b, r, e = [loss(n,g) for n in ('p03','rational','exp')]
        row(g, b[5], r[5], e[5], r/b@W, e/b@W, *(100*(r/b-1)*W))
    print('\n## 强组合中加入单一变化\n\n对每个起点计算分式覆盖误差减人工覆盖误差，再用全变化减去缺该因素的结果。正值代表加入该变化后分式的覆盖误差相对人工增大。四个对比有交互作用，不能相加。')
    head('因素','平均','正值数','m','a','i','o','u','f')
    def gap(g):
        return np.subtract(*[np.array([p['motion'][3] for p in records[n]['groups'][g]])
                             for n in ['rational','p03']])
    for g in FACTORS:
        v = gap('fast')-gap('without_'+g)
        row(g, v.mean(), int((v>0).sum()), *v)
    print('\n## 独立轨迹明细\n\n光泽和峰区为线性 RGB MAE。后三项位置、强度和覆盖分别以毫米、线性强度和比例为单位。最差组以各自轨迹内光泽和峰区的加权比确定。')
    head('轨迹','程序','光泽','峰区','帧差','重心','峰值','覆盖','最差口型','最差倍率','最差方向','E')
    for s, t in trials.items():
        for n in names:
            r = blind[n][s]
            def worst(g):
                block = t['strata'][n][g]
                key = max(block, key=lambda u:block[u]['ratio'])
                val = block[key]
                if g == 'mouth':
                    key = 'maiouf'[int(key)-12]
                return f"{key} {val['ratio']:.4f}"
            row(s, n, *r['mae'], *r['motion'][:4], worst('mouth'), worst('gain'), worst('azimuth'), t['scores'][n])
    print('\n## 计时复查\n\nGPU 时间均为毫秒，在盲测结束后独立复测，不参与重新排序。')
    head('程序','锁定成本','第 1 轮','第 2 轮','第 3 轮','复测中位')
    for n, r in read(H/'recheck.json')['programs'].items():
        row(n, records[n]['gpu'], *r['times'], r['gpu'])


if __name__ == '__main__':
    report()
    from diagnose_h import dev, test
    dev()
    test()

"""Read-only diagnostics. No feedback to development, training, or deployment."""
from common_h import *
from design_h import FACTORS
from arcs_h import FREQUENCIES
from rank_g import tau
from tables_h import head, row


def dev():
    lock = read(H/'lock.json')
    rec = {n: read(H/(n+'.json')) for n in names}

    def metrics(group, n):
        return np.array([vec(dict(p, gpu=rec[n]['gpu'])) for p in rec[n]['groups'][group]])

    def rank(g):
        return [n for _, n in lock['rank'][g]['order']]

    print('\n## 速度变化与删组检查\n\n快减慢比较分式相对人工的覆盖误差差值，按同一起点相减。强组合比较恢复该变量前后。删组范围每次去掉一个起点，正值代表相对人工更差。τ 对比 12 个候选在两种环境下的预选排序。')
    head('干预','因素','差值均值','中位数','正值数','删组最小','删组最大','τ')
    for mode in ('快减慢','强组合'):
        for factor in FACTORS:
            g, j = ((factor+'_fast', factor+'_slow') if mode == '快减慢'
                    else ('fast', 'without_'+factor))
            def diff(a):
                return (metrics(a, 'rational')-metrics(a, 'p03'))[:, 5]
            v = diff(g)-diff(j)
            leave = (v.sum()-v)/(len(v)-1)
            row(mode, factor, v.mean(), np.median(v), int((v > 0).sum()), min(leave),
                max(leave), tau(rank(g), rank(j)))


def test():
    print('\n## 误差来源复核\n\n每项为相对人工的加权变化，单位为基准百分点。合计为综合分与 1 的差乘以 100。最后一列只在算术上将覆盖变化误差替换成人工值，其他六项不动。该列只解释归因，不改变评分和程序。')
    head('轨迹','程序','光泽','峰区','帧差','重心','峰值','覆盖','设备','合计','覆盖持平时合计')
    for stage, folder, tracks in [('G', G, 'ghi'), ('H', H, FREQUENCIES)]:
        r = {n:read(folder/('blind_'+n+'.json')) for n in ('p03','rational','exp')}
        for n in ('rational', 'exp'):
            effects = []
            for s in tracks:
                d = 100*W*(vec(r[n][s])/vec(r['p03'][s])-1)
                effects.append(d)
                row(stage+' '+s, n, *d, sum(d), sum(d)-d[5])
            d = np.mean(effects, axis=0)
            row(stage+' 均值', n, *d, sum(d), sum(d)-d[5])
    print('\n## 盲测内按变化量分层\n\n三条轨迹各 23 对，不跨轨迹。用开发中档步长分层。每组分别列实际覆盖误差均值和相对人工的增量。强度与灯向可能相关，分层不能隔离它们的效应。')
    head('因素','条件','对数','人工','分式','指数','分式减人工','指数减人工')
    jobs = read(p3/'Blind03H/plan.json')['tasks']
    signals = [read(H/('blind_'+n+'.json')) for n in ('p03','rational','exp')]
    err = np.array([np.concatenate([a[s]['seq'] for s in FREQUENCIES])[:,3] for a in signals])
    for var, idx, threshold in [('主灯', 8, .43), ('灯向', 5, 38), ('相机', 4, 4.5)]:
        step = abs(np.diff(np.array([j[idx] for j in jobs]).reshape(3,24), axis=1)).ravel()
        for label, mask in [('≤', step<=threshold), ('>', step>threshold)]:
            a,b,c = err[:,mask].mean(1)
            row(var, label+str(threshold), int(mask.sum()), a,b,c,b-a,c-a)


if __name__ == '__main__':
    dev()
    test()

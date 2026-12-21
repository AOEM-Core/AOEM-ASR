"""Print aggregate P03I tables from the locked selector and the independent run."""
from common_i import *
from risk_i import LABELS
from graph_i import METHODS, PENALTY
from metrics_i import totals
from capture_i import planned

TERMS = '光泽 峰区 同点帧差 重心 亮度P95 覆盖 设备'.split()


def table(title, cols, rows, note=''):
    if title:
        print('## '+title+'\n')
    if note:
        print(note+'\n')
    print('|'+cols.replace(' ','|')+'|')
    print('|'+'---|'*len(cols.split()))
    for r in rows:
        assert len(r)==len(cols.split()),(cols,r)
        print('|'+ '|'.join(f'{v:.7f}' if isinstance(v,float) else str(v) for v in r)+'|')
    print()


def paired(rec):
    def cov(prefix,phase=None):
        return float(np.mean([v['motion'][3] for j,b in rec['pairs'].items()
                              for i,v in enumerate(b) if j.startswith(prefix) and
                              (phase is None or i%2==phase)]))
    return [cov(k) for k in ('gainp','gainn','lightp','lightn')]+[
        cov(k,i) for k in ('mid','fast') for i in (0,1)]


def dev_tables(pol):
    names_by_risk = pol['rankings']['none']
    table('四块留一的规则选择','尾部 单项劣化 快速加权 四次首选 平均遗憾 最差遗憾 平均逆序率 目标值',
          [(*c['theta'],' / '.join(c['picks']),float(np.mean(c['regret'])),max(c['regret']),
            float(np.mean(c['reversals'])),c['objective']) for c in pol['cv']],
          '每次只用另外三块排名。留出顺序为负初相、正初相、开发中速 J、开发快速 K。遗憾相对该留出块的 12 个自动候选最小分。')
    def cost(n,m):
        return pol['scores'][n]['risk']+float(PENALTY*np.log2(pol['costs'][n][m]/pol['costs']['exp'][m]))
    rows = []
    for n in names_by_risk:
        s = pol['scores'][n]
        rows.append([n,s['pooled'],s['mean'],s['cvar'],s['downside'],s['risk'],
                     pol['costs'][n]['json'],cost(n,'json'),pol['costs'][n]['graph'],cost(n,'graph')])
    table('开发风险与复杂度','程序 普通均分 加权均分 最差四分之一 单项劣化 无惩罚风险 JSON字节 加长度项 图节点 加图项',rows)
    table('配对干预与连续轨迹','程序 '+' '.join(LABELS),
          [[n,*[pol['scores'][n]['env'][k] for k in LABELS]] for n in names_by_risk],
          '组内人工为 1。gain 和 light 为单独干预，mid 和 fast 同时变姿态、相机、主灯与灯向。0、1 代表从 −34°、+34° 出发。')
    table('开发组亮区覆盖变化绝对误差','程序 加亮 减暗 灯正向 灯反向 中速0 中速1 快速0 快速1',
          [[n,*paired(read(I/(n+'.json')))] for n in ['p03',*names_by_risk]],
          '同点亮度超过 0.016 的比例先求相邻变化，再与参考变化求绝对差。前四列固定姿态和视角，各取 12 对。后四列分别平均 6 个起点、4 种符号组合。')


def steps(jobs):
    rows = []
    for s in TRACKS:
        group = [j for j in jobs if j[7]==s]
        a = np.abs(np.diff([[j[8],j[5],j[4]] for j in group],axis=0))
        rows.append([s.upper(),*a.max(0).tolist(),*(a>[.65,58,7.2]).sum(0),*(a>[.93,96,7.4]).sum(0)])
    table('相邻帧步长','轨迹 主灯峰值 灯向峰值 视角峰值 超旧主灯 超旧灯向 超旧视角 超新主灯 超新灯向 超新视角',rows,
          '每轨 23 对。前一轮对照线为 0.65、58°、7.2°，本轮配对干预上限为 0.93、96°、7.4°。不跨轨拼接。')


def results(r,pol):
    tracks = r['tracks']
    table('逐轨综合分 E','程序 A中速 B快速 C中速 D快速 均分',
          [[n,*[t['E'][n] for t in tracks.values()],r['mean'][n]] for n in sorted(names,key=r['mean'].get)]+
          [[k,*[t[k] for t in tracks.values()],'—'] for k in ('auto_oracle','oracle')],
          'auto_oracle 为每轨 12 个自动候选事后最佳，oracle 还包括固定人工 P03。')
    def columns(m):
        d = r['policies'][m]
        return [m,d['program'],d['mean'],*d['regret'],d['mean_regret'],d['fast_regret'],d['worst'],
                d.get('mean12','—'),d['fixed_regret'],d.get('tau','—')]
    seq = ['automatic','deploy','manual','exp','field1','old','mean','previous_style',*METHODS,'posthoc']
    table('统一预算下的选择遗憾','策略 程序 均分 A B C D 平均 快速 最差 自动池 均分差 τ',
          [columns(k) for k in seq],
          'A 至 D、平均、快速和最差均为相对逐轨 oracle 的分数差。自动池为相对逐轨 auto_oracle 的均差。均分差相对全组事后最佳固定程序。τ 为四轨 12 项 Kendall 排序相关均值。old 固定历史首选。previous_style 在新开发数据上用旧思路重排。posthoc 事后选一个固定程序。')
    def yn(v):
        return '是' if v else '否'
    table('快速换光预警','程序 预测分 B D 预警 实际超线 最大正向损失项',
          [[n,f['predicted'],*f['observed'],yn(f['alert']),yn(f['failed']),TERMS[pol['scores'][n]['main_loss']]]
           for n,f in r['forecast'].items()],
          '预警线与实测线均为严格大于 1.03。实测取 B、D 较坏者。损失项取三个开发快速组的平均加权贡献中最大者。')
    table('预警计数','范围 命中 误报 排除 漏报',
          [[k,*[r[v][x] for x in ('tp','fp','tn','fn')]]
           for k,v in [('全部12项','all_alerts'),('核心7项','core_alerts')]],
          '核心组排除 alphaFit、half、onlyA、onlyB、swapB 五个对照程序。')
    table('相对人工的分项贡献','程序 轨迹 '+' '.join(TERMS),
          [[n,s.upper(),*t['contributions'][n]] for n in pol['rankings']['none'] for s,t in tracks.items()],
          '逐项为权重乘以相对误差比减一。每行求和等于该程序该轨 E 减一，正值使总分变差。')
    table('主要对照的绝对误差与冻结计时','程序 轨迹 '+' '.join(TERMS),
          [[n,s.upper(),*totals(row).tolist()] for n in dict.fromkeys([pol['automatic'],'p03','field1','rational','exp'])
           for s,row in read(I/('blind_'+n+'.json')).items()],
          '设备列是评分复用的同程序 P03G 单采样 GPU P95 毫秒值。')


def images(report):
    rows = []
    for n,q in report['quality'].items():
        for mode,a in q.items():
            rows.append([n,mode,a['pixels'],a['empty'],a['missing_lip'],a['negative'],a['roi'],a['edge'],
                         ', '.join(a['fail']) or '无'])
    table('画面覆盖与线性合成误差','程序 模式 口周像素 漏绘 其中唇部 负通道 口周MAE 边缘MAE 异常帧',rows,
          '全 96 帧。single 为单采样，centroid 为 4× MSAA 加质心插值。负通道按 RGB 分量计。')
    runs = read(I/'timing.json')
    table('本轮独立计时与显式分配','程序 模式 设备1 设备2 设备3 设备中位 墙钟中位 场景B 颜色B 深度B 合计B',
          [[n,k,*a['p95_ms'],a['gpu'],float(np.median(a['wall_ms'])),*a['allocations'],sum(a['allocations'])]
           for n,t in runs.items() for k in ('single','centroid') for a in [t[k]]],
          '时间为毫秒。每轮预热 74 帧、计时 444 帧，取 P95。颜色含多采样和解析目标。总量仅含运行时记录的三类设备分配，不包括驱动开销。')
    table('独立重载','程序 包大小B 上传B 初始化ms 墙钟P50ms 墙钟P95ms 计时帧 控制B 回读次数 诊断帧',
          [[n,t['asset_bytes'],r['upload'],r['ready_ms'],r['p50'],r['p95'],r['samples'],r['control_B'],
            r['readbacks'],len(r['diagnostic'])] for n,t in runs.items() for r in [read(I/('reload_'+n+'.json'))]],
          '使用独立 4× 质心包。预热 48 帧。计时完成后才回读诊断图，逐张比较哈希。')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    pol = read(I/'lock.json')['policy']
    report = read(p3/'Show03I/scores.json')
    assert report['lock']==digest(I/'lock.json')
    print('# P03I　开发与盲测数值附表\n')
    print('[报告](P03I.md) · [公开组统计](P03I-groups.json) · [复算](../p03i/README.md)\n')
    print('所有差值均保留原始计分单位。乘以 100 后是相对于固定人工基准的百分点。开发锁为 `'+report['lock']+'`。\n')
    dev_tables(pol)
    steps(planned())
    results(report['result'],pol)
    images(report)

"""Build the numerical appendix from frozen artifacts, without touching either manifest."""
from common_g import *
def table(head,rows):
    print('\n| '+' | '.join(head.split())+' |')
    print('|---|'+'---:|'*(len(head.split())-1))
    for row in rows:
        print('| '+' | '.join(map(str,row))+' |')
    print()
def generate():
    lock=read(G/'lock.json')
    result=read(p3/'Show03G/scores.json')
    assert digest(G/'lock.json')==result['lock']
    trials=result['trials']
    ss=result['summary']
    print('# P03G 数值附表\n\n[结论与局限](P03G.md) · [复算脚本](../p03g/tables_g.py)\n\n分数越低越好。每轮使用各自的人工基准归一化，最后等权平均。描述长度按紧凑 JSON 中的运算、权重和调制计算，不含共用代码和表。设备时间为单采样口周绘制的三轮 P95 中位数。')
    rows=[];gloss=[];worst=[]
    for n in sorted(ss['mean_score'],key=ss['mean_score'].get):
        d=read(G/(n+'.json'))
        rows.append([n,*[f"{t['scores'][n]:.6f}" for t in trials.values()],f"{ss['mean_score'][n]:.6f}",d['description'] or '—',d['bytes'],f"{d['gpu']:.6f}"])
        b=read(G/('blind_'+n+'.json'))
        a=np.mean([r['mae']+r['motion'][:4] for r in b.values()],0)
        roi=f"{np.mean([r['pixel']['roi'] for r in b.values()]):.7f}" if 'pixel' in b['g'] else '—'
        gloss.append([n,*[f'{y:.7f}' for y in a],roi])
        groups=[]
        for g in ['mouth','gain','azimuth']:
            v,s,j=max((row['ratio'],s,j) for s,t in trials.items() for j,row in t['strata'][n][g].items())
            if g=='mouth':j='maiouf'[int(j)-12]
            groups.append(f'{s}/{j} ({v:.4f})')
        worst.append([n,*groups])
    table('程序 g h i 均分 描述B SPIR-V字节 GPU毫秒',rows)
    print('## 原始误差均值\n\n各轮 24 帧、23 对相邻帧。位移单位 mm，覆盖变化为亮点比例变化的绝对误差。只对预先指定的画面组计算口周像素误差。')
    table('程序 光泽 峰区 同点帧差 位移 峰变 覆盖变化 口周像素',gloss)
    print('## 最坏组\n\n各轮分别按起始口型、主灯增益和灯组旋转方向分组，按光泽与峰区的 22∶26 权重求相对同组人工的比值，列出三轮所有分组中最大的一组。low < 0.75，high > 1.25，其他为 mid。left 为负角。组内帧数少，比值可能受分母影响。人工每组均为 1。')
    table('程序 口型 倍率 灯向',[r for r in worst if r[0]!='p03'])
    print('## 三轮选择与遗憾\n\n预选风险包含复杂度，盲测沿用七项分数。遗憾为当轮预选分数在盲测上的结果减去同轮盲测最佳候选分。排名相关为预选排序与盲测排序的 Kendall τ。删组一致率只去掉一组重算均分及描述长度惩罚。')
    rows=[]
    for label in ['active','random']:
        for r in ss[label]['rows']:
            rows.append([r['arm'],r['name'],r['rank'],*[f"{r[k]:.6f}" for k in ['score','regret','tau','loo','seconds','proposal']]])
    table('组 程序 名次 盲测 遗憾 排名相关 删组一致率 渲染秒 提案秒',rows)
    print('提案含主动组预测的场景初始化、离线回读和排序，随机组只计抽签。两组共用候选池构建与基准计时。渲染含写 EXR，未计载入场景和输出预览的时间。')
    print('\n## 冻结记录\n\n锁定摘要为 '+result['lock']+'。独立包采用三个主动组平均预选风险最低的 '+lock['top']+'。')
    for a in arms:print('\n- '+a+'　'+' → '.join(n for _,n in lock['rank'][a]['order']))
if __name__=='__main__':generate()

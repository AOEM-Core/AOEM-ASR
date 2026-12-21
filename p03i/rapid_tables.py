"""Print independent repeat tables from the public group losses, without loading the renderer."""
import sys
from pathlib import Path
import json
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from replication import summary, LETTERS, replay


def render(d):
    result = summary(d,d['rapid'])
    p,_ = replay(d)
    r = result['scores']
    print('## 追加四条快速轨迹\n')
    print('首轮快速组有分歧后追加。采样和评价脚本先于复测冻结于 [ed6cc7a](https://github.com/AOEM-Core/AOEM-ASR/commit/ed6cc7a)。四个新随机种子各生成一条 24 帧快速轨迹。程序、开发选择、报警线和 E 全部沿用首轮。仅验证表面评分。四轨全部保留，不与首轮混合重选。\n')
    print('E 至 H 是四条轨迹的原始综合分。后三列单位为基准百分点，前两列遗憾对照逐轨 13 项最佳，末列对照逐轨 12 个自动候选最佳。\n')
    print('|程序|E|F|G|H|均分|平均遗憾|最差遗憾|自动池遗憾|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for n in sorted(r,key=lambda n:r[n]['mean']):
        a=r[n]
        v='|'.join(f'{x:.6f}' for x in a['E'])
        auto='—' if a['avg12'] is None else f"{a['avg12']*100:.4f}"
        print(f"|{n}|{v}|{a['mean']:.6f}|{100*a['avg']:.4f}|{100*a['worst']:.4f}|{auto}|")
    print()
    print('逐轨事后最优依次为 '+'、'.join(result['oracle'])+'。自动和部署分别为 '+p['automatic']+' 和 '+p['deploy']+'。\n')
    print('预警按预先约定的连续两轨分组，每组依然只比较 12 个自动候选。\n')
    print('|组|命中|误报|正确排除|漏报|误报项|漏报项|')
    print('|---|---:|---:|---:|---:|---|---|')
    for key,b in zip(('E/F','G/H'),result['checks']):
        fp,fn=b['false'],b['missed']
        tp=len(b['failed'])-len(fn)
        print(f"|{key}|{tp}|{len(fp)}|{12-tp-len(fn)-len(fp)}|{len(fn)}|{'、'.join(fp) or '无'}|{'、'.join(fn) or '无'}|")
    print()
    a=p['automatic']
    b=p['rankings']['mean'][0]
    diff=100*(np.asarray(r[a]['E'])-r[b]['E'])
    leave=(diff.sum()-diff)/3
    print(f"自动程序减同预算均值首选的平均分差为 {diff.mean():+.4f} 个基准百分点。每次删去一条复测轨迹，三轨均差范围为 {leave.min():+.4f} 至 {leave.max():+.4f} 个百分点。负值有利于自动程序。删轨只作稳定性检查。")


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    render(json.loads((HERE.parent/'reports/P03I-groups.json').read_text('utf8')))

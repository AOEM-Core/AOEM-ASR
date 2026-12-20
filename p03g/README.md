# P03G　假设评价与结构迁移

[主报告](../reports/P03G.md) · [数值附表](../reports/P03G-tables.md) · [数学性质](physics.md) · [鼻尖迁移](transfer.md) · [非光学实验](general.md)

## 复核范围

已完成的私有批次只运行 `python -B audit_g.py` 和 `python -B tables_g.py`。前者检查配对采样、冻结记录、旧版与新程序二进制一致性、六组预选、逐帧误差、遗憾值、独立包与重载记录，后者将汇总表输出到终端。非光学任务只需普通 Python 和 NumPy，详见 [general.md](general.md)。

光学实验沿用 [P03F 环境](../p03f/README.md)及 D01、F01、Release01、Stamp01 和已核验的本地参考。角色资产、运行库、缓存、私有适配器和参考图不在源码目录。未安装这些依赖时不能仅靠公开仓库重建光学结果。

## 从独立空目录运行

以下命令在 p03g 下使用 PowerShell，需设置 ASR_STUDIO_ROOT、AOEM_ROOT、Blender 路径及启用断言的 Python 环境。仅用空的独立试验区，既有批次禁止覆盖。每一步成功后才继续。随机种子和 GPU 计时会影响新批次。沿用同一批帧重新计算只能复核已知结果。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
$u = Join-Path $pool 'G01'
New-Item -ItemType Directory $u -ErrorAction Stop
python -B physics.py $pool
python -B physics_balance.py $pool
python -B transfer.py prepare
python -B design_g.py
python -B programs_g.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./cycles_g.py -- --studio $env:ASR_STUDIO_ROOT --run Design03G --samples 128 --lock "$u/design.json"
python -B select_g.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./arcs_g.py -- $env:ASR_STUDIO_ROOT
python -B transfer_g.py
python -B blind_g.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ../p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03G --bench Show03G
python -B review_g.py
python -B release_g.py
python -I -S -B "$u/Candidate/player.py" --check --frames 1110 | Tee-Object -FilePath "$u/reload.json"
python -B audit_g.py
python -B tables_g.py
```

## 设计与执行

- [design_g.py](design_g.py) 在不读取新参考的情况下产生三轮配对提案。主动组与随机组只在过渡进度上不同。每轮保留全部提案及种子。
- [programs_g.py](programs_g.py) 把加密搜索选出的 α=2.02625 写入候选，另外固定四个干预程序。详细搜索结果见 [physics.py](physics.py)。[common_g.py](common_g.py) 将运行数据指向 G01，保持既有缓存只读。
- [rank_g.py](rank_g.py) 与 [metrics_g.py](metrics_g.py) 分别定义预选和盲测规则。[select_g.py](select_g.py) 冻结程序、参数表、计时、排序及实验源码，[arcs_g.py](arcs_g.py) 在冻结后分别生成 g、h、i 三条新轨迹。口周按编号配对并做三轨交叉评价，迁移只用事先指定的 g 轨迹。
- [blind_g.py](blind_g.py) 统计各轨迹，固定展示人工、exp、field1、alphaFit、各组选项和锁定的独立包。评测使用离线回读，独立包的常驻计时另行记录。角度和高光响应均用角色局部坐标。
- [general.py](general.py) 暂为 NumPy 研究接口，输入 JSON 可独立重载。没有将本轮代码写入 Student、AOEM 公共 ABI 或正式产品。

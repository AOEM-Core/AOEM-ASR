# P03H　变化速度与程序选型

[主报告](../reports/P03H.md) · [数值附表](../reports/P03H-tables.md) · [方向迁移](transfer.md) · [程序兼容性](order.md) · [通用搜索](csd.md)

## 公开复测

需要 Python 和 NumPy。以下命令在 p03h 目录下执行，覆盖变量重排、旧 JSON、速度干预、随机种子、回退和遗憾定义。通用搜索的独立多种子命令见 [csd.md](csd.md)。

```powershell
python -I -B test_order.py -v
python -I -B test_policy.py -v
```

完整的历史重载比较另需 G01 原始运行目录，详见 [order.md](order.md)。按历史源码重放 P03G 时使用 `b8557f8`。新版本修复了乘积键，旧批次的源码摘要和冻结文件均保留。P03H 对 G01 程序、校准表与既有计时做只读校验，另存本轮评价代码摘要。

## 光学实验

需要 [P03G](../p03g/README.md) 的私有依赖、原始光学资产、已完成的 G01、F01、Release01、Stamp01、Centroid01、历史试验记录和对应 GPU 环境。公开仓库只提供研究代码和汇总数据。复核已完成的 H01 时，仅运行 `python -B transfer_h.py audit`、`python -B audit_h.py`、`python -B centroid_h.py audit` 和 `python -B tables_h.py`。最后一条把数值附表写到标准输出。

新批次需使用独立工作区，保留旧候选。配置 ASR_STUDIO_ROOT、AOEM_ROOT、Blender、可读取 EXR 的 Python 和单机 Vulkan 环境，保持断言开启。每步成功后再继续。新轨迹和 GPU 计时会变化。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
$u = Join-Path $pool 'H01'
New-Item -ItemType Directory $u -ErrorAction Stop
python -B design_h.py "$u"
python -B transfer_h.py prepare
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./cycles_h.py -- $env:ASR_STUDIO_ROOT
python -B select_h.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./arcs_h.py -- $env:ASR_STUDIO_ROOT
python -B transfer_h.py test
python -B bench_h.py
python -B release_h.py
python -I -S -B "$u/Candidate/player.py" --check --frames 1110 | Tee-Object -FilePath "$u/reload.json" -Encoding utf8
python -B blind_h.py
python -B audit_h.py
python -B tables_h.py
```

## 本轮失败记录与补测

本次冻结的 `blind_h.py` 在人工 P03 的 b19 帧检查中止。上面的正常流程在此处停止。已完成批次保留首次输出，切勿重复执行。以下为首个程序在该处中止时使用的诊断分支，保留原 `Show03H` 目录。它将原有的选择、抽样、评分与失败判据完整保留，另记未覆盖像素及负通道。对于实际通过的批次，不应运行该分支。

```powershell
python -B inspect_h.py
python -B edge_h.py
python -I -S -B "$pool/Release01/player.py" --aa --check --frames 1110 | Tee-Object -FilePath "$u/msaa.json" -Encoding utf8
python -B centroid_h.py
python -I -S -B "$u/Centroid/player.py" --aa --check --frames 1110 | Tee-Object -FilePath "$u/centroid_reload.json" -Encoding utf8
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ../p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03H --bench Show03HInspect
python -B review_h.py
python -B centroid_h.py audit
python -B transfer_h.py audit
python -B audit_h.py
python -B tables_h.py
```

[单采样诊断](inspect_h.py) 的结果始终标为未通过。质心插值只用于独立的工程回放，使用原 P03C 片元程序、MSAA 运行库与原 P03 数据。它不进入原排名和部署决策。

## 实验顺序

1. [开发设计](design_h.py) 生成六组共 96 个任务。[方向迁移](transfer_h.py) 仅从前期开发数据拟合，在新参考产生前锁定。开发图只读加载已确认的模型，渲染前后校验源文件。
2. [预选](select_h.py) 对每个程序记录 90 对观测，分组按同一起始帧整理。比较时同一程序使用同一份已测 GPU 成本。[规则](rank_h.py) 输出候选首选和可回退的部署首选。程序、开发结果、规则、迁移记录及采样代码的摘要一并冻结。
3. [独立采样](arcs_h.py) 核对锁后产生三个随机种子。[盲测](blind_h.py) 重放任务表，排除已知采样点，沿用 [P03E](../p03e/score_e.py) 和 [P03G](../p03g/rank_g.py) 的度量。独立计时复查不回填评分。
4. [导出](release_h.py) 使用冻结的部署项。仅离线观测与七张校验画面需要读回渲染结果。[复核](audit_h.py) 根据逐帧记录重算均值、分组排序与全部选择遗憾，并核对候选包和独立重载结果。它不重新渲染参考图。

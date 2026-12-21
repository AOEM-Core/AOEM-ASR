# P03I　快速换光下的程序选择

[实验报告](../reports/P03I.md) · [完整附表](../reports/P03I-tables.md) · [P03H 长度项复算](graph.md) · [异区迁移](region.md) · [APFL-CSD 接口](csd.md)

## 公开复测

从 p03i 目录运行。需要 Python 和 NumPy。公开包不包含角色资产、实验图像、私有训练数据或设备二进制。测试覆盖 4 种复杂度排序、留组隔离、尾部质量、回退、两种遗憾定义和跨进程请求。历史资料重载命令见各专题链接。

```powershell
python -I -B replay_i.py
python -I -B replay_i_test.py
python -B replication.py
python -X utf8 -I -B rapid_tables.py
python -I -B graph_i_test.py -v
python -I -B risk_i_test.py -v
python -I -B csd_api_test.py -v
```

`replay_i.py` 直接读取[公开组统计](../reports/P03I-groups.json)。每行依次为光泽、峰区、同点帧差、亮区重心位移、亮度 P95 变化、亮区覆盖变化的绝对误差和冻结 GPU P95 毫秒值。每个环境先聚合再归一化。仅凭这份数据即可复算 18 组开发验证、选型以及附加盲测统计后的遗憾。无法从组均值复原画面和逐帧观测。

## 复核已有实验

需 [P03H](../p03h/README.md) 的本地依赖、完整开发和盲测记录、以往程序及配置。保持 Python 断言开启。以下步骤只读复核，最后一条向标准输出写出公开附表。汇总脚本需要本地实验数据。

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
python -B region_i_check.py
python -B region_i.py audit
python -B audit_i.py
python -B tables_i.py
```

## 新实验顺序

使用独立的研究工作区并保留历史目录。设置 ASR_STUDIO_ROOT、AOEM_ROOT、Blender 路径和支持 EXR 的 Python。除 H01、G01 等只读历史数据外，需要相同设备与驱动、Release01、Centroid01 和 Stamp01。预先验证历史库和运行环境。仅在每一步成功后继续，勿对已有运行目录重放创建命令。新相位由系统随机生成，计时、数值和摘要会变化。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
$u = Join-Path $pool 'I01'
New-Item -ItemType Directory $u -ErrorAction Stop
python -B design_i.py "$u"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
python -B region_i.py prepare
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./cycles_i.py -- $env:ASR_STUDIO_ROOT
python -B collect_i.py
python -B select_i.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python-expr "import sys,os;sys.path.insert(0,os.getcwd())" -P ./arcs_i.py -- $env:ASR_STUDIO_ROOT
python -B capture_i.py
python -B region_i.py test
python -B package_i.py
$measured = Get-Content "$u/timing.json" -Raw | ConvertFrom-Json
foreach ($name in $measured.PSObject.Properties.Name) {
    python -B -I -S "$u/Player_$name/player.py" --aa --check --frames 1110 |
        Set-Content "$u/reload_$name.json" -Encoding utf8NoBOM
    if ($LASTEXITCODE) { throw 'reload failed' }
}
python -B blind_i.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ../p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03I --bench Show03I
python -B review_i.py
```

选型只读取开发记录。两次缓存步骤也可以在对应的 Blender 写出计划后并行等待各自的 EXR。渲染、设备评价与计时依次进行。独立重载的计时段在诊断之前结束。质心插值的图像与页面均只保存在本机。完成后再执行上面的复核步骤。

## 独立快速复测

首轮 B、D 的指数与 field1 结果有分歧。复测沿用原开发锁、12 个自动候选、人工基准、风险阈值和主实验相同的七项指标。在看到主实验结果后预先规定四个全新独立种子，不新增选择轮次。E、F、G、H 各为一条 24 帧快速轨迹，保留全部结果。主指标为相对逐轨 13 项最佳的四轨平均遗憾，同时报告最差值、12 项遗憾和超线预警。预警按 E/F 和 G/H 两对分别比较，沿用两条轨迹的较坏值。此处只检验表面排名与预警，不增加计时或画面覆盖测试。

完整首轮完成后，已有公开主实验统计的工作区可执行以下步骤。缓存也可在计划写出后与渲染并行启动。已有复测记录时只执行最后一步。`groups_i.py --rapid` 可在本机重新生成首轮及复测的公开统计，默认输出到标准输出。`replication.py` 和 `rapid_tables.py` 只需公开组统计。

```powershell
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./repeat_i.py -- $env:ASR_STUDIO_ROOT
python -B score_repeat.py collect
python -B score_repeat.py score
python -B score_repeat.py audit
```

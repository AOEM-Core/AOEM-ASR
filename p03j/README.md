# P03J　分段选型与区域迁移复测

[报告](../reports/P03J.md) · [事前规则](protocol.md) · [历史权重](weights.md) · [选型附表](../reports/P03J-tables.md) · [面颊试验](transfer.md)

## 公开复算

从仓库根目录运行。使用 Python 3.11 或更高版本和 NumPy，保留断言。无需原始角色和渲染设备。

```powershell
python -I -B p03j/weights_j_test.py
python -I -B p03j/selector_j_test.py
python -I -B p03j/replay_j_test.py
python -I -B p03j/transfer_j_tables.py check
python -I -B p03j/transfer_public_j.py
python -I -B p03i/csd_api_test.py
python -I -B -X utf8 p03j/replay_j.py --tables
```

[选型数据](../reports/P03J-groups.json) 的 training 为开发统计，features 为六段可观测特征。每个程序的七列依次是光泽、峰区、同点帧差、亮区重心位移、亮度 P95 变化、亮区覆盖变化对应的误差和冻结 GPU 毫秒值。先聚合每段 16 帧和 15 个相邻帧对，再对人工归一化。只用前两组资料即可重算选择。删除 held 和 regret 仍得到相同的规则、程序、报警与删轨结果。最后两项仅用于事后计分。[迁移数据](../reports/P03J-transfer.json) 提供策略级平均误差、成本及配对归因统计。公开数据无法复原原始帧、独立核实采集设备或重新拟合私有程序。

## 与现有 CSD 接口的边界

沿用 [P03I 的进程接口](../p03i/csd.md)。继续接受 `csd.request/1`，已有 `csd.program/1` 与 `csd.fragment/1` 的定义、操作和错误码保持原样。P03J 的两份统计文件仅供实验复算。另一台机器上的 Student 原生 CSD 独立开发。本机验证限于 ASR 侧，尚未做跨机调用或 Rust 一致性验证。

|复用对象|P03J 的具体例子|核对方法|
|---|---|---|
|完整程序|nose、lip 的两项响应与固定权重|按原输入预测，核对端点|
|数学子式|方向 D 和响应函数族 F|分别限制方向或函数候选，记录各自收益|
|变量绑定|源方向所需的法线、视线和光向与目标表面观测对应|检查输入含义、坐标系、单位与合法域。已有 bind 枚举名称映射，物理含义由调用方校验|
|连续参数|响应尺度 P 和三个 RGB 系数向量|保留尺度与单独重拟合 RGB 作为不同对照|
|适用条件|目标面颊区域、起始方向、相位组、可见性代理和预算|从独立开发组选择，在新轨迹验证，保留误选记录|

这些类别用于对齐实验语义。P03J 的光学程序仍由 ASR 执行，未把着色器或区域规则写入通用 CSD 协议。

## 本机已有实验的只读核查

需要与 [P03I](../p03i/README.md) 相同的只读历史批次、Blender Python、EXR 支持、环境变量及本次私有 J01 文件。核查包含全部 160 张新增 EXR、缓存和选型，独立重载包校验及区域盲测重算。以下命令从仓库根目录运行。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -B p03j/audit_j.py
python -B p03j/package_j.py audit
python -B p03j/transfer_j.py verify
python -B p03j/transfer_j.py audit
python -B p03j/transfer_j_tables.py
```

## 从头生成新批次

另用空的实验输出目录，保留原始资产、历史批次和已有候选。设置 ASR_STUDIO_ROOT、AOEM_ROOT 和 Blender 可执行路径，线程设置同上。每一步成功后继续。相位由系统随机生成，新批次的结果和摘要会变。保存两个阶段的标准输出到不同文件，先公开预选摘要再生成盲测参考。独立复验时使用与新批次相符的汇总数据副本。只读核查默认针对仓库所记录的批次。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
New-Item -ItemType Directory (Join-Path $pool 'J01') -ErrorAction Stop
python -B p03j/transfer_j.py prepare
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03j/arcs_j.py -- $env:ASR_STUDIO_ROOT dev
python -B p03j/observe_j.py dev collect
python -B p03j/observe_j.py dev score
python -B p03j/freeze_j.py freeze
python -B p03j/freeze_j.py choose
python -B p03j/export_j.py
```

```powershell
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03j/arcs_j.py -- $env:ASR_STUDIO_ROOT blind
python -B p03j/observe_j.py blind collect
python -B p03j/observe_j.py blind score
python -B p03j/transfer_j.py test
python -B p03j/export_j.py --final
python -B p03j/transfer_public_j.py --export
python -B p03j/package_j.py reload
python -B p03j/package_j.py paint
python -B p03j/package_j.py audit
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03J --bench Show03J
python -B p03j/review_j.py
```

离线验证会显式导出参考、图像和诊断。只有独立的常驻测量循环用于零图像回读统计。口周对照页保存在本机 Review 下，公开仓库仅含页面模板和生成脚本。

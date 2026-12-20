# P03 复测

这是本机口周研究。需要已经配置好的 [P02](../p02/README.md) 资产工作区、AOEM 公共 FFI 诊断构建、Blender 5.3、MSVC x64 和 Vulkan SDK。角色、逐帧图像、材质因子、驱动缓存和二进制均保存在私有工作区。结果见[实验报告](../reports/P03.md)。

## 已有私有缓存时

在配置好 ASR_STUDIO_ROOT 和 AOEM_ROOT 的开发者 PowerShell 中，从仓库根目录运行。每次给出新名字，保留老候选。

```powershell
./p03/replay.ps1 -Name LocalP03 -Quality
```

默认重编译绘制层并校验 SPIR-V，随后执行无回读计时、双向检查和连续性扫描。加 `-Quality` 复算 86 帧开发组、36 帧冻结组并输出带 AgX 的本机对照。打开 `Review/YA-001/Private/v009/ASR/LocalP03/index.html`。本次已生成的入口为同一目录下的 `P03Review/index.html`。页面引用相邻文件夹，不可只搬动 HTML。

以工作区内的 `Scratch/YA-001/v009/ASR/P03` 为根。本次保留以下记录。

| 位置 | 内容 |
|---|---|
| Light03、Coat03、Unseen03 | 114 帧初始渲染、26 帧补充标定、36 帧冻结后渲染的计划、EXR、灯光与源模型校验 |
| Oral06、Fit02、FitVerify | 25 个原始口内物体和动态三角索引，标定资产，两次标定清单哈希一致 |
| VK02、Bench02、Sweep02 | 已验证的绘制程序、原始耗时与启动传输、连续检查 |
| ReplayP03A、ReplayP03B 开头的目录 | 两次独立重编译与计时、连续检查 |
| Trial02、Test02 | 分别对应开发组和冻结组的 scores.json 及线性输出 |
| Audit02 | 唇缘、口角、闭环帧差误差 |
| Trial01、Teeth03 | 保留的首轮诊断，缺少内唇回转，未作为最终候选 |

追加计算新运行的唇缘、口角和运动误差时，可执行以下命令。

```powershell
$base="$env:LOCALAPPDATA/Programs/Blender Foundation/Blender 5.3"
$py="$base/5.3/python/bin/python.exe"
$root="$env:ASR_STUDIO_ROOT/Scratch/YA-001/v009/ASR/P03"
& $py -B ./p03/audit.py $root LocalP03Trial LocalP03Test "$root/LocalP03Audit"
& $py -B ./p03/summary.py "$root/LocalP03Trial" "$root/LocalP03Test"
```

## 从私有模型重建

用于空的 P03 实验目录。所需的 P02 目录为 Run02、Surface01、Rig02、Anchor01。复测已有数据时使用上面的 replay.ps1。各个脚本拒绝覆盖结果。Blender 在后台读取模型，只写单独的渲染结果或数组。三次 Cycles 作业顺序运行。首次表面标定使用 Light03 对应的 28 帧标定子集及 Run02 的 16 张方向基，另补充 Coat03 全部 26 张。后续 36 帧留到冻结后再生成。

```powershell
$studio=$env:ASR_STUDIO_ROOT
$base="$env:LOCALAPPDATA/Programs/Blender Foundation/Blender 5.3"
$py="$base/5.3/python/bin/python.exe"
$root="$studio/Scratch/YA-001/v009/ASR/P03"
$prev="$studio/Scratch/YA-001/v009/ASR/P02"
$src=(Resolve-Path -LiteralPath ./p03).Path
$flags=@('-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
& "$base/blender.exe" @flags "$src/reference.py" -- --studio $studio --run Light03 --samples 128 --mode reference
& "$base/blender.exe" @flags "$src/coating.py" -- --studio $studio --run Coat03 --samples 128
& "$base/blender.exe" @flags "$src/export.py" -- $studio "$root/Oral06"
$env:OPENBLAS_NUM_THREADS='4'
& $py -B "$src/calibrate.py" $prev "$root/Light03" "$root/Oral06" "$root/Fit02" "$root/Coat03"
& "$base/blender.exe" @flags "$src/holdout.py" -- --studio $studio --run Unseen03 --samples 128
./p03/replay.ps1 -Name NewP03 -Quality
```

## 数据和执行边界

- 复用 P02 图形桥和统一 AOEM 投影入口。顶点着色器读取两个预计算角度表。只在启动时进行主机中转，同设备 UUID 不代表已经实现 CUDA 与 Vulkan 的直接显存互操作。
- 标定阶段仅允许 anchor、basis、isolate、side 和 gap。首次 Light03 的内唇回转曾归入其他物体编号 6。旧文件按口周空间范围识别，后来生成的参考使用独立编号 7。物体编号只在标定和诊断时读取。
- 误差计算在提交各个绘制变体后才打开对应的参考 EXR。口周面部范围采用世界坐标毫米，横向离中心小于 26、垂直离中心小于 19、深度 Y 小于 −65，另计口腔和内唇回转。唇缘为漫反射色估计的唇区边界两边各 3 像素。口角跟随当前唇宽的 98 分位，向左右各延展 3.5 毫米，垂直离中心小于 6.5 毫米。
- 光泽诊断图在线性空间乘 18 后按原场景变换显示。诊断掩膜独立，指标由未放大的光泽值计算。播放器速度只用于审图。

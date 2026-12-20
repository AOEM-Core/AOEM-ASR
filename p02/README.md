# P02 本地复测

**完整角色复测依赖外部资源。** 先将 `ASR_STUDIO_ROOT` 设为匹配的资产工作区目录，`AOEM_ROOT` 设为 AOEM 源码目录。公开仓库不提供角色数据、原始帧或诊断库。下列命令从仓库根目录运行。无资产时可执行[快速检查](../README.md)。

在配置了 MSVC 2022 x64、Vulkan SDK 1.4.341.1 的 PowerShell 中运行。脚本使用 Blender 5.3 自带的 Python、NumPy、OpenEXR 和已校验的 D103 诊断库。保留本机私有材料，停下其他占用显卡的渲染任务再计时。

```powershell
./p02/replay.ps1 -Name Replay01 -Quality
```

每次使用新名字。默认编译 Vulkan 绘制层，验证 SPIR-V，测量三条路径并核查双向切换。加 `-Quality` 复算全部 159 张对照。输出落在 Studio-3D 下 `Scratch/YA-001/v009/ASR/P02/<Name>/`。检查 `bench/bench.json`、`reverse/reverse.json` 和 `evaluate/scores.json`。诊断程序要求 Python 断言开启。计时范围内不调用生成帧、超分、写图、屏幕显示或磁盘记录。每次绘制等待队列完成。计时含宿主控制与提交开销。

## 数据与重建

在本机，以下相对路径以 `Scratch/YA-001/v009/ASR/P02` 为根。参考驱动从原始 D87 只读取得。额外补色来自相邻 `../P01/Ref01` 的六张正面基础照明 EXR。新机器先按 P01 报告准备受控资产、AOEM 和驱动环境。脚本不会从外网拉取私人数据。

| 入口 | 用途与原始运行名 |
|---|---|
| cycles.py、subframes.py、locked.py | Blender 后台读取 D87。三个独立运行名 Run02、Sub02、Hold02。先建立 16 张光照基与 123 张对照，再增加 24 张插值与 12 张新条件 |
| factor.py | Run02 的 m、a 共 16 张颜色参考与原始顶点，构建 Surface01。输出在物体表面，共享光照响应 |
| rig.py | 以 D56、D58 原控制点和分段中点生成 Rig02。按 15 对口型另验各 11 个进度。无渲染或保存模型操作 |
| anchors.py | 读取 P01 六张原光参考，生成 Anchor01。只给正面基础辐亮度补色 |
| runtime.py、draw.cpp、surface.vert、surface.frag | AOEM 公共 FFI 自动执行投影。Vulkan 根据同一设备 UUID 光栅化。按需显式读回用于核查 |
| bench.py、evaluate.py、reverse.py | 无图像回读计时，单独图像回读对照，往返一致性 |
| display.py、review.py、audit.py | 读取线性 EXR 并通过 Blender 原 AgX 配置输出。生成本轮专用本地对照页及无私人图像的汇总 |

重建私有资产时使用干净的实验输出目录。已有运行名会被拒绝，以下展示本次顺序，非日常复测所需。

```powershell
$studio=$env:ASR_STUDIO_ROOT
$work="$studio/Scratch/YA-001/v009/ASR/P02"
$base="$env:LOCALAPPDATA/Programs/Blender Foundation/Blender 5.3"
$py="$base/5.3/python/bin/python.exe"
$src=(Resolve-Path -LiteralPath ./p02).Path
$exe="$base/blender.exe"
$bg=@('-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
foreach($item in @('cycles,Run02','subframes,Sub02','locked,Hold02')){
    $script,$name=$item.Split(',')
    & $exe @bg "$src/$script.py" -- --studio $studio --run $name --mode reference --samples 128
    if($LASTEXITCODE){throw $script}
}
& $py -B "$src/factor.py" "$work/Run02" "$work/Surface01"
& $exe @bg "$src/rig.py" -- $studio "$work/Surface01" "$work/Rig02"
& $py -B "$src/anchors.py" "$work/../P01/Ref01" "$work/Surface01" "$work/Rig02" "$work/Anchor01"
```

`--rig` 和 `--anchors` 均不传时复测最初只在口型环上采样、其他组合线性插值的版本。只传 `--rig` 可复测双口型光照版。传入两者为六口型补色版。原始核查的 Score01、Score02、Score04 和 Final01 至 Final03 分别对应初版、保留原驱动的双口型版、六口型版与最后三轮测时。Score03 在额外端点查找时中止，未计入统计。评估器已改为从 Run02 查找固定端点并校验逐帧顶点摘要。

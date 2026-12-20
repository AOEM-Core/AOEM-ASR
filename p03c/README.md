# P03C　对象专属程序编译与复测

[报告与公式](../reports/P03C.md)　·　[原 P03 实验环境](../p03/README.md)

本目录是局部渲染实验。几何、角色光学参数、样本、库文件、搜索适配器与预览在私有工作区。公开部分不包含角色或 Student 实现。只对本机可信的包执行 Python 和 DLL。包内 SHA-256 用于一致性检查，不能替代可信分发与签名。

## 独立重载

把任一完整 Release 目录作为工作目录，在与构建时相同的 Windows GPU 设备上运行。需要兼容的 Vulkan 驱动、MSVC 运行库和 64 位 Python 3。首次命令默认单采样，第二条只建议在 Release03 验证覆盖区采样。两条命令均在结束计时之后读回七帧做指纹对照。

```powershell
python -I -S -B ./player.py --check --frames 1110
python -I -S -B ./player.py --aa --check --frames 1110
```

从代码调用时，传入起止口型编号 12…17、进度、视角角度、灯组角度和主灯强度 [0,2]。编号顺序为 m、a、i、o、u、f。每个进程同一时间一个图形上下文。省略 dst 时结果留在设备，当前没有窗口呈现或显存导出接口。

```python
from pathlib import Path
from player import load
with load(Path.cwd()) as renderer:
    for k in range(65):
        renderer.render((13, 12, k/64, -15, 47, 1.2))
```

## 核对已完成的本机实验

使用有 NumPy 和 OpenEXR 的 Python、原 P03 缓存和配置好的 ASR_STUDIO_ROOT、AOEM_ROOT。从 ASR 根目录运行，不启用 Python -O。核对脚本只读，不重跑拟合或覆盖旧记录。

```powershell
$exp = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
python -B ./p03c/verify_runs.py
```

| 证据相对 Compiler 的位置 | 作用 |
|---|---|
| factorial.json | 原版逐帧 8 种开关和平均贡献 |
| Base01/dispatch.json、controls.json | 两组 AOEM 投影回执、尺寸与重复量 |
| graph.json、replay_graph.json | 分箱、容差、尝试与成功调用链 |
| Pool01/population.json、shortlist.json、programs.json | 每项变更来源、候选结构、精确系数和 SPIR-V 摘要 |
| Select01/rule.json、lock.json、Blind03C_bind.json | 选择规则、设备筛选、冻结值和生成种子 |
| BlindScores01/scores.json、Centroid01/scores.json、Cross01/summary.json | 独立验证、追加抗锯齿和原 36 帧交叉检查 |
| Device01、Isolate01、Isolate02 | 主机和设备计时、独立重载指纹 |
| Release01、Release02、Release03 | 原版、搜索首选、覆盖区采样候选 |

## 重复实验

已有样本和子图时，可以直接用下面两条命令在新目录中重新搜索、编译及打分。名字需要未占用。需要 Vulkan SDK 的 glslc、spirv-val 及 nvidia-smi。设备时延影响名次，重新打分不会改写现有选择。

```powershell
python -B ./p03c/search.py RepeatPool
python -B ./p03c/tournament.py RepeatPool RepeatSelection
```

下列为完整实验的实际顺序。脚本间目录名固定为本次试验编号，仅用于全新的私有实验工作区，已有目录的写入会失败。复用 P02、P03 的已核准缓存，先设置 Blender 5.3 可执行程序变量 $blender。适配器位于工作区的 target/debug，其中 asr_component_adapter 接收程序及观察值 JSON，调用 Student 的组件搜索和物化编译。asr_matrix_adapter 的 encode 子命令采用三线程，并在写文件前核对解码。它们属于本机只读依赖的私有适配层，不随本目录分发。

```powershell
python -B ./p03c/common.py Base01
python -B ./p03c/attribute.py
python -B ./p03c/measure.py Samples
python -B ./p03c/probe.py graph.json
python -B ./p03c/search.py Pool01
python -B ./p03c/tournament.py Pool01 Select01
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03c/fresh.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03C --samples 128 --lock "$exp/Select01/lock.json"
python -B ./p03c/msaa.py "$exp/AA01"
python -B ./p03c/package.py Release01 Release02
python -B ./p03c/isolated.py "$exp" Isolate01 Release01 Release02
python -B ./p03c/blind.py Blind03C BlindScores01 Show03C
python -B ./p03c/centroid.py Centroid01 Edge03C BlindScores01
python -B ./p03c/crosscheck.py Cross01 Centroid01 Release03
python -B ./p03c/isolated.py "$exp" Isolate02 Release03
python -B ./p03c/stamp.py Stamp01
python -B ./p03c/device_trial.py Device01
python -B ./p03c/matrix_trial.py Matrix02
python -B ./p03c/probe.py replay_graph.json
python -B ./p03c/search.py Replay01
foreach ($name in 'Show03C','Edge03C') {
    & $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03C --bench $name
}
python -B ./p03c/present.py
python -B ./p03c/verify_runs.py
```

本轮交叉检查、展示和打包针对原 P03 与 s1_soft 两个不同首选。若新设备改变名次，须按新的锁定记录配置这些对照。新样本默认在锁定后生成新的随机种子。复核本批相同条件时，给 fresh.py 传入保存的 --seed。重复条件不能再次算作未见验证。

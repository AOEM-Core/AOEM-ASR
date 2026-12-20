# P03D　连续光学搜索实验

[结果与公式](../reports/P03D.md) · [P03C 环境](../p03c/README.md)

使用已有私有 AOEM 投影、P03C 组件适配器、Vulkan 时间戳桥和 D87 校准缓存。依赖路径沿用 P03C。角色资产、编译包和依赖适配器不随源码分发。只在新的实验目录执行完整构建，脚本使用 D01 固定批次名。既有结果在本机可以直接只读核验。

```powershell
python -B ./p03d/audit_d.py
```

使用支持 NumPy、OpenEXR 的 Python，关闭 -O，设置 ASR_STUDIO_ROOT、AOEM_ROOT 与 $blender。在 ASR 仓库根目录按顺序执行。已有批次不要重新创建。

```powershell
$d = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler/D01'
New-Item -ItemType Directory -Path $d -ErrorAction Stop
python -B ./p03d/data_d.py
python -B ./p03c/probe.py D01/apfl.json
python -B ./p03d/fit_d.py
python -B ./p03d/match_d.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03d/fresh_d.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03D --samples 128 --lock "$d/lock.json"
python -I -S -B "$d/Candidate/player.py" --check --frames 1110
python -B ./p03d/validate_d.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03D --bench Show03D
python -B ./p03d/review_d.py
python -B ./p03d/audit_d.py
```

本次仅验证单采样，独立重载使用默认模式。不要给播放器加 --aa。重载只需 Candidate 内的程序、场景、标准 Python 库、相同 UUID 的 GPU 与兼容驱动。每轮留存开发集逐帧误差、相邻帧差分、三轮 GPU 和主机 P95。独立验证另存 newP03、newP03C、newP03D 的逐帧结果。旧候选和原 Blender 文件不由本目录写入。

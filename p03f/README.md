# P03F 复测

[公式和试验结果](../reports/P03F.md) · [依赖环境](../p03e/README.md)

沿用 P03E 的私有本机目录和环境。只读核对已完成批次用 python -B audit_f.py。复现实验须在独立空环境保留 E01 输入并新建同级空 F01。禁止覆盖已锁定批次。下面每步均需成功，使用启用断言的 Python、Blender 5.3 和 Vulkan SDK。运行目录为本文件所在目录。

```powershell
$u = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler/F01'
python -B plan_f.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./cycles_f.py -- --studio $env:ASR_STUDIO_ROOT --run Design03F --samples 128 --lock "$u/design.json"
python -B learn_f.py
python -B select_f.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./cycles_f.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03F --samples 128 --lock "$u/lock.json"
python -B blind_f.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ../p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03F --bench Show03F
python -B review_f.py
python -B release_f.py
python -I -S -B "$u/Candidate/player.py" --check --frames 1110 | Tee-Object -FilePath "$u/reload.json"
python -B compact_f.py
python -B audit_f.py
```

## APFL-CSD 的独立接口

[structure.py](structure.py) 只依赖 NumPy，未连接 Student。basis 将等长命名数组映射到由变量名元组标识的项。path 输入观测矩阵、标量目标、非负权重和最大项数，逐步输出稀疏列索引到系数的映射。risk 输入组 × 非负损失矩阵、对应基准及权重，输出风险分、均值分和各组删除后的分数。要求至少两组且基准均值非零。变量定义、数据分组、算子到 GLSL 的翻译、参考与设备成本都留给领域适配器。后续接入时交换列标识、参数、分组和损失，禁止传输私有数据或将验证目标加入候选输入。

design.json 存主动和随机索引。lock.json 固定程序摘要、选型、计时和相关源码。两个 bind 文件记录实际参考批次的随机种子与输入摘要。已知种子回放不能作为新盲测。离线设计和评分使用回读，运行时独立包不含 EXR 或参考图。

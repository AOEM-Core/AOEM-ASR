# P03E　方向、空间响应与主动试验

[研究报告](../reports/P03E.md) · [P03D 校准环境](../p03d/README.md)

这是口周局部的私有实验流程。使用 P03D 已核对的 Cycles 观测，以及 P03C 同设备 AOEM 表、场景和单采样诊断桥。外部适配器、角色、参考、场景和编译结果留在私有区。只读核对现有批次使用 python -B ./p03e/audit_e.py。仅在空实验目录重新运行下面的步骤。所有命令均需成功后才进入下一步。使用开发者 PowerShell 和已配置 OpenEXR、NumPy 的 Python，设置 ASR_STUDIO_ROOT、AOEM_ROOT 与 Blender 5.3 的 $blender，保留 Python 断言。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
New-Item -ItemType Directory "$pool/E01" -ErrorAction Stop
python -B ./p03e/discover.py "$pool"
python -B ./p03e/variants.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03e/cycles_e.py -- --studio $env:ASR_STUDIO_ROOT --run Design03E --samples 128 --lock "$pool/E01/design.json"
python -B ./p03e/control_e.py
python -B ./p03e/score_e.py
python -B ./p03e/provenance.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03e/cycles_e.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03E --samples 128 --lock "$pool/E01/lock.json"
python -B ./p03e/release_e.py
python -I -S -B "$pool/E01/Candidate/player.py" --check --frames 1110 | Tee-Object -FilePath "$pool/E01/reload.json"
python -B ./p03e/blind_e.py
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03E --bench Show03E
python -B ./p03e/review_e.py
python -B ./p03e/audit_e.py
```

独立盲测在锁定后生成随机条件。相同 seed 可重放已知条件，不再算作新盲测。主动组按预测差异选取，随机组按同样的过渡分层抽取。系统只通过新增观测改变排名，未用其重新拟合参数。E01 下的 recipes、design、rule、lock、blind_* 分别保存候选、提案、规则、冻结清单与逐帧结果。History 记录旧版发现路径与来源。打包只提供单采样。

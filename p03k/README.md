# P03K　成对排序复测

[主报告](../reports/P03K.md) · [逐段结果](../reports/P03K-tables.md) · [盲测前的规则](protocol.md) · [开发统计与八段预选](../reports/P03K-groups.json) · [纯数据跨机样例](csd/README.md)

## 仅使用公开数据

从仓库根目录执行，使用安装了 NumPy 的 Python 3.11 或以上版本。保留断言。开发复算只需要 P03J 与 P03K 的公开组统计。下列命令均不需要角色资产、GPU、远端服务或本轮参考答案。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -I -B p03k/audit_dev_k.py
python -I -B p03k/replay_k.py --before
python -I -B p03k/test_k.py
python -I -B p03k/csd/check.py
python -I -B p03k/csd/test.py
```

可选的提前求解复核命令为 `python -I -B p03k/prepared_k.py <新建的本地文件.npz>`。它只用公开数据生成离线系数、重载、比对八段预测。输出文件应位于仓库外，脚本拒绝覆盖。只计主配对模型和不确定性评估，不含候选特征计算、环境消融或历史基线。当前实现针对固定 16 帧片段。

## 公开字段

- training 中的 tracks 为 20 条历史轨迹。steps 按帧、程序、指标排列。每行前两项为光泽与峰区误差，其余四项为该帧到下一帧的同点帧差、重心、亮度 P95 与覆盖变化误差。尾帧后四个零只占位。signal 按相邻状态记录带符号的参考亮度变化。cost 为冻结的单采样 GPU P95。
- probe 每帧 24 项。前十一项为灯角正余弦、倍率、视角正弦、视线与主灯点积、口型相位正余弦、可见比例及平均法线三分量。其后两组各五项为 exp、field1 的平均亮度、P95、P99、覆盖比例和 P95 对灯角的中心差分。最后三项为乘数偏移、两响应的平均有符号差与平均绝对差。变化特征由相邻两行与两行之差组成。
- probes 为八个已排定片段。每段的 x 只送入冻结的 P03J 对照。配对模型只接收 probe。pred 保存校准前后报警、六项相对贡献与设备项、投票、原始及拒绝后选择、预测涨跌幅度。refs 为原策略和同权差值。预选记录不含新参考答案。
- 公开统计能核对开发决策和误差汇总。图像、设备二进制、模型及原始系数均留在本机。公开复算不能独立重建私有光学观测或证实其采集时间。

## 配对关系

每个表面探针从冻结的表情形变和法线出发。投影到 0.5 mm 网格，选取与前表面相距不超过 0.55 mm、法线朝向视线点积大于 0.15、混合湿润权重大于 0.75 的子样本。使用 G01 原有的三灯指数响应、湿润度和视角残差，乘子来自 field1 的冻结参数。探针是离线近似，未使用真实可见标签。详见 [probes_k.py](probes_k.py)。

令 $w$ 为 field1 相对 exp 的乘数减一。单帧调制量 $a=w$，相邻状态为 $a=\sqrt{w_t^2+w_{t+1}^2}$。对每个误差项取 $D=e_{field1}-e_{exp}$，学习目标为 $Da/(a^2+0.015^2)$，在目标输入上乘回其自身的 $a$。另预测人工分母、各程序的误差和带符号的亮度变化。先按片段汇总再除以预测的人工分母，乘 P03 权重求和。预测分母有正下限，真实计分使用实际人工值。预警和成对排序分别使用程序分值和单独学习的配对差。

[核岭回归](rank_k.py)使用固定单位的内积项和径向基项。相位总权重相同。开发期逐组留出，选择特征组、带宽和正则项。目标为相位等权下平均配对遗憾、0.15 倍差值 MAE、0.004 倍排序错误率、0.002 倍涨跌错误率之和，再加 0.1 倍最差配对遗憾。18 组候选专属规则参加主选，另有 9 组同时移除候选响应和调制尺度的环境消融。校准报警和拒绝幅度采用同一开发期的留组预测。主规则的拒绝幅度基于 40 窗普通中位数。删相位时保持超参数固定。

提前求解使用分块逆矩阵，令 $R$ 为加正则的核矩阵之逆，$C$ 为完整系数，删除相位 $g$ 后的系数为 $C-R_{:,g}R_{g,g}^{-1} C_g$。同一份新输入核矩阵可以计算全部删组投票。[实测对照](audit_dev_k.py)另按相位分别重新求解检查。

## 独立结果及复核

[盲测结果](../reports/P03K-held.json)与事先推送的预测文件分开保存。下列命令复算配对差值、逐段选择、预警、方向及迁移，独立核对 104 个程序分数、120 对相邻状态和每种方法的 96 次报警事件。

```powershell
python -I -B -X utf8 p03k/replay_k.py --tables
python -I -B p03k/audit_blind_k.py
python -I -B p03k/transfer_public_k.py
```

## 本机只读核查

从仓库根目录执行。沿用 [P03J 本机依赖](../p03j/README.md) 和相同的单线程环境，包括既有历史缓存、AOEM 投影结果、冻结场景、Blender、可处理 EXR 的 Python，以及 ASR_STUDIO_ROOT 和 AOEM_ROOT。库版本、浮点执行与本机冻结记录需要匹配。保持 Python 断言开启。

```powershell
python -B p03k/history_k.py verify
python -B p03k/observe_k.py audit
python -B p03k/transfer_k.py verify
python -B p03k/transfer_k.py audit
python -B p03k/package_k.py audit
```

## 重新开展一次实验

另设独立研究输出目录，保持历史数据只读。不要向已有批次写入。命令均在上一步成功后执行。新批次会生成不同的相位和摘要。本机核查默认比较仓库本批的公开文件，另行运行时应在单独工作副本中换用本次导出的记录。

```powershell
$pool = Join-Path $env:ASR_STUDIO_ROOT 'Scratch/YA-001/v009/ASR/P03/Compiler'
$k = Join-Path $pool 'K01'
New-Item -ItemType Directory $k -ErrorAction Stop
python -B p03k/history_k.py save
python -B p03k/transfer_k.py prepare
python -B p03k/freeze_k.py freeze
python -B p03k/freeze_k.py decide
python -B p03k/freeze_k.py export
```

先保存上一步标准输出作为新的 P03K-groups.json 并锁定，再开始生成独立参考。计分后保存 K01 下的 held.json 为 P03K-held.json，迁移导出的标准输出为 P03K-transfer.json。只公开这些汇总。

```powershell
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03k/arcs_k.py -- $env:ASR_STUDIO_ROOT
python -B p03k/observe_k.py collect
python -B p03k/observe_k.py score
python -B p03k/transfer_k.py test
python -B p03k/transfer_public_k.py --export
python -B p03k/package_k.py reload
python -B p03k/package_k.py paint
python -B p03k/package_k.py audit
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ./p03/display.py -- --studio $env:ASR_STUDIO_ROOT --run Blind03K --bench Show03K
python -B p03k/review_k.py
```

预览页面只在本机生成。每段左侧为 Cycles 参考，中间为带拒绝的预选程序，右侧可切换另两个已重载程序。方向列表示每对相邻帧的高光亮度变化。评分比较仍用冻结的单采样设备成本，独立的 4× 质心绘制仅用于复测和导图。

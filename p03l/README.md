# P03L　换光速度与拒绝成本

预注册四组新相位，各组 16 帧中速和 16 帧快速，共 128 帧。组内口型、相机、灯光初相参数和采样种子相同，角度和强度频率从 2、3 改成 3、4。统计单位是四对。每段单独决策。

- 主策略为 policy.py 的 pick。对照固定 exp（P03I）、固定 field1、速度规则（中 exp 快 field1）、K 原始及带拒绝、L 无拒绝。按 K 原七项 E 和 13 程序最优计算平均、最坏、快速遗憾。亮区硬阈值 0.016 固定。
- K 的预测只替换覆盖项。I/J 历史 40 窗按相位加权，核岭拟合加权覆盖损失差。特征含速度、相位代理、候选的阈值邻域比例、空间斜率、软覆盖涨缩和亮区中心移动。K 八段用作独立于拟合的历史校准，已知其结果。按特征距离加权误差，外推时向全体残差收缩。只有原始改选且改选预计损失更低才切换。概率为经验频率。K 票数不作概率。
- 预警分离评价 I、J、K 直接与加余量，阈值 1.03，成本 4 FN + FP，默认观察直接预警。迁移在 K 的 64 项预算结果中按区域和种子选最低平均误差，允许从零搜索。K 已揭盲，只计 L 验证。
- 本机用同 K 环境，新建独立 Compiler/L01，运行 python -B p03l/run.py freeze，提交预选，再以 K 的 Blender 参数运行 p03l/arcs.py，随后按 collect、score、audit、transfer 顺序运行 run.py。已冻结的 CSD 套件和运行时不变。

## 公开复算

在仓库根目录用带 NumPy 的 Python 3.11 或以上运行，保持断言开启。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -I -B p03l/replay.py --before
python -I -B p03l/audit.py --before
python -I -B p03l/test_l.py
python -I -B p03l/replay.py
python -I -B p03l/audit.py
python -I -B p03k/csd/check.py
python -I -B p03k/csd/test.py
```

带 --before 的命令不读 L 的参考分。复算使用公开预选特征，重建空间探针仍需私有资产。完整复测在 run.py transfer 之后依次执行 verify_player.py bench、verify_player.py paint，再用 p03/display.py 的 Blind03L、Show03L 两个参数出图，最后执行 verify_player.py review。使用冻结 K 播放器，绝不覆盖旧批次。

[报告](../reports/P03L.md) · [预选](../reports/P03L-before.json) · [独立观测](../reports/P03L-held.json) · [区域迁移](../reports/P03L-transfer.json)

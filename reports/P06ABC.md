# P06A–C　从本机 Cycles 到角膜介质反射程序

[公开测量](P06ABC.json) · [材质审计](../p06/audit.py) · [标量计算图](../p06/graph.py) · [编译与计量](../p06/micro.py)

**结论**　以原始数学程序为输入可以省去反推局部公式的图像拟合。固定折射率后再显式化简减少了程序体积，但两轮 GPU 中位时间与普通编译器常量版相同。未测出额外的稳定速度优势。尚未做相同预算下的图像搜索、源码搜索及混合搜索对照。

## A　真实依赖

Blender 5.3.0，构建 02f0899d78e3，OptiX，RTX 5090。读取 D87 两眼渲染可见材质，从活动输出向上追踪，均有 Fresnel、透明与光泽节点。Fresnel 的 IOR 无外部连线，值为 1.343000054359436。光泽粗糙度 0.073。此项只证明节点可达与静态依赖，未记录每条光线的分支命中。皮肤两个 Principled 节点中有一个粗糙度、金属度与次表面权重来自连线。不能将其默认数值常量化。优先选用明确固定的双眼参数。鼻、唇分区材质及 GGX 参数链尚未特化。

逐文件摘要见数据。本机安装包有 [SVM 节点](https://github.com/blender/blender/blob/02f0899d78e3/intern/cycles/kernel/svm/fresnel.h)、[函数定义](https://github.com/blender/blender/blob/02f0899d78e3/intern/cycles/kernel/closure/bsdf_util.h)、closure、bsdf_microfacet 和 shade_surface 头文件。另核对同构建 [shader_graph.cpp](https://github.com/blender/blender/blob/02f0899d78e3/intern/cycles/scene/shader_graph.cpp)，已有常量折叠与简化逻辑。直接光可见性、光路选择和多次反弹依赖场景，均不在单个 Fresnel 算子内。

安装包函数文件声明 BSD-3-Clause，SVM 调用文件及远端图编译文件声明 Apache-2.0。参考源码、提取图、生成着色器和编译结果仅在本机实验目录。公开提交只提供研究工具与统计，未把 Cycles 实现并入 MIT 运行库。后续分发派生产物前需按具体文件保留适用声明并独立复核。

## B、C　输入范围与证明

受限解析器读取固定摘要函数的赋值、算术、平方根、比较和返回，生成标量 FP32 与布尔有向无环图，共享相同子式。固定 eta 后，在已归一且朝前的法线及观察向量下，c 在 [0,1]，abs(c) 可直接取 c。判别式为 eta²−1+c²，下界约 0.804，故可移除全反射分支。背面会倒置折射率，须保留原始程序。此轮显式实现了这些规则，未调用另一台机器的 Student APFL-CSD，未实现通用向量、RGB 图或自主近似搜索。

比较隔离的原始 C++ 函数、CPU 图解释器和 Vulkan 片段程序，均不使用 Combined 或参考图。1,048,576 个等距输入含端点，CPU 图与严格浮点 C++ 的最大绝对差为 0。额外四组折射率各 100,002 个输入，两个 CPU 图逐值一致。背面低折射率、边界和超出范围值拒绝特化。

|输入|图节点|SPIR-V 字节|GPU 两轮 P50 微秒|两轮 P95 微秒|GPU 最大绝对差|
|---|---:|---:|---:|---:|---:|
|动态折射率|26|1152|11.360 / 11.200|11.584 / 11.392|4.77e-7|
|仅提供常量|26|1064|11.072 / 11.232|11.264 / 11.424|4.77e-7|
|ASR 显式化简|20|988|11.072 / 11.232|11.264 / 11.310|4.77e-7|

同一设备、原 Vulkan 消费端、glslc -O，1024² 全屏三角形，正反各预热 32 帧并计时 512 帧，批末时间戳及单独读回。包括生成输入、绘制及写入，不是纯算术计时。编译期参数传入与化简两者的平均绝对差均 1.52e-8。此微测独立于 P05B 盲测，未改变冻结的脸部程序。

## 本机复测

以 Blender 后台只读打开 D87，运行 p06/audit.py，最后一个参数指定新的私有 JSON 路径。设置 AOEM_ROOT 和 ASR_STUDIO_ROOT，沿用本机 MSVC、Vulkan SDK、EyeAsset02 设备绑定及安装目录下的 cycles/source。用未占用的试验名。

```powershell
& $py -B p06/check.py $cy
& $py -B p06/micro.py build Source02 $cy $audit
& $py -B p06/micro.py measure Source02
```

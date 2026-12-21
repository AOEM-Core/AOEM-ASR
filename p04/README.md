# P04A　同设备计算与图形共用光照表

**实测通过 Vulkan 内部交接，AOEM 投影输出到 Vulkan 仍需主机。** 此处不新增 AOEM ABI，不替换执行计划，也不改变已冻结的播放器。

## 能力核对

只读的 AOEM 170c38b0 中，sdk/compute-native/include/aoem.h 引向 crates/ffi/aoem-ffi/include/aoem.h。实际路径 [统一调用](../p00/aoem_wire.py) → [投影](../p02/runtime.py) → [打包](../p03/resident.py) → [Vulkan 绘制](../p02/draw.cpp)。本机诊断 DLL 导出 aoem_execute_ops_wire_v1 和 aoem_compute_result_take_v1。crates/ffi/aoem-ffi/src/packed2_projection_wire.rs 第 163、370、392 行分别返回 f32_le、计入最终读回、将结果序列化成字节。本次接口和导出中未找到可直接供图形消费的外部内存与信号量对。没有据此推断其他 AOEM 模块的能力。

auto 实际选 CUDA。两项计划各用 16,384 B 输入、74,368 B 常驻资源，最终每次读回 16,384 B，中间传输 0 B。正常两表共返回 32,768 B，重复一致性检查另返回相同字节。两次 prepare、各两次 execute、释放及本机加载保存合计 3,400.35 ms。两种绘制路径都保留此成本。AOEM 与 Vulkan 用相同设备 UUID。

## 实验

现有 scene 162,625,256 B 中四行角度表各有 256 × 8 个 FP32 值和尾哨兵。检查低 16 位全零后，将各行打包为 4,096 B 的 BF16 数据，尾部留空。当前保留原固定布局，**上传总字节数未下降**。输入由主机准备。纯 Vulkan 的 [计算着色器](expand.comp) 每组读一行，组内屏障后就地展开及补周期端点。共享同一 VkBuffer、设备、图形计算队列与描述符。初始化使用 transfer write → compute read/write → vertex read 的显式屏障，沿用原提交与等待逻辑。没有创建第二个调度器。

|路径|三次 Vulkan 初始化 ms|三次墙钟 P95 ms|
|---|---|---|
|原始表|204.07 / 85.10 / 88.32|0.3043 / 0.1966 / 0.1855|
|共用缓冲|424.44 / 99.13 / 97.82|0.1594 / 0.1994 / 0.2760|

每次预热 74 帧、计时 1110 帧，640×480，4× 质心。计算队列时间戳区间 6.464 / 5.856 / 4.352 微秒，计算结束到屏障后底部时间戳 0.288 / 0.288 / 0.256 微秒。后者为区间估计，包含命令及时间戳开销，不含主机等待。首轮建管线和驱动缓存影响大，未证明提速。每个实例的三块常驻分配合计 194,082,544 B，64 B 控制，计时内零图像读回。

六轮共 6660 个计时帧。共享版另在计时后读 32,896 B，逐字节等于原始表。两路径七个诊断图指纹均相同。错误 UUID 拒绝后恢复，越界控制拒绝后复核图像，shutdown 后拒绝绘制，再建成功。使用原有 RAII 生命周期释放新管线、模块和查询池。未注入设备丢失或追踪驱动内部泄漏。

## 后续接口需求

建议由 AOEM 所有者评审可选的设备内结果交付能力。已有 prepare / execute / release 仍负责调度。需协商 UUID、内存类型、格式、对齐、偏移与有效范围，并传递生产完成及消费完成的同步值、所有权和销毁顺序。CUDA 互操作需要兼容的可共享内存与外部同步对象，仅有设备 UUID 不足以共享。保留不支持设备的旧路径。尚未实测 CUDA 外部内存或第二张显卡。

本机用 P03K 的 AOEM、AA01 与 Player_exp 工作区，设置 ASR_STUDIO_ROOT、AOEM_ROOT，MSVC 与 Vulkan SDK。使用新名字防止覆盖。

```powershell
python -B p04/build.py Interop01
python -B p04/test.py Interop01 Share01
```

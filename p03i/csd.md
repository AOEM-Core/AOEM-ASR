# P03I　APFL-CSD 本机实验接口

[协议实现](csd_api.py) · [进程测试](csd_api_test.py) · [历史复核](csd_replay.py) · [P03H 子式及判定规则](../p03h/csd.md)

供独立研究程序试接。调用方只传递数据，子进程使用 Python 和 NumPy 执行现有 P03H 算法。未调用或修改 Student、角色资产、AOEM 公共 ABI 和逐帧渲染路径。尚未验证正式产品集成。

## 数据约定

从仓库根目录运行 `python -I -B p03i/csd_api.py`。标准输入为一个无 BOM 的 UTF-8 JSON 对象，以 EOF 结束。每次调用启动新进程。标准输出为一个 JSON 对象。接口版本与已有任务、程序及子式的版本独立。

```json
{"format":"csd.request/1","op":"describe","args":{}}
```

|操作|args 提供的字段|成功时的 result|
|---|---|---|
|describe|空对象|请求与响应版本、操作表、数据格式及判定值|
|fit|task|选出的 csd.program/1|
|fragments|program|可导出的 csd.fragment/1 子式列表，允许为空|
|bind|fragment、variables|给定目标变量名列表的全部一对一候选绑定，可直接放入新任务的 imports|
|predict|program、x|按输入行顺序排列的预测数组|
|evaluate|program、test|独立集上的状态、依据、MAE、基线、验证和测试误差比|

- `csd.task/1` 包含 format、train、validation，可选 imports 和 max_programs。每份样本中 x 含变量名到等长实数数组的映射，y 是对应的观测值。validation 必须有逐行 group，至少分两组。调用方负责避免训练、验证与测试样本重叠。
- 跨任务流程为 fit → fragments → bind → fit → predict 或 evaluate。bind 只接收单个子式和目标变量名，枚举绑定。目标 fit 通过分组验证选出程序，实际采用的绑定要检查程序 terms 引用的别名。保存程序本身即可脱离源数据预测。evaluate 另需 test 对象，内含 x、y，可选 group，按原规则逐样本计分，不重新选型。
- 成功返回 `{"format":"csd.response/1","ok":true,"result":...}`，退出码 0。evaluate 的 recovered、approximation、budget_exhausted、insufficient 都属于有效结果。成功恢复仅表示预测满足当前数值阈值。
- 请求被拒绝时退出码 2，返回 `{"format":"csd.response/1","ok":false,"error":"invalid_payload"}` 等错误。错误码区分 invalid_json、invalid_request、unsupported_version、unknown_operation 和 invalid_payload。未知请求版本单独拒绝。任务、子式或程序版本不匹配属于 invalid_payload。若进程无有效响应，调用方应按执行失败处理。

## 最小调用

此处用同一解释器举例。调用端仅用标准库。运行子进程的解释器需要能在隔离模式下导入 NumPy。

```python
import json
import subprocess
import sys

def call(op, **args):
    req = dict(format="csd.request/1", op=op, args=args)
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "p03i/csd_api.py"],
        input=json.dumps(req, allow_nan=False).encode("utf-8"),
        capture_output=True, timeout=60,
    )
    reply = json.loads(proc.stdout)
    if reply["format"] != "csd.response/1" or proc.returncode or not reply["ok"]:
        raise RuntimeError(reply.get("error", "worker failure"))
    return reply["result"]

program = call("fit", task={
    "format": "csd.task/1",
    "train": {"x": {"u": [-2,-1,0,1,2]}, "y": [-4,-2,0,2,4]},
    "validation": {"x": {"u": [-3,3]}, "y": [-6,6], "group": [0,1]},
})
print(call("predict", program=program, x={"u": [4,5]}))
```

## 验证

公开测试仅用合成数据。四组测试在 CPython 3.12.6 配 NumPy 2.2.6，以及 CPython 3.13.13 配 NumPy 2.3.4 两个环境下都通过。源任务学得高斯子式，重绑定到两个中文变量后，以六个候选的预算恢复目标关系。输入换序预测逐值一致，共线样本返回 insufficient。22 个非法请求均按预期退出并给出错误码，覆盖重复字段、非法编码和数值、未知版本、嵌入测试标签、子式摘要损坏、缺失变量和错误证据结构等。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -I -B p03i/csd_api_test.py -v
```

归档回放另需 P03H 的原始 General 目录及新的输出文件。以下命令核对两批冻结清单和已锁文件，再逐个进程重载历史程序。

```powershell
python -I -B p03i/csd_replay.py "$env:ASR_H01_GENERAL" "$env:ASR_I01_RESULT"
```

用 P03H 原环境 CPython 3.12.6、NumPy 2.2.6 复核 140 个旧程序，状态、判定原因、MAE、基线及两个相对误差均与归档结果一致。50 个恢复、30 个有限近似、40 个达到预算、20 个证据不足。另有 10 组子式重提取与绑定列表一致，6,000 个预测值与保存结果逐值相同。这项复核衡量兼容性，未作为新增泛化样本。

接口适用于本机可信的离线实验。子式摘要用于发现内容变化，不能证明来源。调用方仍需管理授权、样本来源、运行时限与存储。自动绑定延续现有上限，每个子式至多含两个原始变量，二元绑定数量会随目标变量数平方增长。

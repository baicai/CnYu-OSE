# P0 首稳定 partial 瓶颈：权重结构核对与待实测探针（2026-12-26）

**状态：源代码/权重元数据已核对，完整实际模型逐阶段时序尚未执行。** 原预检发现本机可用 RAM 7.80GiB，低于本轮10GiB前置门禁，立即退出；未开启模型、麦克风、推理进程。保留原正式识别行为与稳定判据。

## 已具备的事实
- 原正式 0279b31 真实准备态两条固定公开 PCM：首稳定 partial 普通话1716.92ms、混合语音436.72ms，明显未达300ms，识别准确率与上版相同。0.35ms只代表软件动作到注入捕获，不是识别时延。
- 已直接读取现有原 encoder ONNX ModelProto 的 metadata_props，未初始化推理。文件 SHA256 8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b 与既有官方 manifest 一致；model_type=zipformer、T=39、decode_chunk_len=32。命令 `profile_first_stable_partial.py --metadata` 已实际执行成功。
- Sherpa 官方当前源码将 Zipformer 的 T 映射为 chunk size、decode_chunk_len 映射为 chunk shift；在线 transducer 在足够的特征帧累计后才解码且特征帧移为10ms。这意味着该权重的第一轮原生识别约需要390–400ms音频窗（还需特征、实际说话内容、推理与调度）；是架构推断而非新测得的精确底限。混语436.72ms与此一致；普通话较慢的精确原因尚需实际逐帧记录。
- 原录入管线以20ms帧立即入队，队列 get(timeout=.05) 在数据到达时立即唤醒，并非每帧固定50ms sleep；原 worker 每帧 accept 后在SDK ready期间解码，worker返回实际 decode_count、worker wall/cpu；Tk 原30ms更新，未发现必须先改的固定人为缓冲。因此尚不应改采样分包、伪造前缀或更改稳定判据。
- 官方来源：[Zipformer 模型类](https://github.com/k2-fsa/sherpa-onnx/blob/master/sherpa-onnx/csrc/online-zipformer-transducer-model.h)；[在线 transducer 解码条件](https://github.com/k2-fsa/sherpa-onnx/blob/master/sherpa-onnx/csrc/online-recognizer-transducer-impl.h)。公开当前源码用于核证架构，不冒称本地二进制2.0.1已按逐行源码复验。

## 下一次实际测量
新 `source/engine/profile_first_stable_partial.py` 是仅研究探针，语法及轻量 --metadata通过。它沿用原模型、原工厂、原Tk按钮、原 Replay 20ms节奏及原稳定前缀判据，测量 callback→queue get→adapter request→SDK返回首非空/首稳定→Event→真实Tk widget文本更新（不代表物理屏幕绘制），并记录每帧解码数、worker wall/cpu、采样时间、Pacing lag、最大排队、实际字错和最终关闭。只写聚合数据，无音频/识别文本/真实设备捕获。

必须待可用 RAM≥10GiB（每条之前再次检查），期间原硬保护6.01GiB；仅串行两个已授权既有公开 PCM。原 OSE Storage 环境下以2线程运行：

```
python -B source/engine/profile_first_stable_partial.py <D盘项目data/workspace的新证据路径>
```

只有实证发现可消除的真实耗时且输出/时序不变才做最小产品修复；若主要是该模型原生窗口，应评估既有候选中更短原生编码窗口/语言能力，而不是强行缩短SDK chunk、将快速错误字当稳定输出或降低指标。暂无产品修改或新验收结论。

## 既有更短流式资产核查（同一实际本地存量，非新模型实验）
- 实际同一解析脚本也独立确认 D:/models/CnYu-OSE/x-asr-160ms-zh-en-int8-2026-06-05/encoder.int8.onnx SHA256 aad87c04ae3a6332f14560f602b830bafa669e6d8f0db9879debc7c5071765c8 与原精确清单一致：Zipformer2 T=29、decode_chunk_len=16。潜在初始特征窗约300ms、步进160ms，结构比原版短，但不表示300ms以内稳定字。
- 该候选已于12/25按20ms真实节奏、同4条公开数据、同SDK完成实际比较，全部首稳定 partial 反而更慢（1355.57/1345.24/713.57/690.25ms，对照1079.04/1080.95/440.34/439.08ms），普通话0/27→3/27错，混语8/30→5/30错。故已有负面实证，不再重复相同选型比较，保留研究资产而不切换默认。[此前实际比较](ASR-P0-X-ASR-160ms-real-comparison-20261225.md)。
- 原有 Vosk small-cn 0.22 实际首稳定 partial P95 普通话2489.196ms、混语2839.652ms，混语实时积压，非通用候选；原 FunASR/SenseVoice/Whisper为现有整段/第二遍配置，并非已核更短的真实流式导出；粤语WeNet当前为粤语专用研究，非已核更短的普通话/中英同目标资产。当前无已证可达300ms且可替换的存量模型。未来若另选，仅考虑原生初始完整特征窗明显小于300ms、真正因果流式、中文及中英实测准确率可比较且兼容本机CPU资源的成熟授权资产，不改模型权重metadata冒充可达。
- 已另核本机运行时同版本官方tag源码确切行： [Zipformer chunk映射 L43-L45](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-zipformer-transducer-model.h#L43-L45)、[Zipformer2 L48-L50](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-zipformer2-transducer-model.h#L48-L50)、[整个chunk判断 L249-L252](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-recognizer-transducer-impl.h#L249-L252)、[10ms帧移 L366-L382](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-recognizer-transducer-impl.h#L366-L382)。通过官方raw tag实际读取并按源文件行计数；本地权重元数据与tag源码相符，仍非对本机二进制逐行调试。

## 后续自然窗口实际阶段分解（仅第一条完成）
正式 b1a35e7 实际原准备窗口、真实 Zipformer+FunASR 双模型、真实 Tk 原 F8 handler，以20ms墙钟节奏注入既有公开 AISHELL idx2。前置 RAM10.038GiB，观察最低9.374GiB，实际会话已关闭。完整第一行原stdout独立保存在 [聚合回执](../evidence/first-stable-partial-aishell-20261226.json)（SHA256 3505250C790F9B4BEB2DEB9124F0D3A7414D9A90F3498908344ABD04D40C3E6C）；原脚本在第二条独立 RAM 9.82<10GiB 检查停止（exit1），没有第二模型推理或重试，未生成原整批输出文件。回执明确为 stdout 保存而非伪造整批输出。

| 实测阶段 | 第一轮真实SDK解码 | 首次非空且稳定raw |
|---|---:|---:|
| 已进入PCM（20ms帧） | 第21帧 / 420ms | 第85帧 / 1700ms |
| 注入开始→callback | 428.643ms | 1717.061ms |
| 比PCM计划迟滞 | 8.643ms | 17.061ms |
| callback→队列get | 0.145ms | 0.093ms |
| 队列get→adapter | 0.067ms | 0.073ms |
| SDK worker处理 | 21.371ms | 16.685ms |
| adapter全请求 | 21.611ms | 16.930ms |
| adapter与worker差 | 0.240ms | 0.245ms |
| 捕获→raw响应 | 450.466ms | 1734.156ms |

首次稳定 raw→Event 0.038ms、Event→实际 Tk widget 文本 21.803ms，总1755.997ms。最大帧排队8.079ms，最大adapter请求23.675ms，非解码帧worker中位0.189ms。234帧/14次decode；stream/final均0/11错误、原final唯一且来自refiner。此数据明确：原权重T39初始完整窗的约390ms推断与实际420ms PCM首次decode一致（并非精确390ms；特征处理/20ms帧边界等造成差异）。首次有字等到1700ms，按320ms步进约第五个窗口，实际内容与模型输出主导，不是软件隐藏1秒。回调时间基于固定公开PCM注入，而非物理录音设备；widget更新时间不是显示器绘制时间。

不做代码级微优化冒称能达到300ms；墙钟注入、队列、IPC与Tk均没有解释数量级差距的人工等待。继续保留当前真实逐字/整句路径，并在有明确更短原生完整窗的成熟合适模型时进行同分母研究。原混语上轮436.72ms仍有效，但本次没有其分解数据。为防第二条资源门禁丢失第一条，本轮仅修研究脚本：逐条保存已完成证据、资源停止记录未完成及原因，新增 checkpoint 单测通过；全部34项既有/新增回归通过，未修改业务识别门槛或模型。

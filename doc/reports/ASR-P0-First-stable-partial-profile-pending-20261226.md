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

# P0 因果低延迟中文/中英混语模型：候选筛选（2026-12-26）

**结论：本轮未找到同时证明原生首完整输入窗明显小于300ms、中文及中英混语、可在当前Windows CPU/低资源端侧运行的可替换成熟权重。** 不下载、不启动模型、不改变正式策略。保留两条具体有价值的后续研究线索，不把作者申报效果当本机验收。

基线：affeca5 实测原模型首次decode需420ms PCM；普通话首次稳定1700ms PCM/事件1734ms。队列约0.093ms、原worker约16.685ms、Tk文本约21.8ms，不是界面人为缓冲导致；固定 X-ASR 160ms 曾实测4条均比基线更慢，不能再凭chunk名换模型。

## 1. 因果自适应输出研究参考：X2Streaming-ASR-4B-1009（不进入本机候选）

- [作者论文 v1 §2.1](https://arxiv.org/html/2609.08672v1) 明确 Voxtral Realtime 原生因果音频编码、16kHz输入、12.5Hz音频token（80ms），模型对每个音频token决定是否提交，不使用固定全局延迟；历史缓存增量复用。其 [官方推理说明](https://github.com/X-Square-Robot/X2Streaming-ASR#model-scope) 对 zh/en/cs 提供具体语言模式，明确支持中文、英文、中英混语。
- 固定[HF权重 revision 4c8df16b8d7f8b50c95590c4d7907436ebe4aa08](https://huggingface.co/x-square-robot/X2Streaming-ASR-4B-1009/tree/4c8df16b8d7f8b50c95590c4d7907436ebe4aa08)，官方API文件表的 model.safetensors 8,859,465,384B、LFS SHA256 fadba62dde440bb7e31c011f2b85b3d3bc5d6b1a1c265ebc4f968c28b5bfe5c1。实际读取的是API元数据及小型配置JSON，不读取权重。processor: hop160/16kHz=10ms、win400=25ms；模型audio_length_per_tok=8、BF16，原兼容配置仍有default_num_delay_tokens=6，必须使用作者自适应推理路径才能落实论文机制，不能直接用普通固定delay接口冒充80ms提交。
- 作者报告中文字符末端→提交平均32–109ms，P95多320–480ms；该指标不是录音开始→首稳定字，作者表明某些基线只按音频轴不含算力/服务耗时。真实初次前端窗口、具体字何时听清及机器运行时延仍未在本机验证。80ms只证决策节奏，不证首稳定目标。
- 代码及权重 [MODEL_LICENSE](https://github.com/X-Square-Robot/X2Streaming-ASR/blob/main/MODEL_LICENSE.md) Apache-2.0，HF同样标注；商用依赖/训练来源另评估。官方推荐Linux、Python3.11、NVIDIA CUDA；8.86GB权重仅磁盘/最低参数内存，KV/运行时另需资源。当前Windows实际查询仅 Intel(R) Graphics、AdapterRAM约2GiB（驱动报告值，不是专用GPU显存证明），无当前已验证CUDA/ONNX端侧适配。**不下载、不作为当前本机方案**。研究价值是位置相关的提交与原生因果80ms机制，而非复制其大模型。

## 2. 轻量真实流式架构线索：Scicom Tiny Malaysian STT（同一encoder，暂不下载）
发布方[Transducer](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-Transducer)和[CTC](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-CTC)明确马来/英文/普通话/泰米尔语混说，因果encoder、可在Sherpa CPU一线程运行，适配ONNX，无需重做录入。实际从官方HF API获取固定revision文件清单、LFS SHA及73B streaming.json：

| 类型 | 固定HF revision | 160ms文件总大小 | 发布方160ms流式结果 |
|---|---|---:|---|
| Transducer v6默认 | [2468e86fe1110cf9ce546ec97a5923b30db9183e](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-Transducer/tree/2468e86fe1110cf9ce546ec97a5923b30db9183e/streaming/160ms) | 49,308,310B | 词尾稳定P50/P90 329/343ms；FLEURS Mandarin CER25.5%，马来基准17.2% |
| CTC v6默认 | [c190b4a61a36d93a25344eae25da518a419178cd](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-CTC/tree/c190b4a61a36d93a25344eae25da518a419178cd/streaming/160ms) | 41,521,334B | P50/P90 302/341ms；Mandarin CER25.6%，马来基准24.4% |

两份 [配置1](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-Transducer/blob/2468e86fe1110cf9ce546ec97a5923b30db9183e/streaming/160ms/streaming.json) / [配置2](https://huggingface.co/Scicom-intl/Tiny-Malaysian-STT-CTC/blob/c190b4a61a36d93a25344eae25da518a419178cd/streaming/160ms/streaming.json) 的 chunk_frames=8, chunk_ms=160, left_frames=128, left_ms=2560。官方模型卡原生accept_waveform/is_ready/decode说明按20ms输入不断输出，但例子尾部显式加660ms零音频以flush lookahead（该padding并不等于真实必需首窗或精确lookahead）。**仅证160ms stride及左缓存，不证原生完整初窗<300ms**，未读取ONNX权重任何部分，无法声称确切T；发布方稳定词尾时延也不等于首字。普通话准确率偏弱且地域适用性有待单独验证。Apache-2.0为官方卡标注，训练数据及商用分发义务待核。不为追160ms名义stride继续下载猜测。

精确权重清单（官方 LFS SHA256，不是本机校验值）：
- Transducer encoder.int8.onnx 38,975,612B / 6e2ed9ef79403aac981202462bbb6c600e7d38eada117cc95bb42153061f1cf8；decoder 6,672,512B / 4402a37175b5e3c3c0c0c043757a491dd20e67347c55d90d3d3e0dec9b7a842e；joiner 3,584,346B / 10c7a3acb2af86c36d26c8d4d37318ef9c546bb8707db9c0e6e47943d68522fe。
- CTC model.int8.onnx 41,445,494B / 7a7fafe12ace35b607e69cf583ed8c14e5648b2ad813968fad759d76fafe559a。
- 两者 tokens.txt 75,767B（官方Git blob ID 20d2d7e6d4fe0f6c532d764bc8ceebd921653b99），streaming.json 73B。

## 3. 排除容易误判的模型，不增加测试线
- Confucius4-R2T2 0.6B虽有80–2000ms输出可配置且中文/英文公开权重，但 [作者论文v1 §1](https://arxiv.org/html/2611.06043v1) 说明音频编码器仍双向处理当前可见窗口，未因果化；稳定append-only输出不等于原生因果输入。其0.6B卡继承Qwen3-ASR编码器，仅训练语言解码器；此轮明确因果条件下不选择。官方FunASR Paraformer流式示例 [源](https://github.com/modelscope/FunASR/blob/main/README.md) 使用600ms步长/原480ms等已有研究，不符合首窗口目标。Sherpa小模型中文/混语仍不能仅按体积或名称判定，现有短步长X-ASR实际负面结果优先。

下轮只有出现**有证据的原生初始完整窗/未来上下文明显小于300ms**、成熟精确权重、普通话及中英混语、端侧资源可用时，才从官方资产小清单核准下载/实测（D盘、每条RAM≥10GiB、6.01GiB硬停止、同一公开PCM及原稳定判据）。不得以稳定输出/文档数代替效果；保持当前正式模型，不影响独立的真实噪声/主讲人/端侧录音研究。

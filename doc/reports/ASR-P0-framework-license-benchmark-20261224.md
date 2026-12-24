# 离线语音识别技术研究：P0 框架、模型与推理路线
日期：2026-12-24；资料来源：下列官方项目、模型发布者与当前 Windows 源码只读检查。结论为选型研究，尚未下载模型、运行音频、测量识别性能或完成商业合规审批。

## 结论及首期路线
* **主线候选**：sherpa-onnx 原生 Windows x64 CPU + 中英双语 streaming Zipformer INT8。保留逐帧输入、持久识别会话、端点检测和 final flush，避免松键后才首次识别整段语音。
* **现有基线**：Octop 已使用固定 SenseVoice ONNX 整段解码；继续作为对照，不在研究阶段改变 Octop/DSH。条件成熟后才评估独立 SDK/统一接口，非直接强制集成。
* **轻量对照**：Vosk small-cn，可测试封闭命令语法，但自由中文听写可能不足。**听写对照**：SenseVoiceSmall-GGUF 官方 Apache 模型与 Whisper.cpp 多语 base/small q5。Paraformer 在线模型与 Qwen3-ASR 仅作资源允许时的第二梯队。
* 许可证清晰≠全部商业分发条件已满足。源码、精确模型权重/量化资产、依赖、VAD、数据集、归属/NOTICE、硬件 SDK分别清点；没有明确权重授权的载体不得默认纳入商业包。

## 六条候选路线及具体证据
|路线|推理与资源（资料值，非实测）|源码与所选权重许可|首期判断|
|---|---|---|---|
|sherpa-onnx / Zipformer|原生 Windows C/C++，stateful online transducer；2023-02-20 中英模型 INT8 清单 encoder182MB、decoder13.1MB、joiner3.23MB，共约198.4MB，不含运行时；实际三文件组合与版本冻结时核对|代码 Apache-2.0；发布者该模型卡 Apache-2.0，上游 checkpoint 同标 Apache-2.0|优先实际同机基准，目标低延迟与中英；未证明本机 CER、RSS 或首字延迟|
|SenseVoice|基座多语非自回归整段识别；现有 Octop ONNX 239.23MB；另有官方 SenseVoiceSmall-GGUF 模型卡 Apache-2.0，Q8_0约254MB，额外 VAD/运行时及峰值内存另计|源码 MIT；原 SenseVoiceSmall 权重使用自定义 Model License（ v1.1，有来源归属、行为/终止等条款）；Octop 所用精确转换 revision README 未标许可；独立 GGUF 模型卡明确 Apache-2.0，不由此追溯旧权重|现有整段基线 + 后续听写候选；分段/VAD 不等于原生 stateful streaming；GGUF 精确 revision、CPU Windows 可执行构建待冻结|
|FunASR / Paraformer|缓存式流式；官方例子 9600 samples/16kHz 即600ms chunk；固定新版 model.pt 881MB|源码 MIT；官方 paraformer-zh-streaming 特定 Apache-2.0 snapshot 标签 apache-2.0-20260804，commit fd2af606b37d7fb8b3b8a218c5be5b07b53ef6ba；历史847afc0模型卡原为 model-license，不可混用|有成熟流式能力，但原权重超目标；默认chunk难达首字300ms；量化/小chunk必须单独测试许可、精度与资源|
|Whisper / whisper.cpp|原生 Windows CPU C/C++；official multilingual tiny/base/small q5_1 分别约31/57/181MiB；滑动窗重译，不等同真正逐帧有状态 streaming|OpenAI Whisper 代码和原权重 MIT；whisper.cpp MIT；发布者转换模型仓库 MIT|多语听写/噪声对照；base或small量化优先，不选仅英文 .en|
|Vosk|原生Windows x64、连续 partial/final、可配置 grammar；官方 small-cn-0.22 42MB；官方小模型运行内存约300MB仅估计|源码 Apache-2.0；官网模型清单该中文小模型 Apache-2.0|轻量命令和离线回退对照，测试开放中文听写和混合语言，不预设高精度|
|Qwen3-ASR|官方0.6B checkpoint model.safetensors约1.88GB；官方Transformers离线与vLLM streaming示例；原生Windows CPU流水线本轮未证实|源码 Apache-2.0；官方Qwen3-ASR-0.6B模型卡 Apache-2.0|作为后续高资源、多语/方言研究对照；不进≤300MB/≤500MB首期默认路线|

### 官方证据链接（查询日2026-12-24）
- sherpa-onnx：https://k2-fsa.github.io/sherpa/onnx/ ；https://k2-fsa.github.io/sherpa/onnx/c-api/html/online_asr.html ；https://github.com/k2-fsa/sherpa-onnx/blob/master/LICENSE
- Zipformer模型与文件：https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-transducer/zipformer-transducer-models.html ；https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/tree/main ；https://huggingface.co/pfluo/k2fsa-zipformer-chinese-english-mixed
- SenseVoice源码/基座/条款/独立 GGUF：https://github.com/QwenAudio/SenseVoice ；https://huggingface.co/FunAudioLLM/SenseVoiceSmall ；https://raw.githubusercontent.com/modelscope/FunASR/main/MODEL_LICENSE ；https://huggingface.co/FunAudioLLM/SenseVoiceSmall-GGUF
- 当前 Octop 转换资产精确版本：https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/blob/2365baeacb507f821a0c8120fcee3d484dba7a07/README.md （只说明上游模型转换，无许可声明）。
- FunASR/Paraformer：https://github.com/modelscope/FunASR ；https://huggingface.co/funasr/paraformer-zh-streaming/tree/apache-2.0-20260804 ；https://huggingface.co/funasr/paraformer-zh-streaming/blob/847afc0e3dace0ef8c61b6288afa08439922facc/README.md
- Whisper：https://github.com/openai/whisper#license ；https://github.com/ggml-org/whisper.cpp ；https://huggingface.co/ggerganov/whisper.cpp
- Vosk：https://github.com/alphacep/vosk-api ；https://github.com/alphacep/vosk-api/blob/master/src/vosk_api.h ；https://alphacephei.com/vosk/models
- Qwen3-ASR：https://github.com/QwenLM/Qwen3-ASR ；https://huggingface.co/Qwen/Qwen3-ASR-0.6B/tree/main ；https://github.com/QwenLM/Qwen3-ASR/blob/main/examples/example_qwen3_asr_vllm_streaming.py ；https://docs.vllm.ai/en/latest/getting_started/installation/cpu/

## 本机与既有工程
Windows 11 x64 10.0.26300；Intel Core 5 220H，12核16线程，物理内存31.73GiB，Intel Graphics（报告2GiB，非独显保证），D盘可用262.74GiB；读于本次调查。CPU首测，无需GPU/NPU依赖。
Octop Octop 原本地工程 HEAD 8262c6bbcb6e79a5c422e540edbfc9d354cc01c2；工作区已有未提交改动，本次全部不动。
- desktop/src/mouse_agent.go：接收完整WAV后开启 backgroundAction，走本地HTTP或 SenseVoice worker；文本经命令匹配再路由到对话/输入。真实当前流程未提供逐帧首字。
- desktop/native/sensevoice_worker.py：16kHz PCM16 单声道，persistent sherpa_onnx OfflineRecognizer.from_sense_voice，2线程，auto language/use_itn，完整波形 decode，ASCII-safe JSON；不是在线识别。
- desktop/src/mouse_offline.go：固定2365bae revision model.int8.onnx 239233841B + tokens.txt 315894B，已有长度与SHA256校验、缓存、worker准备/超时/Unicode保护。desktop/src/mouse_runtime_repair.go 已有缺失文件修复路径；desktop/DEMO.md 描述捆绑 sherpa-onnx 2.0.1 CPU 以及模型首用下载。实际鼠标、识别质量和商业权重许可未验证。
- 原 DSH 候选工程目录 当前仅 docs 目录（图片/说明），未找到可明确归属的独立 DSH-MaoHao 源码。Octop注释注明采用 DSH 固定 INT8 权重，不能把这等同 DSH执行路径已审查。后续需确认其准确源码仓路径/版本，而不是操作或改动其他项目。

## 下一阶段统一同机基准（仅设计，未执行）
1. 冻结每条 runtime release/commit、模型文件路径+SHA256+许可、实际运行时依赖、CPU线程（2/4/8）及电源模式。独立 D盘实验目录，保留现有Octop缓存，不改系统驱动；仅使用已有获准语料/官方公开且许可允许评测的语料，独立网络隔离测试，不关闭用户网络。
2. 固定16kHz 单声道 PCM16 输入，同一原始录音和真值、确定性清单SHA，实时按20ms分帧。拟至少200条独立普通话安静听写，100条各噪声/方言分层，100条命令与100负样本，另中英混合层；按说话人隔离调参与盲测，语料来源与再分发授权另审。
3. 统一时间戳：语音起点、首个稳定 partial（记录之后有无改写）、松键、最终稳定文本、命令确认/输出；分别统计首字、松键到final及完整命令完成P50/P95/P99，报告失败/超时，不丢样本。区分真实流式与分段重译；若无partial能力标不适用/目标不达。
4. CER=(替换+删除+插入)/真值字符数；冻结规范化（空白、标点、大小写、简繁/数字规则），保留原文本；中英混合同时记录WER及指令意图正确率、误触发率、漏触发率、不确定拒绝率。命令命中不能替代识别质量。禁用实际系统指令，仅记录意图结果。
5. 冷启动、模型加载、热态首句及持续循环分别记录；CPU时间、RTF、峰值进程树working set/commit（含子进程）、模型体积与完整安装/缓存占用单列。三次重复，记录所有错误，24小时稳定性/断网/损坏缓存/恢复在隔离环境验证；不虚构成功。
6. 首期目标：首个稳定partial P95≤300ms、松键到final P95≤500ms；命令≥98%，安静普通话CER≤5%，模型默认≤300MB、进程树峰值内存尽量≤500MB。均为待验证门槛，不是当前表现；任何缺失维度或许可未确认不能标验收通过。
7. 交付：同版本复现说明、语料清单与许可清单、原始CSV、统计及分层误差、性能曲线/失败清单；依据结果选1个默认+1个回退。D02独立SDK与Octop/DSH适配后续依真实测量决策，不提前更换部署。

**验收状态：选型调查和基准方法已形成，许可证待完整资产清单审查，DSH独立源码定位和所有模型实际同机测量仍待做。**

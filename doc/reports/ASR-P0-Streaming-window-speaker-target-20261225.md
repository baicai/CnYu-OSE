# P0 流式首字结构约束与主说话人候选（2026-12-25）

## 已安装模型与 SDK 真实只读核验

本机 Sherpa-ONNX 2.0.1。已有中英 Zipformer 公开模型精确 revision `98590b7ed6443e77b714204da2757d75e1a642f4`。直接解析本地 ONNX ModelProto metadata（只读、跳过大图，不启动模型）：181895032B INT8 encoder SHA256 对应既有原 manifest `8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b`，实物 `model_type=zipformer, version=1, T=39, decode_chunk_len=32`；13876452B 是原 FP32 decoder，实际 `context_size=2,vocab_size=6254`；原 INT8 joiner 保持，不改模型。官方 [确切2.0.1 encoder实现](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-zipformer-transducer-model.cc) 读取图元数据， [对应模型声明](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-zipformer-transducer-model.h) 使用T/stride；[相同SDK recognizer实现](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-recognizer-transducer-impl.h) 在当前已处理特征帧数加模型块长度小于已准备特征帧数时才解码。官方10ms特征帧量级，首次窗口39帧、至少约400ms特征时域输入，随后32帧约320ms步进；真正可输出时刻还受特征窗口/帧边界、实际发音、CPU、解码、IPC、UI及稳定前缀条件影响，**不声称400ms绝对实验下界**。

已安装真实 Python `inspect.signature(OnlineRecognizer.from_transducer)` 有num_threads、端点、greedy_search、max_active_paths等参数，无自由改T/decode_chunk_len的参数；原代码实际2线程、greedy_search、20ms馈入PCM、原模型的 `is_ready` 与decode。原暖双遍四公开短句首稳定461.5–1142.7ms，无法仅缩短20ms传输块或加线程保证300ms；不把非稳定partial改名为稳定首字、不加静音/抢提交、不篡改图meta、解码束宽、端点或模型。线程/IPC调度可能影响额外开销，但本轮没有可证的合法单项能解决模型窗口量级；保原模型/准确性与事件合同，不执行重复对照。将来若评估更小真实模型窗口，需官方已导出/训练支持更小步长的权重与同分母真实稳定首字、准确率、资源、取消/唯一final验收，不以修改图元数据代替。

## 真正同时重叠样本：官方标注预选（未下载音频）

原来源仍为 [AISHELL-4 SLR111](https://www.openslr.org/111/)，按原 CC BY-SA4.0，不按HF仓库的代码许可证降低要求。发布者 [官方固定c059452 test集合](https://huggingface.co/datasets/AISHELL/AISHELL-4/tree/c059452/test) 同名 FLAC/TextGrid。对 test/wav 最小四文件的原公开TextGrid元数据（只读，不输出文字）检索：完整中国语句、至少0.5s交叠、无额外有字语段、两个说话人同录音；前120s没有符合全部条件的候选。后续全时间范围检索发现 `S_R004S01C01`（TextGrid SHA `0cad5eb74526f99cc72e330f83cd59115298c2cadc60eaa71e3102d6d62ec51f`）最早严格双语段：

- 匿名标注目标 ordinal0：504.04911726966134–506.2487 秒，9个汉字；干扰 ordinal2：503.58391–504.76501089539875秒，3个汉字；重叠约0.71589s。
- 目标同录音的非重叠完整独立参考30.62762–44.20657秒（13.57895秒，57个汉字）；没有截取实际音频、提取声纹、推断任何真人身份。此处ordinal仅录音内的人工匿名标注；它不等于真正用户或身份认证主体。参考及测试相离，禁用测试片段自注册。按标注预选目标0仅为研究任务定义，不以更响、更先说话或识别效果选人。
- 原HF该8通道完整FLAC 239206836B，测试时间约504秒；早前真实范围下载仅足够前约30秒。直取整个晚段前缀预计超20MB研究预算，无法保证随机范围完整解码；因此只保标注证据与下一验证设计，无新增音频下载、无混音、无私采、不猜模型/分离准确性。

## 现成可用模块边界（安装态核证，不是已实测）

本机2.0.1实际暴露 `OfflineSpeakerDiarization.process`、`SpeakerEmbeddingExtractor.create_stream/compute/is_ready`、`OnlineSpeechDenoiser.run/flush/reset/frame_shift_in_samples/sample_rate`，以及 `OfflineSpeechDenoiserVoxLockModelConfig.enroll_model/chunk_model/voice_sample/validate`；已知本项目D模型根只有Silero-VAD与既有ASR研究权重，未发现装好的这些候选权重，不新下载。

1. [Sherpa speaker diarization](https://k2-fsa.github.io/sherpa/onnx/speaker-diarization/index.html) 的分割+embedding+聚类只回答谁何时说话；嵌入/目标匹配可做相似度/保守门禁，不等于过滤另一个同时说话人的声音，更不是身份证明。
2. [ModelScope 3D-Speaker](https://github.com/modelscope/3D-Speaker) / ERes2Net可作为成熟中文embedding/diarization候选；须分别核对应发布权重、成本与许可，不能从API存在推断效果。
3. [Sherpa VoxLock官方文档](https://k2-fsa.github.io/sherpa/onnx/speech-enhancement/voxlock.html) 明确是目标声音隔离、支持独立显式参考语音；发布者 [VoxLock 1.2 ONNX模型](https://github.com/arbazsiddiqui/voxlock/releases/tag/sherpa-onnx-models-v2) 有成对enroll/chunk模型，Sherpa文档标注Apache-2.0，具体权重字节、对应许可证与部署资源仍待候选核验。官方3s以上参考、固定16kHz、512 FFT窗/128 hop、100帧模型块（约800ms量级，不等价实测实时延迟），可能影响现首字目标。原SDK实际暴露voice_sample config，在线对象无显式set_voice_sample Python方法；若缺参考/短或不可读，官方有自动从输入收集或最大音量参考的回退，因此产品必须在调用前严格校验由用户明确选择的独立参考，失败后禁用目标模式、保守提示，不静默以最先/最响声音冒充用户。未取得权重，不能声称目前能隔离主说话人或符合延迟目标。
4. GTCRN/DPDFNet等普通环境降噪与目标声纹/分离是独立控制，不以普通降噪或通用音乐source separation当话者隔离。保默认语音输入及原隐私边界，不默认为用户登记声纹，不存/外发生物特征，不认识真实身份；显式选择的研究参考仅本地，取消/撤销即清会话参考。

下一步在可依法取得、严格小量原始重叠录音和已验证候选权重时才实际测：同原录音一个单通道、显式不相交参考、原ASR基线 vs 环境增强 vs 目标模式，目标9字符、干扰3字符、同时重叠0.716s按录音标签验收；报告目标CER及干扰字符/插入、漏保留语段、错误接受/拒绝、VAD重叠/非重叠、原率输出连续性和缓冲/总时延。没有干净的独立目标PCM真值时不可计算严格SI-SDR，不能拿静音/响度判断分离；短单样本只证明可行，不是准确率结论。保持原45s冷会议/短句暖模型合同和默认设置，不新装模型、不修改产品。

## 后续现存模型核证（2026-12-26，未推理）
- 当前原 Sherpa 2.0.1 实际暴露 SpeakerEmbeddingExtractor 的 create_stream/is_ready/compute 和 SpeakerEmbeddingManager 的 verify/search，以及 OfflineSpeakerDiarization，但D:/models现存OSE权重中没有已核验的独立speaker embedding或diarization分割权重。现有VoxLock 1.1.1仍只作目标隔离研究，12/25自然重叠实际目标CER5/9→9/9且计算RTF≈4.89（[原结果](ASR-P0-Natural-overlap-voxlock-20261225.md)），不重复。
- 用户允许AITalk仅作线索，旧项目存量四份 ERes2Net-large 同名ONNX均116,058,710B、SHA256 b3b9c364c05631bb075ba41a8e7ccd2276f7f0813a1280246acbb7370a566129。只读解析ModelProto metadata可见framework=3d-speaker、language=Chinese、sample_rate=16000、output_dim=512、normalize_samples=1、feature_normalize_type=global-mean、ModelScope来源标注；并不核实真实来源。核对[Sherpa官方发布](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models) asset 766771759及[当前HF 7829固定revision](https://huggingface.co/csukuangfj/speaker-embedding-models/blob/7829dca2f727a909e19d85983779c16db91a8f98/3dspeaker_speech_eres2net_large_sv_zh-cn_3dspeaker_16k.onnx)，官方116,058,711B、SHA256 5d2456a101e8d9e785027c8af5ece72ccdef0bd8c1946388cb4391a6b62b2a2a；[2024官方固定revision 0743](https://huggingface.co/csukuangfj/speaker-embedding-models/blob/0743f301363dec56491a490f6d6cbc9d67f9a3bf/3dspeaker_speech_eres2net_large_sv_zh-cn_3dspeaker_16k.onnx)及8be2a75c9ed7a590538b268e46fbb65e1aa9d208 同大小但SHA256 19547e85b6c14ec44b8add4e7cb9ce353c7e995d4f1c9ffd408176ac3a2d6895，均不匹配。不能将本地旧权重冒称官方确切发行；不加载、不复制、不修补、不另下载大模型。
- 因无已核验、适用于旧VoxLock之外的稳定speaker验证/diarization权重，本轮没有执行模型/声纹提取，不宣称目标、非目标、重叠、未知拒绝准确率。下一轮仅在可取得官方确切轻量权重且许可及资源范围明确后，按原冻结公开匿名参考和不同测试片段、固定阈值及同分母错误接受/拒绝来真实验收；embedding身份匹配不是身份认证或重叠隔离，未知/重叠不能凭目标相似度静默保留或丢弃真实语音。原客户录音、用户声纹、正式录音默认均不接触或修改。

# OSE P0 统一应用引擎薄契约（2026-12-25，阶段证据）

## 实际进展

原正式项目要求统一 SDK（Tasks TSK100 / P1-10.01，父 TSK99）；按最新应用引擎目标将这个独立切片提前推进。框架选择与接口证据亦关联原 TSK72（P0-01.01）。实际新增 source/engine/session.py 只做跨成熟引擎的事件状态：16k mono PCM16 输入，单模型默认；明确研究配置方可启用流式第一遍和整段第二遍。请求 ID、递增序号、partial（不可提交）、draft（不可提交）、final（唯一可提交）、cancelled/error（不可提交）。回调模式 draft 一次立即可见再等待第二遍；不把第二遍输出标为必然更准。取消中晚到 final 被抑制、无默认云回退，无指令执行。

六条状态单测实际 exit 0：普通双遍的事件替代与唯一终态，单模型与帧边界，第二遍异常，提前取消/空输入，第二遍失败下 early draft 不重复，正在第二遍时取消导致晚到结果不再提交。AST 检查通过。这些使用不处理的 opaque byte 假接口测试状态，不是新音频，也不是实际模型推理成功。真实设备按键、自然无声、VAD、主说话人及语义校正尚未验收。

## 已证实的成熟能力与优先集成

- 已装 sherpa-onnx 2.0.1 实际导入成功。OnlineRecognizer.from_transducer 接口有 enable_endpoint_detection、三类 endpoint 阈值、decoding_method、max_active_paths、hotwords_file、hotwords_score；create_stream(hotwords)、is_endpoint/reset/decode_stream/get_result/is_ready 实际存在；VoiceActivityDetector、VadModelConfig、SileroVadModelConfig 类存在，但未验证匹配 VAD 权重，不能说降噪或端点已测。旧真实 Zipformer worker 采用 greedy_search/endpoint disabled，仅显式 finish。
- 原真实 FunASR-ONNX 0.4.13 resident worker 支持 WAV Base64 + requestId 的终态。Octop 原源码只读检查 desktop/src/mouse_offline.go 已使用 wavBase64，desktop/src/mouse_bridge.go 有现有音频入口；本轮不改原应用。两者实际 worker 保留，在统一事件契约下适配。
- 有可直接吸收的 [Sherpa Android 双遍](https://k2-fsa.github.io/sherpa/onnx/android/apk-2pass-cn.html) 和 [Flutter VAD/ASR](https://github.com/k2-fsa/sherpa-onnx/blob/master/flutter-examples/vad-non-streaming-asr-from-file/README.md)，[FunASR 2pass 协议](https://github.com/modelscope/FunASR/blob/main/runtime/docs/websocket_protocol.md)、[C++ API](https://github.com/modelscope/FunASR/blob/main/runtime/onnxruntime/include/funasrruntime.h) 已有分段、流式/离线终态、热词、标点等布局。当现成兼容库/管线可运行时直接集成，应用层保薄接口、生命周期、模型与策略选择，不重建推理运行时/端点检测。未下载或安装新模型。

## 真实运行边界

首次四样本联合研究尝试，起始可用 RAM 6.18GiB（机器上其他并行研发影响），已存在的 FunASR 常驻 worker 在45秒 ready deadline 超时；未开启 Zipformer、没有收到任何新音频推理结果，无新准确率/时延结论。原 worker helper 终止，随后核本研究相关 process PID 数为0。一次后续单模型尝试前系统短时报告8.10GiB，脚本实际启动门槛测得7.87GiB，故在载入任何模型前保护退出。两轮均未创建测量文件、未处理4样本，不能称联合或单模型新引擎实测通过。不将 ready timeout 推断成内存泄漏或模型准确率原因。

现研究运行脚本已默认单引擎 stream；refiner 为独立单模型顺序测试，dual 必须显式选且初始门槛9GiB。单模型初始门槛8GiB、间隔5秒再检、运行期最低6GiB（两模型启动间另保余量），超阈停止。不因检查结果边缘而重试或降门槛。当前全部相关 worker 已回收。

## 下一可复现验证

待8GiB以上稳定，执行以下同一条正式脚本，先 stream 单模型，再在资源恢复后独立 refiner，不并发。原 D 盘已核公开样本与各自模型路径用现有资产，脚本核原哈希，选择固定每组首次两个共4样本，保存输出至 D:\code\CNYU-OSE\data\workspace 的专属忽略目录。双遍有充分RAM才显式 dual，真实记录当前输入开始到 partial、计划结尾到 draft/final、同分母CER/MER及修正是否改善；未验证的自然无声不合成替代。实际硬件仍另验。

- dot-source source/tools/Use-OSEStorage.ps1；python -B source/engine/test_session.py（6/6）
- python -B source/engine/verify_local_engine.py <existing-samples-root> <existing-native-root> <D-workspace-evidence.json> stream
- 同一指定资产、独立输出路径，模式 refiner；有余量再 dual。不要把预生成或样本路径外的数据送模型。
- 精确 next: 实证单模型统一事件、再决定是否能安全复用成熟双遍，随后单独端点/热词 A/B；不新增未经测试的模型或使用私人音频。

无产品代码写入、无微信调用、无外部模型请求、无新音频/权重文件。原工程保持独立。参见 [微信启发](ASR-P0-WeChat-reference-20261225.md) 与 [应用引擎规划](../APPLICATION_ENGINE_PLAN.md)。

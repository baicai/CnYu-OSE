# OSE 应用引擎目标与集成路线（2026-12-25）

Neal 确认的最新目标：不是集成微信，也不是自行从零训练 ASR 模型。利用一个或多个成熟模型/现成引擎组件，做一套可复用的离线应用引擎，随后供 PC 客户端、手机 APP、耳机、眼镜等端侧按硬件能力裁剪。微信观感提供需求启发，并不证明其现网内部技术。此前六条以上同机模型比较是阶段证据，不是最终应用选型。AITalk 仅早期练手，无可验收 Demo。

## 先复用，再补应用层

| 能力层 | 现有资源与直接复用策略 | 本项目职责 / 优先级 |
|---|---|---|
| 输入、前处理 | 现有 Octop 音频输入接口和 16k 单声道 PCM/WAV；Sherpa-ONNX 支持独立 VAD API，是否已有适配权重、Windows 音频前处理与回声消除资源仍须核实。成熟增益、降噪、AEC 等项目满足即集成，不重写 DSP。 | 统一采样/格式、设备与时间事件；自然听写端点与物理松键分离；P0 现有音频协议，P1 前处理/VAD 真机与许可样本验收。 |
| 流式首遍 | 已装 Sherpa-ONNX 2.0.1 + 已验证 Zipformer。实际 introspection 支持 from_transducer 的端点参数、decoding_method、hotwords_file/score，create_stream(hotwords)、is_endpoint/reset；旧测试 greedy_search 且 endpoint disabled。 | 直接使用成熟流式状态和端点、热词接口，应用层协调 partial、稳定前缀及唯一终态；P0 一致事件，下一切片端点/热词实测。不开未验证权重。 |
| 整句识别 | 已验证常驻 native FunASR-ONNX Paraformer（真实 callback final；原适配器支持 Octop JSONL wavBase64/requestId）。原 Sherpa Paraformer、SenseVoice、Whisper、Vosk 仍保留各自实测边界。 | P0 可选择单 模型默认与明确双模型研究策略。流式 draft 不是终态，整句输出只有在明确策略下可作为 final，且未必更准确。错误/取消/超时绝不提交。 |
| 上下文、行业词、记忆 | 优先复用 Sherpa 热词 context biasing、成熟词典/语法/语言模型及 FunASR 已支持能力，不从零开发识别模型。现有版本接口存在不是效果证据。 | P1 先固定公开词表 A/B；上下文校正保原始模型候选、逐次明确作用域；词记忆可关闭、更新/撤销，非默认自动跨应用学习。不得把猜测插入指令。 |
| 方言与语种 | 按公开成熟模型的准确可用性选用，已验证混语不能代表全部方言。 | P1 同分母真实方言/混语小样本、明确自动语种 vs 显式选择及失败边界。 |
| 主说话人、语音增强 | 区分 VAD（是否存在讲话）、分离（多人分轨）、说话人验证（特定主讲者身份）及降噪（信噪改善）；先查成熟独立模型/SDK的资源和准确率。 | P1 可插拔，不默认采集/保存或重识别声纹；需要目标人身份或监督时明确授权。不能仅用声能或 VAD 推断身份。只有核验真实误拒/误接及噪声后才能启用。 |
| 宿主 SDK | 优先现有跨端 Sherpa SDK（公开 C API、多种语言与 ONNX 部署），原 Octop IPC 适配；FunASR 工具链可作为第二遍模型候选，不能把 Python 环境直接推给所有设备。 | P0 薄的 session/input/events 与超时/取消，不造模型 runtime 或自建流式协议栈；P2 PC/APP/端侧桥接、资源预算、发布包装。 |

## P0 实际小切片
同一明确 16k PCM 输入、请求 ID、有序 partial → 结束 draft → 选配整句 final；单模型默认，选配 Zipformer+FunASR 只用于当前研究。复用原已验证两个 worker，应用代码仅协调，不引入新的模型推理平台。每条 final 唯一且有来源，partial/draft 不承诺执行，取消、超时、旧响应失败禁止提交。一个请求内明确模型和作用域；跨请求不保留未经授权的语音/声纹。模型资源、D 盘路径及版本约束沿用现有规范。当前只做内部真公开样本，不对接产品命令或真实硬件。

## 按硬件条件裁剪
- 低算力端侧：优先单流式轻量模型、必要的本地前处理和固定词表；内存/功耗不满足就裁剪，不强制常驻双模型或全功能。
- PC / 算力足够的移动端：可评估预热第二遍、可选领域词和上下文校正；必须独立测准确率变化、首稳定字、尾部时延、资源/断网/取消，只有收益证据才开启。
- 耳机、眼镜：区分设备端实际算力、连手机作为宿主以及纯离线端能力；优先复用成熟设备 SDK，不假设设备支持完整 ONNX 或麦克风并发。

验收目标沿用原正式计划：真实物理松键可见最终结果 P95 ≤500ms、流式稳定首字 P95 ≤300ms、无副作用命令成功率≥98%；普通话/方言/噪声/真实多人语料分层，24h 稳定性需实际完成。已有公开小样本不是硬件验收。若现成项目覆盖一个模块或多模块，直接吸收兼容功能；只在跨模型协调、宿主事件、明确业务策略缺少时增量实现。现有公开 [Sherpa C API](https://k2-fsa.github.io/sherpa/onnx/c-api/html/c-api_8h.html)、[Sherpa hotwords](https://k2-fsa.github.io/sherpa/onnx/hotwords/) 与 [FunASR 官方项目](https://github.com/modelscope/FunASR) 是后续工程入口；此次不新装/下载，不声称未验证 pipeline 已能运行。

### 可直接评估的现成双遍和跨端实现（官方资料，2026-12-25）
- 首选 Sherpa-ONNX 官方 [Android 目录](https://github.com/k2-fsa/sherpa-onnx/blob/master/android/README.md) 已列 SherpaOnnx2Pass；其 [双遍 APK 设计说明](https://k2-fsa.github.io/sherpa/onnx/android/apk-2pass-cn.html) 明确采用流式首遍、端点后非流式第二遍。应复用成熟实现而非自写解码/端点/模型管线。官方 [Flutter VAD+非流式 ASR 示例](https://github.com/k2-fsa/sherpa-onnx/blob/master/flutter-examples/vad-non-streaming-asr-from-file/README.md) 覆盖 PC 与移动端，但示例使用指定资产，当前不能因此宣称已集成实测。
- FunASR 官方 [2pass 协议](https://github.com/modelscope/FunASR/blob/main/runtime/docs/websocket_protocol.md) 有 online/2pass-online/2pass-offline、端点、热词和时间戳；[ONNX Runtime C++ 接口](https://github.com/modelscope/FunASR/blob/main/runtime/onnxruntime/include/funasrruntime.h) 直接支持 FunTpassInit/OnlineInit/InferBuffer，并提供 FSMN-VAD、标点及热词 embedding。适合以成熟本地库或经审查的本机管线替换临时研究协调；官方服务端样例不等于本机低资源端能力，也不要求为 OSE 新建服务。
- Sherpa 官方 [项目功能清单](https://github.com/k2-fsa/sherpa-onnx) 还列出增强/分离、VAD、speaker identification/verification/diarization、语种、KWS、多架构。所有独立能力和具体权重须分别核现有设备、许可和效果，不能把 API 存在冒称已通过。

实际首个四公开样本共同事件研究：Sherpa现成流式SDK的端点检测只观察、不自行截断，实际未报告自然endpoint；显式结束暂保。独立串行FunASR整句候选在一条混语样本减少4个错误，其余三条无改善。下一步是资源允许的真实双阶段适配与自然静音端点、热词对照，不修改模型/默认配置、不把独立结果当双遍验收。真实结果见 [ASR-P0-COMMON-ENGINE-20261225](reports/ASR-P0-COMMON-ENGINE-20261225.md)。

### 成熟VAD实际阶段（2026-12-25）
真实Silero v5.0独立SDK原始20条研究：23段、4流中，其中1自然尾候选，另3后有新段；19段需显式flush，20次统一session 0可提交。VAD定位为语音活动/停顿和分段提示的非提交观测源；将来live接入沿已有SpeechSession输入边界，段末可提醒或供后续校正，但不得替代显式finish或由VAD输出假文字/触发执行。先用自然多段标注语料、真实噪声与设备计时验误切/边界延迟，再决定任何自动策略；不把本机独立VAD算作最终ASR或整套应用已验。

- 2026-12-25：可选 Silero VAD 已接统一 SpeechSession，默认关闭；仅活动/段落采样时钟事件，不触发最终提交、不重置 ASR，明确错误和取消释放。真实五段原公开 PCM 有/无 VAD，partial/final 5/5 原文完全相同；自然分段3、finish flush4，原误差1/40及5/18未变。下一阶段在实际硬件场景验证，不能将 VAD 分段当作用户的最终输入。

### 真实环境策略优先级（2026-12-25新增实证）
固定AISHELL-4真实远场会议20.19s对照：五位说话人非重叠轮换，Zipformer33/54，原生FunASR12/54；Silero活动漏约3/15.495秒。先用同分母自然语音验证成熟模块的流式文本、最终校正和VAD短话段完整性，再考虑降低漏检/噪声；主说话人识别是独立的人声目标任务，需要明确目标/自然重叠及干扰标注，不能把多说话人顺序转写当选择主讲人。保持现默认及原研究白名单；独立两模型结果不等价已验证双遍。[阶段报告](reports/ASR-P0-Natural-meeting-20261225.md)。

### 真实双遍单会话已做（2026-12-25）
同自然原PCM实际partial→draft→整句替换唯一final，draft CER61.11%→final22.22%，首稳定778ms、冷序列finish→final7秒，暂不满足交互目标。保持单模型默认、既有研究白名单，下一步以真实预热refiner和限定场景策略的端到端代价为准，不能把独立输出模型排名或快速非提交draft当最终效果。[实证](reports/ASR-P0-Natural-meeting-two-pass-20261225.md)。

### 原白名单短语音预热双遍真实验证（2026-12-25）
两个现有研究模型提前加载并同时常驻后，同4条公开短音频SDK finish→唯一final 254–424ms，首稳定461–1143ms；中文CER未变、混语MER8/30降4/30、异常控制无提交。只对这四条短录音证明预热路径有效，不泛化自然远场会议/硬件，也不将全量整句替换称融合；量产须评估常驻占用、目标设备可用性和真实多场景时延。产品默认不变，原resident许可白名单不变。[报告](reports/ASR-P0-Warm-two-pass-20261225.md)。

### 首稳定结构约束、目标说话人路线（只读实证）
原官方Zipformer图T39/推进32、Sherpa2.0.1同tag解码门槛印证约400ms首次特征窗，不把20ms输送块当模型解码块或篡改权重；首稳定300ms如需达到须评估官方支持小窗口权重及同分母准确性，未做重复配置试跑。候选目标提取VoxLock（现安装SDK配置存在、无候选权重、3s显式参考门禁），普通增强/diarization/声纹分开；已预选原AISHELL4合法自然重叠0.716s及独立参考标注，尚无对应PCM下载。下一轮先实际合法小样本与成熟已核权重，不将SDK接口、匿名标注准备当分离效果或硬件验收。[证据](reports/ASR-P0-Streaming-window-speaker-target-20261225.md)。

### 160ms streaming release and target-speaker compatibility
Official X-ASR bilingual 160ms INT8 (134,370,008 bytes no punctuation) is the next bounded same-clip experiment, not an established 300ms result. Installed 2.0.1 supports the X-ASR API but exact model execution awaits verification. VoxLock must use the official 1.1.1 compatible 79,084,924-byte pair, not 1.2; natural overlap acquisition remains blocked by 20MB evidence bounds. No download or default change. [Report](reports/ASR-P0-160ms-streaming-and-speaker-release-20261225.md).

Official X-ASR 160ms verified actual four short clips: T29/stride16, all first stable 690-1356ms (all slower than prior), Mandarin CER 3/27 vs 0/27, mixed MER 5/30 vs 8/30. Preserve current default; smaller export stride does not equal faster stable first token. [Real test](reports/ASR-P0-X-ASR-160ms-real-comparison-20261225.md).

### Real simultaneous overlap and target isolation: no default promotion
Bounded actual source Range/FLAC frame CRC and exact sample offset now yields genuine 0.716s simultaneous labeled Mandarin with independent target reference under 3.48MB transfer. Compatible VoxLock 1.1.1 real output length matched but target ASR worsened 5/9 → 9/9 (empty), and isolation RTF approximately 4.89; do not count vanished interfering words as success. No compulsory isolation or new default; further separate opt-in research needs enrollment fidelity and multiple natural cases. [Evidence](reports/ASR-P0-Natural-overlap-voxlock-20261225.md).

### Environment enhancement real streaming test
Exact DPDFNet baseline online CPU 20.19s natural far-field sample: integrated raw 33/54 vs enhanced 38/54 CER, first stable 755→757ms, enhancement RTF ~0.117 but recognition deteriorates. No compulsory noise filter/default, no calibrated noise label. [Real evidence](reports/ASR-P0-Natural-meeting-DPDFNet-20261225.md).

### Hotword/context research gate
Existing Sherpa2.0.1 per-stream context works with modified beam search, not greedy; old model Chinese token coverage 8/8, no BPE file; existing FunASR ordinary small lacks contextual embedding graph. Frozen ASCEND paper topic lexicon has 1 Chinese positive, 6 negatives (107 MER units). RAM actual 5.985-6.038GB, no inference; narrow same-decoder test only when safe, no production default or private context memory. [Report](reports/ASR-P0-Hotword-context-availability-20261225.md).

### Dialect independent real-speech gate
Existing exact SenseVoice provides yue input language; Mandarin/ASCEND mixed labels not dialect evidence. HKCanCor actual CC BY4 monologue independently verified complete MP3 framing/decode (58.514s, not estimated 58.833s), all three contiguous segments compared as a single full-recording score, no segment-level aligned truth. Auto83/181 MER versus explicit yue80/181; both >44% error, so no default or language-auto-routing change from this single independent sample. A second independent corpus FLEURS Cantonese CC BY4 extraction supplied one exact short 7.26s human read-speech sample; auto and explicit yue both 9/25 CER/MER=36%. No default change; broader genuinely independent short samples are needed before recommending language routing, not repeated fixed-source tests. Exact installed Whisper tiny metadata has 99 languages and no yue; official 117203117B WeNet Yue CTC INT8 release has published SHA and existing SDK CPU interface, selected as next bounded research candidate (weights not acquired, no routing change). [Report](reports/ASR-P0-Cantonese-language-evaluation-20261225.md).

### Mature-product reuse gate (Neal 2026-12-25 23:41)
Actual pinned CapsWriter pure engine (MIT) with the previously measured small Paraformer ONNX, not its default large model, completed 4/4 of the original same-hash fixtures. Same edit counts (Mandarin 0/29, mixed 2/18), final only on explicit finish, no actual timestamps emitted; no new runtime/hotkeys/models. Handy current 0.10.3 migrated to transcribe-cpp GGUF; independent transcribe-rs SenseVoice ONNX is batch-only and lacks local Rust build prerequisite. speech-core native/Chinese model options useful for mobile but no proven compatible existing STT bundle. Prefer existing mature provider and thin OSE host boundary, no forced runtime migration. [Exact source and evidence](reports/ASR-P0-Mature-engine-reuse-20261226.md).

Next implementation: reuse audited CapsWriter capture callback lifecycle or existing host recorder with an explicitly injected source/sink, bounded PCM queue, request correlation, explicit finish/cancel/no late-frame output, test-window sink first. No whole client/server imports, global shortcut, clipboard mutation or private microphone capture during automated acceptance. Details in the mature reuse report.

### Controlled Windows input (2026-12-26)
The bounded callback boundary and actual controlled Tk replay window now
exist: `source/engine/input_controller.py`, `input_window.py`, and
`source/tools/Start-PublicInputWindow.ps1`. See
[actual application report](reports/ASR-P0-Windows-public-input-window-20261226.md).
Legacy mature capture dependency sounddevice is not installed, and the
research native refiner is hash-restricted to approved public WAVs.
No new microphone or OS injection enabled. Next implementation uses a
compatible proven capture adapter and general-purpose refiner, then actual
hardware user-controlled acceptance without changing model defaults.

### Optional live input adapter (2026-12-26)
D-isolated sounddevice/PortAudio optional runtime and explicit-device
microphone window implemented. Live profile is stream-only by design;
existing public dual replay preserved. Actual device enumeration and idle
window (0 opened streams), injected lifecycle and real public replay passed.
See [report](reports/ASR-P0-Optional-microphone-20261226.md) for exact scope.
Next general-purpose refinement and voluntary real mic/hardware acceptance.

### Optional live whole-sentence correction (2026-12-26)
The mature native FunASR refine worker now has explicit bounded in-memory
session-PCM mode while default frozen fixture mode remains untouched.
Same mic factory validated with a distinct legal public recording, actual
Tk controls and final text. User may choose dual mode; default single pass
unchanged. Timeout/error preserves first-pass final explicitly, user cancel
suppresses output. See [report](reports/ASR-P0-Session-PCM-refinement-20261226.md).
Physical key and voluntary real speech acceptance remain next priorities.

### Explicit final output (2026-12-26)
Shared Windows input window has a final-only explicit Copy button using
standard Tk clipboard API only on user click. Actual public replay with
injected sink and real selection passed, zero system clipboard operations.
See [report](reports/ASR-P0-Final-text-copy-20261226.md). No automatic
paste or focus/hotkey integration; await real voluntary user acceptance.

### 2026-12-26 capture limit: pause, not data loss
Live capture at 45 seconds now closes the SDK stream exactly at the PCM budget and waits for explicit Stop or Cancel, preserving the captured session. Actual Tk + injected capture 23/23 unit tests passed. Physical hardware acceptance remains unverified. [Evidence report](reports/ASR-P0-Capture-limit-20261226.md).

### 2026-12-26 focused-window push-to-talk
Local F8 hold/release is available in the existing microphone window. Startup release cancels, key repeat does not start a second capture, focus loss cancels, and ordinary Start/Stop remains independent. Actual Tk + injected frozen public PCM 26/26 tests passed. Physical mic/hardware acceptance remains pending; no global keys. [Report](reports/ASR-P0-Focused-hold-to-record-20261226.md).

2026-12-26: existing Windows input host now includes a transient recording level meter and missing-input/device failure hints (actual Tk + injected public PCM 28/28 suites). Relative amplitude only, no second capture or recognition policy change. [Result](reports/ASR-P0-Capture-input-level-20261226.md).

2026-12-26: actual original mic factory + Tk F8 software gesture verified native dual models and final copy on two existing public inputs. Capture startup 21.13/8.45s is the highest-priority UX gap (not physical mic/key acceptance); do not equate software-release <500ms with whole press-to-result latency. [Report](reports/ASR-P0-Actual-hold-capture-20261226.md).

2026-12-26: explicit SDK readiness and supervised memory replace the interactive per-gesture fixed sleep. Actual same-public-PCM startup observed 3.37/3.71s (prior 21.13/8.45s). Remaining startup and physical input UX are open; no automatic mic or system resident worker. [Result](reports/ASR-P0-Capture-startup-readiness-20261226.md).

- Windows 实际录入采用显式“准备识别”（仅用户点击后加载模型、不采集麦克风、同一个 session 限时60秒接管）；不采用OS常驻/全局hook。原直接录入不变。实际两条冻结公开音频证据：首次准备 3.39/3.46s，准备后软件动作到注入捕获 0.35ms，首稳定 partial 1.72/.437s 仍未达300ms；未经真实麦克风验收。见 [实际窗口证据](reports/ASR-P0-Explicit-prepared-capture-20261226.md)。

- 2026-12-26后续依据实际首decode420ms确认模型完整窗是结构瓶颈；新候选筛选未找到同时满足原生短初窗、端侧资源、普通话及中英混语的已证可替换权重。见 [固定候选证据](reports/ASR-P0-Causal-low-latency-candidate-screen-20261226.md)；保持原流式+整句方案，独立推进噪声与主讲人等真实录入需求。

### 2026-12-26 explicit final text correction
Existing Windows window supports explicit final-only edit, restore original and copy revised text, preserving the immutable model result and unique final; edits are session-local and never saved. Actual Tk synthetic fixture red/green and 35/35 isolated regression functions pass; final copy/edit button regression rechecked 2/2. No model loaded at RAM 9.79 GiB below 10 GiB gate; no accuracy or physical capture claim. [Report](reports/ASR-P0-Explicit-final-text-edit-20261226.md).

### 2026-12-26 bilingual terminology context
Exact existing X-ASR BPE/Sherpa 2.0.1 actual compatibility: 5000/5000 token IDs matched official SentencePiece, lowercase English unknown and uppercase valid. Three fixed public ASCEND rows, 2 targets/1 negative, actual same-model context A/B 7/43 MER both, 2/2 terms already caught, no extras, 6 unique finals; context no quality gain, slower first stable, no default or private vocabulary storage. [Report](reports/ASR-P0-XASR-bilingual-context-20261226.md).

### 2026-12-27 capture release ownership
Actual Windows Tk and injected PortAudio close red/green: a late source can no longer retire capture ownership at 2s; pending release blocks new Start/Prepare/Copy and successful close, Stop preserves accepted PCM, Cancel discards and releases models, true release permits next capture. 36/36 isolated tests, no actual microphone/model. [Report](reports/ASR-P2-Capture-release-ownership-20261227.md).

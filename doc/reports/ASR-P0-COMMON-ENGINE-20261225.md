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

## 2026-12-25 01:00 CST：首次真实统一事件试验

实际资源恢复：运行前约10.7GiB可用RAM，CPU约9%，D盘约260GiB空余；各运行前按原隔离脚本两次门槛（间隔5秒）实际通过，运行时最低6GiB保护不变，**两个模型分别启动、串行退出**，没有同时占用资源、没有新下载、没有录音/真实设备操作。

- 真实 Sherpa-ONNX 2.0.1 Zipformer stream-endpoint，固定之前每组首两条（普通话2、真实中英混语2），按源PCM 16k mono 20ms进行实际时间流播。SDK enable_endpoint_detection 和 is_endpoint 原功能直接调用，不重新开发端点模型；只观察SDK决策、不自动reset或截断，不决定最终提交。4条每次仅一条final、partial均不可提交；空输入无提交、取消结束worker两个真实控制通过。SDK默认规则在四条裁剪语料中逐块及input_finished后均没有报告endpoint；这不是自然静音/真实自动端点验收通过，保用户显式finish。
- 真实冷启动 ready 5870.56ms；首稳定文本分别1079.04、1080.95、440.34、439.08ms（均非300ms内）；按计划音频末尾到显式final分别1.13、1.28、20.51、1.12ms，不等同真实物理按键松键。普通话27参考字符0错误（0/27），混语30参考单位8错误（8/30，26.67%）；不是新增独立模型准确率样本，只是旧固定素材的统一应用接口实证。
- 退出Zipformer后，独立原生 FunASR-ONNX resident refiner-only 相同四文件、相同参考分母，4/4真实回执。冷ready5273.77ms，暖IPC 39.96–67.10ms，峰值工作集224,514,048B/commit229,724,160B；普通话0/27，混语4/30（13.33%）：其中一条从6/17降2/17，另一条仍2/13。说明整句候选的同分母净机会；并未实际联动成一次双模型session，不能说真实二遍校正或其端到端总时延已验，也不保证每句更准。两个模型均已退出，相关研究worker计数0，最终可用RAM约10.76GiB。
- 复现：原脚本参数增加 stream-endpoint（模式明确，旧 stream 的默认SDK配置不变）；用同一现有已核模型及样本路径、D workspace。机器有余量才实际验证共同dual事件串行后处理和真实endpoint自然静音/热词，应优先复用SDK的官方2pass/VAD/端点组件而非自造算法；当前不靠合成静音掩盖裁剪语料局限、不更换默认、不动Octop/AITalk/DSH。

脱敏实测证据（仅样本指纹/序号、计数、耗时、资源；无音频或转录正文）：
- [Sherpa endpoint + 共同事件](../evidence/common-engine-stream-endpoint-20261225.json) SHA256 dbe9b6686ecff036007a70c0b53bfa917b093335e4529b93a752a9b8dfaf5444。
- [FunASR refiner-only](../evidence/common-engine-refiner-20261225.json) SHA256 c87545e9dff8a73f09cefd21a3088cb21e703ac894c300457fa83d3ece47590d。

### 原语料自然安静段与端点配置（后续约 01:08）

已安装 SDK 2.0.1 的实际 from_transducer 签名确认 endpoint detection 默认关闭，启用后默认 rule1_min_trailing_silence=2.4s、rule2_min_trailing_silence=1.2s、rule3_min_utterance_length=20s。原四个经 SHA 验证的自然录音按20ms PCM RMS 检视，不输出语音或转录、没有生成/填充静音：按16位RMS<300的仅振幅代理，尾部连续安静段分别540、740、60、80ms，最长内部540、740、480、140ms。不能把低振幅当作VAD确认的静音，当前剪裁长度也不足默认有识别内容时1.2s尾端观察。

本轮完成原TSK100三个真实附件及阶段评论读回后，实际可用RAM降到7.69GiB，低于既定单模型8GiB起始门槛。不启动端点阈值试验，不降资源保护，不添加静音或偷偷改变生产端点设置。下次资源允许，可在同一自然录音后做受控SDK rule2较短阈值评估（只研究观察；真实自动端点需另有自然停顿及误切分验证），当前仍是自动端点未验，显式finish保留。

## 原始自然录音端点反例实测（2026-12-25，单模型串行）

- 原 AISHELL-1 13条、ASCEND 7条固定公开 WAV 经原manifest及逐条SHA核验；不补静音、不改原输入。20ms PCM RMS<300仅代理：20条最长尾740ms，未满足SDK正常有识别内容的1.2s尾条件；AISHELL序号6存在内部最长1480ms且尾540ms。固定取AISHELL序号1/2（较长原始自然尾）、6（真实长内部间隔反例）和ASCEND序号0/3（较短尾对照）。同一已核Zipformer模型和已安装Sherpa 2.0.1，单模型独立进程、按原始PCM顺序输入；研究仅以SDK实际 is_endpoint/reset 观察段落，显式 input_finished 后结果单独统计。无模型下载、无个人录音、无物理设备实测。两进程独立退出；起始10.30/10.30和10.19/9.90GiB，最低运行9.93/9.53GiB，未触发8/6GiB资源保护。
- SDK默认rule1=2.4、rule2=1.2、rule3=20s；对照仅rule2缩成研究0.5s。真实流中端点从2增至5；所有事件之后原录音仍存在明显振幅内容（RMS≥300代理，不能证明均为实际语音）。AISHELL长内部间隔反例默认在3940/7780ms分段；0.5s在1700/3300/7140ms，共多1段。两条740/680ms自然尾样本在两配置均无流中endpoint；ASCEND序号0研究阈值多2次分段，分别剩1900/620ms原录音，后续高振幅代理1140/460ms。未观察到足以证明真正自然收尾且无余音的SDK事件。
- 同分母合并完整原句准确率：普通话两配置均1/40 CER=2.50%；混语均5/18 MER=27.78%。研究缩短阈值未改善全句识别，且更多疑似过早切分；不采用0.5s、不自动把任一SDK分段作为用户最终提交。保原显式finish和原SDK默认，不改现有产品。文件按顺序喂入未做真实物理按键或实时声音实验，不把冷ready或处理耗时当松键时延。
- 下一优先：实际独立成熟VAD区分语音与非语音与自然末段，避免继续无证据调ASR端点阈值。官方 [Sherpa Silero VAD](https://k2-fsa.github.io/sherpa/onnx/vad/silero-vad.html) 提供16/8 kHz v5 ONNX约2.22MB；官方 [VAD + ASR 文件示例](https://github.com/k2-fsa/sherpa-onnx/blob/master/python-api-examples/vad-with-non-streaming-asr.py) 复用 VoiceActivityDetector，不自行发明检测器。当前未获取/核哈希该权重，实际匹配及许可仍未证，不进行新下载或宣称VAD已验。
- 可复现脚本 source/engine/verify_natural_endpoint.py；每次按项目 D盘存储预检、原授权公开样本根/现有只读SDK环境，分别显式运行 default、research05，前者进程退出后才启动后者。实测聚合 [default](../evidence/natural-endpoint-default-20261225.json) SHA d3d7db76d82e89d1483b8a8d999a279dce824e36d95c15f788eb811cc1b45231、[research05](../evidence/natural-endpoint-research05-20261225.json) SHA 0a7f4da700e1414912311fcfcf15cd7234e52d2f2951b8d1a1e6f8b6aa03d179。只含数值、公开样本序号/指纹和模型SHA，不含语音、识别/参考文本、私人设备信息。

### 真实 Silero VAD 成熟组件实证（独立于ASR，2026-12-25）

- 官方 [Sherpa VAD 文档](https://k2-fsa.github.io/sherpa/onnx/vad/silero-vad.html) 的 v5 对应 [Silero 上游 v5.0 固定标签 ONNX](https://github.com/snakers4/silero-vad/raw/refs/tags/v5.0/files/silero_vad.onnx)，实际正常HTTPS下载唯一文件2313101B，SHA256 6b99cbfd39246b6706f98ec13c7c50c6b299181f2474fa05cbc8046acc274396。存放 D:\models\CnYu-OSE\silero-vad\v5.0\silero_vad.onnx；[来源记录](../evidence/manifests/silero-vad-v5.0-origin.json) 保原链接/固定标签/大小/实际制品SHA，不把自测SHA当上游签名；未下载其它模型或安装组件、未分发权重或作商用许可保证。
- 实际原始20条同一公开样本经manifest及逐条SHA确认后，现有Sherpa-ONNX 2.0.1 单模型 VoiceActivityDetector，原SDK默认Silero阈值0.5、最短静默0.5s、最短语音0.25s、最长语音20s、512点窗、16k mono、CPU单线程；原SpeechSession的20ms PCM薄适配只输出VAD观察事件（时间/样本点，不含文字），不生成ASR recognition。原始尾不足窗口的真实剩余PCM原样送入SDK，明确flush单列，无补零/生成静音、无真人录音。每条研究session在记录观察后显式cancel关闭，20个session均0可提交事件，VAD不产生最终文字。
- 原始20/20检测到段、共23段，其中4段在自然输入流中可用、19段显式flush才可用。仅AISHELL序号1一条真正自然尾候选：段结束3404ms，流中3936ms可用，余音无RMS≥300代理也无后续段。AISHELL1的ASR默认/0.5秒对照均未自然端点，而成熟VAD捕获了这个独立候选。其余3个流中事件随后有实际新VAD段：AISHELL6为3段（2476、6636ms分段后各有真实恢复语音候选），AISHELL8为2段（3532ms后另有段）；应保留语句完整性，绝不把段落作为最终提交。7条ASCEND混语均单段在flush可用，ASR研究短阈在ASCEND0反而增加2次疑似提前断句。本样本没有人工时序标注，不计算VAD精准率/召回率或声称所有边界正确。
- 4个流中已结束段均在原输入时钟的段末后532ms可用，是SDK实际检测延迟（非物理按键时延）；自然尾仅1/20，不满足自动结句验收。显式flush19段不能作为自然自动端点成功。模型冷ready708.16ms，20条整文件无实时节拍处理的中位52.895ms、最长121.14ms，不能当成用户松键/实时语音交互时延。起始9.07/9.13GiB，运行最低8.92GiB，相关研究进程退出。
- 决策：优先复用成熟Silero做实时语音段/停顿提示和后续整句校正输入边界候选；阈值保持SDK默认研究配置，不改原产品，最终提交仍由显式finish及原文字session完成。下一阶段需要自然多段长语料与真实带背景/多人/口音及人工边界标注，再做误切与端点延迟业务验收；不重复尝试0.5秒ASR自动提交，不将此内部研究当UI或实际硬件验收。
- 复现 source/engine/verify_natural_vad.py，原D盘规范下用现有只读SDK和既有公开样本根，独立D输出目录。实测[脱敏结果](../evidence/natural-vad-silero-v5-20261225.json) canonical LF SHA256 ae473f27d4c714fb7bb7d07560b8fcafd4fab779195c8f13d6fa68a78fd2e757，原运行JSON CRLF SHA256 75ed62ac6a7fceb18e14704d9ab0ca41a578c4e23f162479927b272de9593998。仅数值、公开样本SHA/序号和模型制品摘要，不含音频或识别/参考文字。
- 此前两份自然端点证据的原运行CRLF SHA保留上文，仓库.gitattributes统一LF：default Git字节SHA256 a289f0475f60d1d1863449def5a85cf323374060cb2fbacb42077e6b8adaf6c6；research05 Git字节SHA256 165b1d1bf8ba6dc815a5904e691a47666198ce4ffb5f65ed503ab5de74534a6a。内容完全相同，仅换行规范差异。

### 2026-12-25：统一流式引擎可选 Silero VAD
- 已实现 `SpeechSession(..., vad=SileroVad.from_model(model))`，默认 `vad=None`；硬件调用方可保持关闭。沿用原 Sherpa 流式引擎，原 PCM 不裁剪、不重置 ASR，不改变原显式 finish 唯一 final。VAD 返回 source=vad、phase=activity/segment 的采样时钟元数据，不包含文本、不能提交，不参与 partial/draft/final 的 replaces 链。显式选择的 VAD 出错时终止会话并释放 provider/stream，不假装成功；取消释放两者，未修改生产默认。
- 同款已经验证的 Silero VAD v5.0 本地模型与原 Zipformer 真实 5 个公开录音，原 PCM 20ms 顺序比较关闭/开启（同一常驻 ASR，单个小 VAD；无 FunASR）。普通话 1/40 CER、混语 5/18 MER，两组逐次 partial 和 final 原文完全一致，开启有自然段事件3、显式 flush 段事件4；其中内部停顿样本自然切2段、但 ASR 不重置且仍仅显式结束输出1个 final。5/5 全序列相同，无提前提交，实际取消释放两者；9 个单测通过，覆盖原有双通道/错误/取消和 VAD 非提交/显式 finish/refiner callback 序列。启动 RAM 10.16/10.00 GiB、最低9.74 GiB，进程退出。
- 原音频未修改、无新增音频/模型，结果仅脱敏统计与时间；证据 `doc/evidence/optional-vad-stream-20261225.json`，文件输入加速处理非真实按键延迟。不宣称语音端点识别准确率/已集成物理按键/人工验收；后续真实硬件/噪声/多说话者标注需另验。

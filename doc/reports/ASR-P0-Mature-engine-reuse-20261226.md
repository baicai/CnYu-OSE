# OSE 复用成熟产品与引擎：源码审计和真实最小验证（2026-12-26）

依据12月25日23:41 Neal确认的“优先复用成熟完整产品/引擎、OSE尽量薄”方向；以下不以仓库功能清单冒充本机验收，也不推翻原固定基线。检索均官方源/模型卡，除两个MIT纯源码模块与原许可证外未下载安装产品、依赖或新权重。

## 比较和结论

|候选|核定版本/源码|可复用与限制|本轮判定|
|---|---|---|---|
|CapsWriter-Offline|MIT，release v2.6（38c1884676d02b6d77a92090dcf66ad88a9da3ed），master audited 84912d5218ee5e51e216c54dc15a1cb0f466eb76|成熟Windows按住CapsLock/鼠标X2说话、释放输入，客户端/服务端分离、热词、文本后处理；协议分块并不是真逐字低延时缓存流式。当前配置默认Qwen ASR，默认large Paraformer与本机small权重不同；SenseVoice改成自有encoder/CTC/tokenizer三件套，不是已测单图INT8。|优先复用不改上游纯ParaformerEngine，实际现有small模型相容4/4；同识别核心不提升准确率，不能冒称应用完整验收。完整产品只作为Windows交互候选，有隐私、键盘全局和依赖门，暂不启动。|
|Handy|MIT，当前 v0.10.3、main cbde284ecdd9c157a9fea81ee7459b4967f9d840|Tauri2、handy-recorder 0.1.2、handy-keys 0.3.5；本版已迁移 transcribe-cpp 0.6.0 GGUF/ggml，不是此前 transcribe-rs；SenseVoice catalog标非流式、30秒、other模型许可、GGUF仓库。|成熟跨桌面交互优选备选，不为它转换现有权重，不安装当前应用、全局快捷键或整套Rust工具链。|
|独立 transcribe-rs|MIT，main a8cc5a66eba4b1f5d9436802041b785f1126e6d6，0.3 API（没有GitHub latest release返回）|可直接调用ONNX SenseVoice；源码支持zh/en/ja/ko/yue、非流式，model.int8.onnx+tokens.txt；ORT2.0.0-rc.12、ndarray、rustfft、sentencepiece-rs。与现已固定239233841B SenseVoice单图权重目录形式匹配。但本机PATH无cargo/rustc/cmake，编译及依赖未就绪。v4 Silero feature不是已验v5。|不作为当前必须迁移的路线；若已有Rust构建条件，做现有权重同分母单句适配比较。不能把MIT代码等同SenseVoice商业许可。|
|soniqo/speech-core|Apache-2.0，main cc2a5a438ea1fbc2cbd14164eed635d6a3835b74；release v0.0.14，Windows x64 zip 5,889,929B，官方SHA256 cd28e290c9f3e9be1e44d1267a226dc520ece45676e2fffe27cf82a1d36f48c1|C++17/ONNX+LiteRT，统一STTInterface可插拔；Parakeet TDT常规分块重识别并非真流式，EOU-120M为25种欧洲语，不能承担中文。独立Omnilingual CTC-300M LiteRT有普通话上游依据，但batch/new TFLite graph+tokenizer；Nemotron 3.5 multilingual有普通话官方卡，实际C++ LiteRT interface有语言mask/真流式，仍需其特定导出、runtime和同语料验收。Whisper适配要求small及以上的特殊ONNX，原tiny不能直接认定可用。|代码是移动端/嵌入式候选而非当期强制重写；现有D权重无已核兼容STT bundle，不下载新release/model；现存Silero v5并不足以验证完整中文引擎。|

### 具体官方源码/API

- [CapsWriter pinned protocol](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/protocol.py) 与 [ws receive](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/server/connection/ws_recv.py)：AudioMessage携带task ID与final标记，float32/16kHz/mono PCM以base64 JSON传输；返回识别文本/可选tokens/time与终态。源码按分段长度及重叠窗口形成任务；非缓存逐字解码。 [server manager](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/server/connection/server_manager.py) WebSocket默认未限制消息大小；[server config](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/config_server.py) 公开绑定默认0.0.0.0；[client config](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/config_client.py) 保存录音/LLM润色默认启用、全局键及自动上屏；实际结果处理有保存录音、日志和日记、剪贴板等。若未来桌面完整复用，须先禁用保存/日记/远程LLM、全局拦截/自动回车与UDP，限制回环或本地IPC、消息/时长/并发，按硬件明确结束才提交；不得启动默认配置。
- [CapsWriter pure Paraformer](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/server/engines/paraformer_onnx/asr_engine.py) 接收显式model/tokens/config，内部沿用Sherpa OfflineRecognizer，create_stream/accept_waveform/decode_stream/result。动态热词及context不支持，语言参数忽略。原默认large为vocab8404，本机small vocab8358，不能混用模型和token表。两个未修改MIT模块及原LICENSE保存于source/vendor/capswriter-84912d/，原始SHA由README和运行脚本固定。
- [Handy pinned Cargo](https://github.com/cjpais/Handy/blob/cbde284ecdd9c157a9fea81ee7459b4967f9d840/src-tauri/Cargo.toml) 和 [catalog](https://github.com/cjpais/Handy/blob/cbde284ecdd9c157a9fea81ee7459b4967f9d840/src-tauri/src/catalog/catalog.json) 为当前版本事实；旧ONNX教程不应当成新应用API。工具链/安装包/模型授权、实际端侧记忆和麦克风仍需独立证据。
- [transcribe-rs pinned SenseVoice](https://github.com/cjpais/transcribe-rs/blob/a8cc5a66eba4b1f5d9436802041b785f1126e6d6/src/onnx/sense_voice/mod.rs) 由SenseVoiceModel::load和Quantization::Int8加载单图及token表，transcribe_with接受样本及SenseVoiceParams，缺省auto与use_itn=true，明确supports_streaming=false。[Cargo features](https://github.com/cjpais/transcribe-rs/blob/a8cc5a66eba4b1f5d9436802041b785f1126e6d6/Cargo.toml) 只选onnx、不启用optional remote/OpenAI/CUDA，后续版本及依赖锁定后才构建。
- [speech-core STTInterface](https://github.com/soniqo/speech-core/blob/cc2a5a438ea1fbc2cbd14164eed635d6a3835b74/include/speech_core/interfaces.h) 默认batch，真流式实现覆盖begin/push/end/cancel。[CMake](https://github.com/soniqo/speech-core/blob/cc2a5a438ea1fbc2cbd14164eed635d6a3835b74/CMakeLists.txt) 原生构建要求独立ORT_DIR或LITERT_DIR；默认不开HTTP server或HF下载。[release](https://github.com/soniqo/speech-core/releases/tag/v0.0.14) / [third-party notices](https://github.com/soniqo/speech-core/blob/main/THIRD-PARTY-NOTICES.md) 模型权重独立许可、非附带Sherpa库。 [模型说明](https://github.com/soniqo/speech-core/blob/main/docs/models.md)，[上游Omnilingual](https://huggingface.co/facebook/omniASR-CTC-300M)，[上游Nemotron 3.5 multilingual官方卡](https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b/blob/1b7da11b4a7be4ed88e13dc1815b049a1315c0b7/README.md)。[multilingual LiteRT真实header](https://github.com/soniqo/speech-core/blob/cc2a5a438ea1fbc2cbd14164eed635d6a3835b74/include/speech_core/models/litert_nemotron_multilingual_stt.h) 含语言prompt选择、语言引导及streaming=true。上游支持普通话不等于导出bundle识别效果、混语能力或移动实际验收；公开Parakeet手机资源指标不迁移到中文模型。

## 已实际完成的最小接入（不是模拟）

仅使用原CapsWriter pure upstream base.py/asr_engine.py（完整许可证及sha固定），不加载任何上游package initializer；隔离标准logger；显式配现有small Paraformer 81,828,675B及75,352B配套token表，源SHA分别3ef6c19369b912f7caf3cef8e545c5ccd1a33d9d7ec792a46668dc41c4b229ec/4b2d964e18b9cf139b473003b6698fb2ed9a2a5ec55b93daa677b28f578897aa。原Sherpa2.0.1、CPU2、BelowNormal、仅这一个ASR模型。没有新权重、安装、网络serve、热键、私人录音；实际4次来自同一历史已验证样本及模型，原直接Sherpa分数按WAV hash连接，不再重跑原基线。

|语料索引（固定原manifest）|分母|CapsWriter wrapper编辑数|原同模型直调|显式结束处理ms|
|---|---:|---:|---:|---:|
|AISHELL index1|10|0|0|125.56|
|AISHELL index6|19|0|0|233.54|
|ASCEND index0|13|2|2|111.37|
|ASCEND index3|5|0|0|68.72|

普通话0/29，混语2/18完全相同编辑数；不是逐字流式，也不是同等文本逐字完全一致的额外证明。所有四个实际原20ms PCM只进入薄batch缓冲，没有中途可提交事件，显式finish唯一final；cancel实际不调用推理，清缓冲。冷启动1956.39ms、开始8.10/8.11GiB、最低7.84GiB、worker0；非实际硬件按键延迟。上游声明支持TIMESTAMPS，但本机small实际每行tokens和timestamps均0，原证据空数组monotonic=true只是vacuous，不能声称实际时间戳可用。永久脚本后续会明确timestamp_available=false/monotonic=null；本轮原始证据保持不改。原源均无模型权重与音频/原文输出，详见 doc/evidence/capswriter-pure-20261226.json（原CRLF SHA dfc9609266c9b23eef0dfd3db975b7bcd2c74adfd9e38031abdd4afe233d05fa）。

## 推荐实施顺序：薄OSE而不是继续构建一套完整引擎

1. 保留现有统一SpeechSession作为小型契约，外部宿主提供start/feed/explicit finish/cancel与文本输入目的地。现Sherpa真实stream（含可选Silero仅活动/段落提示），现有X-ASR和旧Zipformer/SenseVoice/FunASR固定研究基线；不另写分段解码、不把SDK的端点提交成用户文字。已兼容CapsWriter adapter仅作为原小模型的可替换final provider研究；没有准确率提升时不为了复用名称切换默认。
2. Windows优先按成熟CapsWriter交互链（独立捕获、释放触发最终结果、前台文本输出）并复用已存在Octop硬件键对接，而不是再做一个全局应用；只在真实安全门、CSPRNG request id、25/45秒上限/超时、隔离失败/取消、CPU预算、输出前明确用户动作的测试完成后接真实键。若要使用CapsWriter完整产品，先冻结release精确源码/对应默认模型依赖，关闭保存与远程调用，单独确认许可证和软件构建；本轮不是该完整产品测试。
3. 如果目标是重新选择final校正器而不是产品UI，优先直接复用现有已安装兼容权重，通过现有进程适配。独立transcribe-rs只有已存在工具链或经明确资源安排再构建，无需引入Rust作为硬件必选。采用已冻结2普通+2混语先兼容，随后只对独立未测具有真实业务代表样本做盲测，保持同分母、逐行CER/MER、首partial/稳定前缀/final延迟、取消与错误；batch不得产生伪partial。语音增强/说话人/方言需有独立带标签自然人声，避免循环重测固定两粤语样本。物理设备真实验收单列。
4. 移动/嵌入式后续优先依据speech-core/Handy的成熟组件与平台能力选择，不以桌面全套重装替代实测；仅当现成权重ABI和官方release都能复用才进入下一模型测试。真中文Nemotron等新权重为待评估，不当前下载。原先许可证结论保持，MIT/Apache程序许可不覆盖模型/训练数据或任何商业分发，SenseVoice精确现有ONNX授权仍待明确。资源≥8GiB两次、模型运行≤6GiB硬停、两模型≥9GiB，所有项目/模型/暂存仅D，互不影响正在执行的其他项目。不将录音、私人上下文、缓存或任何权重提交到Git。

### 下一实际开发切片：成熟 capture/output 复用的安全薄宿主

Pinned CapsWriter 的 [AudioStreamManager](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/client/audio/stream.py) 通过 sounddevice InputStream callback 复制帧、recording flag决定是否入queue，显式start/stop/reopen；[AudioRecorder](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/client/audio/recorder.py) 与WebSocket、文件管理器和全局client状态耦合，不能原样并入OSE；[TextOutput](https://github.com/HaujetZhao/CapsWriter-Offline/blob/84912d5218ee5e51e216c54dc15a1cb0f466eb76/core/client/output/text_output.py) 用pyclip/keyboard/pynput读取当前窗口/模拟输入，默认clipboard保存恢复有并发覆盖风险。下一步优先复用现成sounddevice捕获接口和已有宿主的输出机制，而不是下载整套CapsWriter runtime：只抽取经审计最薄的callback生命周期，宿主传入已授权输入设备及明确目标；成熟录音源仅在显式start打开，stop/cancel立即关闭，隔离有界PCM队列、request ID与overflow失败，停止后丢弃迟到帧。识别partial/draft只展示，唯一final由现有SpeechSession产生并交给宿主；输出先为测试窗口内受控文本回调、目标切换时拒写，暂不调用全局键盘/clipboard或自动回车。在已有宿主与driver适配、Windows授权及实际物理设备可用之后，才检验短按/长按、双击/重复、取消、断开、前景窗口改变、防重复写、键盘原功能与剪贴板内容不受影响。初轮用既有公开录音重放（仅作为捕获接口生命周期fixture，不再计入识别准确率研究），验证 start/feed/stop/cancel 与 terminal 事件、缓存无残留、零用户音频、零系统键注入。之后以独立真实设备录音做性能和业务E2E，不能把headless fixture当硬件验收。若 sounddevice/现有宿主接口依赖不在已授权工具链，不安装，首先完成注入source/sink合约与获准公开fixture测试。

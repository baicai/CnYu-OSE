# 研发状态 · 2026-12-24 22:53+08:00

当前阶段：ASR P0 真实本机研究，不是生产上线、最终选型或商用许可结论。Tasks 37项已建；TSK79为既有三引擎测试/硬件验收相关证据入口（以项目任务实际状态为准）。

| 实测数据（固定同一输入） | SenseVoice INT8 | Zipformer 流式 | Vosk small-cn 0.22 |
|---|---:|---:|---:|
| AISHELL-1 13条、173字符 CER | 10/173=5.78% | 3/173=1.73% | 16/173=9.25% |
| ASCEND 7条、107混合单位 MER | 13/107=12.15% | 27/107=25.23% | 49/107=45.79% |

- Zipformer 在本批安静普通话和流式处理方面更合适，混语本批 SenseVoice 更低 MER。Vosk 中文轻量版本的混语、节奏积压与准确度解释仅限已测模型和配置。当前不切换默认引擎。
- 同机文件IPC与实际物理按键/目标应用可见输入是两套口径，不能由计划结束→final 或整段IPC推断物理松键指标。首稳定partial目标300ms、松键至可见目标500ms、实际指令成功率98%、自然噪声/口音、真正断网和商用完整许可均尚未通过实际验收。
- TSK79原24h soak 于12/24 16:18启动，17:12因可用RAM5.13GiB低于6GiB主动保护停止，真实53分40秒/4轮、停前漏采0、两worker退出0且19:45均已不存在。SenseVoice IPC P95 3359ms、Zipformer计划结束→final P95 1425ms，第三轮共同长尾；短期私有内存首→末无明显持续增长，不能判断长期泄漏。24小时验收未完成，不自动复启，详见 [终态报告](doc/reports/ASR-P0-soak-terminal-20261224.md)。
- 安全：原工作区、Octop/DSH及在运行程序均保持不变。三引擎实际报告、脚本、原SHA及脱敏聚合已纳入正式工程；任何真实音频、原始转录或商业分发许可未明确资产仅保留本机既有受限路径，不进入仓库。

- TSK75 精确商业许可核查：[已测制品许可与分发](doc/reports/ASR-P0-exact-artifact-commercial-license-20261224.md)。SenseVoice ONNX INT8 发行 SHA 与本机匹配，但确切商业再分发仍待权利人书面确认；Zipformer/Vosk 精确权重 Apache-2.0，训练出处、Windows 原生构建依赖及通知义务仍待核。当前均未取得商业分发结论，不改变原模型和研究。

- 18:22需求调整：优先可用性/效果，许可未决不阻塞内部研究。现已真实复核AITalk旧Zipformer FP32 joiner（普通话2.89%、混语24.30%），Whisper tiny INT8 auto及显式zh（中文均52.60%，auto混语50.47%），Paraformer small INT8（普通话2.89%、混语12.15%，81.9MB/峰值WS186.6MiB）。后者兼具准确率与较低资源，但冷启动/尾部时延和无partial仍待应用验收。Sherpa-ONNX是已验证通用推理框架，未排除；不把具体模型结果泛化到框架家族。见 [AITalk/Whisper/Paraformer实测](doc/reports/ASR-P0-AITalk-Whisper-Paraformer-20261224.md)。

- 原生FunASR ONNX已实际完成：500MB初始预检后明确扩展1GiB，35包独立D环境正常安装、原ModelScope graph/config/CMVN精确SHA及8359词表与Sherpa逐字节核对成功。真13+7普通话3.47%、混语12.15%，IPC P95 322/334ms；两段真实worker资源复验工作集约215MiB/commit219MiB，非全量峰值。最终独立环境+模型+小证据522.22MB，无重复归档。候选可用性价值明确，冷启动、硬件松键、流式、长时稳定未验，不改原24h长测或产品默认。

- 原生FunASR研究常驻IPC适配已真实完成：保Octop ready/text/error JSONL合同，4原公开片段8连续请求、5故障同worker恢复、1ms受控timeout终止实际worker再启动，全部短程worker结束。暖态P50/P95 377/921ms，峰值WS/commit约213.5/218.4MiB；真实长尾尚未达到目标，不是硬件松键。仅fixture allowlist研究代码，未改产品，详见 [常驻IPC实测](doc/reports/ASR-FUNASR-resident-IPC-20261224.md)。

- FunASR常驻长尾阶段实证：同4原公开片段交替控制/profile，8次、4对逐字完全一致。历史同文件921ms本轮未复现，不能猜原根因；本轮ORT实际run占IPC86.5–93.3%，输入校验0.7–2.9ms/PCM转换0.1–0.4ms，安全拷贝不是主瓶颈。不做无证据微优化，转真实硬件/负载长尾分阶段验证。见 [阶段profile](doc/reports/ASR-FUNASR-stage-profile-20261224.md)。

- 22:46本机存储要求落实：新增 D:\models\CnYu-OSE 专属新模型目录（原 D:\models\ollama 不动），正式项目忽略 data/workspace/_cache、_tmp、_venvs 供所有后续研究缓存/临时/独立环境。进程级 Use-OSEStorage.ps1 和写结果脚本D盘守卫已真实路径预检、20 Python AST通过；C路径拒绝，无ASR调用/模型下载。现有已测资产保原D位置，C盘已安装Octop只读，不迁移或重复复制。

下一步：原24h研究已保护终止，保现有复现资产路径且不复制大文件；优先真实受控硬件测点/负载下长尾及可许可自然噪声，后续资源窗口充分才另行安排完整长时验收。对外分发前独立核完整依赖/许可，目前不称商用或硬件达标。

## 2026-12-25：微信技术参考
按 Neal 的补充提示核证微信智聆 2018 真端侧技术报告、2019 WeChat 云端 ASR 论文、2020 工程分享、当前腾讯云 SDK 与 WeChat AI 公开研究，记录 [微信技术参考](doc/reports/ASR-P0-WeChat-reference-20261225.md)。仅吸收端点/热词/partial-final、真实场景评价和资源约束；当前微信具体架构未知，不更换 OSE 引擎、不下载新模型、不接云。Neal 已明确 AITalk 仅早期练手未成 Demo，历史权重对照保留为实验线索而非选型基准。

## 2026-12-25 应用引擎薄适配阶段
Neal 明确成熟组件优先直接集成，当前原 OSE 统一 SDK P1-10.01（现有 TSK100）先提前开发：新增轻量 session 确认请求ID、有序partial/draft/final、取消/失败终态与晚到结果栅栏，六条状态单测实际通过。已证实 Sherpa-ONNX 2.0.1 本机端点/热词API和成熟官方双遍/Flutter示例，FunASR 官方二遍C++/协议能力。联合实测初始6.18GiB时 native worker 45s ready timeout，无新样本；随后经8GiB初始保护测7.87GiB单模型不启动。两轮都没有新推理结果，worker已回收；不称新硬件或新引擎验收。后续8GiB稳定时单模型顺序，运行期6GiB硬保护，显式双模型9GiB门槛，不降阈值。 [阶段证据](doc/reports/ASR-P0-COMMON-ENGINE-20261225.md) / [应用引擎方案](doc/APPLICATION_ENGINE_PLAN.md)。

2026-12-25 后续真实研究：初始RAM恢复后，现有共同 session 通过Sherpa SDK endpoint观察模式的固定4样本（0/27普通话、8/30中英，首稳定439–1081ms、唯一final及真实空输入/取消通过；四个剪裁样本无SDK自动endpoint报告）。再独立串行FunASR refiner-only同四文件真实0/27、4/30、暖IPC40–67ms；一个混语样本更准，非同次双模型联动结果。所有研究进程退出，没有新下载；无默认产品变更。见[真实阶段证据](doc/reports/ASR-P0-COMMON-ENGINE-20261225.md)。

- 2026-12-25 自然端点实际负结果：同5个固定公开原始样本、已核Sherpa 2.0.1/Zipformer单模型串行，SDK rule2从1.2秒缩至研究0.5秒，流中端点2→5（每个事件后仍有实际原录音高振幅内容）；AISHELL内部1.48秒反例及ASCEND短尾出现更多疑似过早拆分。两配置完整原句合并CER均1/40、MER均5/18，无准确率改善；两条≥0.68秒RMS代理自然尾均无流中端点。保显式finish，不采用0.5秒或把SDK片段自动提交。最低运行RAM9.53GiB、两进程退出。优先成熟独立VAD真实权重及自然数据验证，当前没有新下载，详见共同引擎报告。

- 2026-12-25 独立成熟VAD实际实证：官方Silero v5.0（Sherpa官方文档推荐的固定上游tag，2313101B，D盘真实制品SHA已核）通过已装Sherpa 2.0.1 单模型真实20公开录音。20/20检测段、23段，4自然流中（其中仅一条完整自然尾候选，另3之后有新段）、19显式flush；长内部间隔及另一低振幅段确有拆分，混语7条均没有流中提前分段。真实SDK事件输入时钟段末等待532ms，原统一SpeechSession 20次0可提交；无ASR/硬件验收、最低RAM8.92GiB。仅作非提交语音分段提示，最终仍显式finish；不擅用自动结句、不调整默认产品。详见共同引擎报告及脱敏实测。

- 2026-12-25 可选 Silero VAD 与统一流式 SpeechSession 代码已实现，本地真实公开录音同 PCM 5/5 前后识别序列未变，活动/段落事件非提交，取消释放；9/9 session 单测通过。默认不变，无实际硬件验收或产品部署。详见 `doc/reports/ASR-P0-COMMON-ENGINE-20261225.md` 与 `doc/evidence/optional-vad-stream-20261225.json`。

- 2026-12-25 真实自然远场会议小样本：官方AISHELL-4 CC BY-SA4.0，精确206范围6MiB，单原始通道20.19s、5人7个轮换标注无重叠。同一54字符 Zipformer33/54、原生FunASR独立整句12/54；Silero VAD漏3.0秒/15.495秒（19.36%）。真实切片揭示短语音漏检和流式漏字，不能宣称主讲人排除/降噪/硬件达标或双遍执行；保持原模型默认和研究resident白名单不变。[报告](doc/reports/ASR-P0-Natural-meeting-20261225.md) / [数值证据](doc/evidence/natural-meeting-20261225.json)。

- 2026-12-25 真实自然会议单会话双遍：原Zipformer 15个partial→显式finish draft33/54→回收流式worker后同PCM原生FunASR整句替换唯一final12/54，真实首稳定778ms、finish至draft1.82ms、finish至final7.001秒（冷refiner），1个可提交终态、缓冲释放；原9/9状态单测，非真实取消注入。实证准确性提升但冷态延迟不达目标，保持产品默认、不放宽白名单、不宣称融合/暖双模。[报告](doc/reports/ASR-P0-Natural-meeting-two-pass-20261225.md)。

- 2026-12-25 真实预热双模型4条原白名单短录音：SDK finish→唯一final 254–424ms，4/4低于500ms建议阈值（非物理松键）；首稳定461–1143ms全未达300ms。中文CER0/27→0/27；混语MER8/30→4/30。空输入/真实取消/受控1ms超时无提交且worker停止；RAM最低11.162GiB，非自然会议warm、非总体p95、保持原默认。 [报告](doc/reports/ASR-P0-Warm-two-pass-20261225.md)。

- 2026-12-25 Zipformer首稳定约束实核：原INT8 encoder实物T39/stride32、Sherpa2.0.1同tag从图meta读取并等待模型块；10ms特征帧导致首次约400ms特征窗口量级，无法靠任意PCM块设置保证300ms。真实官方TextGrid预选了0.716s同时重叠/独立13.58s匿名目标参考，源录音晚段未下载；安装SDK确有VoxLock、diarization、embedding接口，权重未装/未测，研究不默认自动参考。 [报告](doc/reports/ASR-P0-Streaming-window-speaker-target-20261225.md)。

- 2026-12-25: official X-ASR 160ms single-model candidate real Windows CPU 4/4; no default promotion. First stable 690-1356ms all slower, Mandarin 3/27 vs 0/27, mixed 5/30 vs 8/30, cold ready 10.64s. [Evidence](doc/reports/ASR-P0-X-ASR-160ms-real-comparison-20261225.md).

- 2026-12-25: natural simultaneous AISHELL4 overlap acquired by exact bounded FLAC ranges, tested official VoxLock1.1.1 compatible SDK. Target CER 5/9→9/9, empty ASR after isolation, 2.665s source needed 13.20s isolation wall time. No default promotion. [Real report](doc/reports/ASR-P0-Natural-overlap-voxlock-20261225.md).

- 2026-12-25: DPDFNet baseline genuine real-time online enhancement test on original 20.19s public meeting. CER 33/54→38/54, first stable 755→757ms; real-time light but no promotion. [Report](doc/reports/ASR-P0-Natural-meeting-DPDFNet-20261225.md).

- 2026-12-25 13:18: all seven frozen ASCEND mixed clips actual 14 isolated instrumented beam4 context arms: MER25/107 both, one positive caught both, six negative clips no extra term, all first-stable >300ms, occasional real clip-tail backlog despite fast finish. No default promotion. [Aggregate](doc/evidence/hotword-full-seven-aggregate-20261225.json).

- 2026-12-25: actual HKCanCor Cantonese whole-recording test (one original natural 58.514s monologue, fixed complete three-segment coverage, exact old SenseVoice CPU2 auto vs yue) finished: MER83/181=45.86% →80/181=44.20%, minor reduction only; each arm 3/3 terminal nonempty, no hard-stop. Offline 2.199/2.272s decode, peak WS392.44/392.47 MiB, peak commit439.55/439.42 MiB; not physical release or streaming metrics. No product/default modification, no source audio/transcript output. [Report](doc/reports/ASR-P0-Cantonese-language-evaluation-20261225.md).

- 2026-12-25: independent FLEURS Cantonese licensed extracted short read-speech 0000 real 7.26s same old SenseVoice CPU2 auto vs yue both CER/MER9/25=36%, one terminal each, decode389.64/441.80ms, peak WS349.70/348.67 MiB. Second preselected file network failure not counted. This independent short corpus confirms explicit language not a reliable quality improvement on the observed examples; no default/product change. See [original evidence and source](doc/reports/ASR-P0-Cantonese-language-evaluation-20261225.md).

- 2026-12-25: official WeNet Yue INT8 archive verified on D, actual same frozen HKCanCor and FLEURS CPU2 comparison completed. Long CER94/206 and MER93/181 (worse than old SenseVoice yue86/206,80/181), decode7.656s vs2.272s; short CER/MER9/25 unchanged, decode910.41ms vs441.80ms. No default promotion; no physical/streaming claim. [Report](doc/reports/ASR-P0-Cantonese-language-evaluation-20261225.md).

- 2026-12-26 成熟开源复用：真实CapsWriter 84912d纯MIT engine及已测small Paraformer，4/4固定原PCM实际运行、同分母编辑数普通话0/29混语2/18、原直接Sherpa相同，显式finish唯一final、取消无推理；无真实timestamp，不是逐字流式或完整应用。源码/许可证及D-only可重复脚本、报告和脱敏证据已落原项目，未装新软件/下载权重。详见 doc/reports/ASR-P0-Mature-engine-reuse-20261226.md。

## 2026-12-26 Windows input application slice
Implemented bounded callback-driven controlled Tk input window, existing
Zipformer stream + FunASR refiner, explicit start/stop/cancel/close, unique
final displayed only in own text control. Actual approved public replay UI
and second-start/cancel passed; 3 controller tests + prior 9 session tests.
No microphone, global keyboard, clipboard or arbitrary refiner input; see
[application report](doc/reports/ASR-P0-Windows-public-input-window-20261226.md)
and [evidence](doc/evidence/public-input-window-20261226.json). Start with
`source/tools/Start-PublicInputWindow.ps1` using existing local research
runtime. Next real capture adapter/product refiner contract not yet validated.

## Optional microphone entry (2026-12-26)
Actual official sounddevice 0.5.6 installed to isolated D target, 12 input
devices enumerated, 5 exact-format compatible, 0 streams opened by agent.
Explicit user-operated mic app now exists via
`source/tools/Start-MicrophoneWindow.ps1` (start requires device selection
and a separate click). Live mode uses actual existing Zipformer stream only,
not frozen-WAV FunASR. 3 injected mic lifecycle tests, 3 replay controller,
9 session, actual public dual replay GUI regression passed. See
[report](doc/reports/ASR-P0-Optional-microphone-20261226.md).
Real user mic and physical key remain unverified; no personal capture.

## Optional live whole-sentence correction (2026-12-26)
Separate explicit session-PCM mode of existing native FunASR worker now
accepts only bounded in-memory PCM (no audio file/path/network); frozen
fixture default remains. Same mic factory's alternate original public WAV
real Tk E2E passed: 9 partial, 1 draft/1 FunASR final displayed, 11 units/0
edits, min12.873GiB. Four injected timeout/error/late-cancel/PCM controls +
15 original pass. User can optionally select local correction in the mic
window; original single-pass default unchanged. First-pass fallback is
explicit; cancel never commits. See
[report](doc/reports/ASR-P0-Session-PCM-refinement-20261226.md).
Real personal microphone and physical-key acceptance still pending.

## Explicit final text output (2026-12-26)
Shared window now offers final-only copy button, no default virtual copy for
partial/draft and no automatic clipboard action. Actual public-dual-replay
Tk verified result selection and exact single in-memory sink write, zero
real clipboard calls; injected failure/retry and cancel/stale controls pass.
All 20 unit tests passed; minimum RAM11.483GiB. Report
[here](doc/reports/ASR-P0-Final-text-copy-20261226.md). No new accuracy
claim, no real microphone or cross-application output. Wait for voluntary
real input experience before further host integration.

### 2026-12-26 capture limit: pause, not data loss
Live capture at 45 seconds now closes the SDK stream exactly at the PCM budget and waits for explicit Stop or Cancel, preserving the captured session. Actual Tk + injected capture 23/23 unit tests passed. Physical hardware acceptance remains unverified. [Evidence report](doc/reports/ASR-P0-Capture-limit-20261226.md).

### 2026-12-26 focused-window push-to-talk
Local F8 hold/release is available in the existing microphone window. Startup release cancels, key repeat does not start a second capture, focus loss cancels, and ordinary Start/Stop remains independent. Actual Tk + injected frozen public PCM 26/26 tests passed. Physical mic/hardware acceptance remains pending; no global keys. [Report](doc/reports/ASR-P0-Focused-hold-to-record-20261226.md).

### 2026-12-26 capture input level and device feedback
Existing live Tk host now displays an input level bar and low/silent input, missing accepted audio and device error hints from its original bounded PCM16 path. No extra capture, model, privacy audio or gating; exact PCM unchanged. Actual Tk injected silence/public PCM and all prior F8/45-second controls 28/28 tests passed. [Report](doc/reports/ASR-P0-Capture-input-level-20261226.md). Physical mic remains untested.

### 2026-12-26 actual Windows F8 pipeline / native models
Real Tk local software press/release and original mic factory with frozen public PCM, both true Zipformer/FunASR finals and exact explicit copy (in-memory sink), 11 units 0 edits and 13 units 2 edits; release to final 112.30/110.87ms, first stable partial 1706.23/435.48ms, capture startup 21.13/8.45s. Two samples only, not physical mic/key experience. [Report](doc/reports/ASR-P0-Actual-hold-capture-20261226.md). Startup delay remains a usability blocker; no model/behavior changed.

### 2026-12-26 interactive startup guard
Removed 5-second fixed sleep from original live microphone session; original model readiness ACK, memory guard and cancellation remain. Real same-source Tk/F8 dual-model cold startup observed 21.13→3.37s and 8.45→3.71s with same edit counts, release-to-final 100.13/118.89ms; 30/30 regression, minimum monitored 9.867GiB. Not physical microphone or key acceptance, single observations. [Report](doc/reports/ASR-P0-Capture-startup-readiness-20261226.md).

- P0 Windows 显式准备识别：用户点击后仅原模型进入60秒就绪，不采集声音。真实原双模型两条冻结公开PCM（F8 / 普通按钮）分别准备3385/3462ms，准备后到注入捕获均0.35ms；final 0/11、2/13，唯一显示/复制；33项回归通过，仍非物理麦克风，首次加载不消失且首稳仍未达300ms。取消/关闭/超时/RAM保护回收，原直接开始保留。见 [实际准备识别](doc/reports/ASR-P0-Explicit-prepared-capture-20261226.md)。

- 首稳定 partial 结构核查：原encoder SHA8fa764…2a9b metadata T39/shift32，官方模型以10ms特征帧并待完整chunk就绪，推断该权重首轮约≥390ms输入；实际逐阶段探针已准备，RAM 7.80<10GiB安全预检停止（未加载模型）。待资源允许再以原真实两条公开PCM验收，不改变300ms目标/稳定判据。[核证及待测脚本](doc/reports/ASR-P0-First-stable-partial-profile-pending-20261226.md)。

- 首稳定 partial 实际逐阶段证据（普通话公开 PCM，仅一条）：首原生decode第21帧420ms，首次稳定第85帧1700ms，SDK 16.685ms、队列0.093ms、raw→Event0.038ms、Tk widget21.803ms。首稳定1734.194ms，0/11字错。实际证明当前模型完整窗/后续内容主导；没有软件硬等待可直接削掉1秒。第二条 RAM9.82<10GiB停止；研究脚本逐条checkpoint、34/34回归；原产品不改。[证据](doc/reports/ASR-P0-First-stable-partial-profile-pending-20261226.md)。

- 低延迟因果模型候选筛选：X2原生80ms自适应token但8.86GB BF16/CUDA，不适当前Intel集显Windows；Scicom Tiny 160ms轻量ONNX有中英/普通话等混说，但初始完整窗未证<300ms、作者Mandarin CER25.5/25.6%、词尾P50 329/302ms；R2T2编码器非因果。没有适合当前端侧且能证更短初窗的成熟候选，未下载/启动新模型，不替换正式。[官方固定资产及筛选证据](doc/reports/ASR-P0-Causal-low-latency-candidate-screen-20261226.md)。

- DPDFNet环境增强固定公开普通话+非音乐合成0/10dB噪声及干净控制：原真实SDK20ms块P95 3.38–3.56ms、输入输出74,672样本/零削波，峰值104.6MB WS/115.7MB commit；未证明波形改善，固定79样本小偏移后仍有残余相位/时间疑点，不能把波形指标当感知/ASR结论。独立ASR预检9.99<10GiB停止，校准复跑明确只增强，不改原默认。详见[精确结果与方法](doc/reports/ASR-P0-Calibrated-noise-DPDFNet-20261226.md)。

### 2026-12-26 explicit final text correction
Existing Windows window supports explicit final-only edit, restore original and copy revised text, preserving the immutable model result and unique final; edits are session-local and never saved. Actual Tk synthetic fixture red/green and 35/35 isolated regression functions pass; final copy/edit button regression rechecked 2/2. No model loaded at RAM 9.79 GiB below 10 GiB gate; no accuracy or physical capture claim. [Report](doc/reports/ASR-P0-Explicit-final-text-edit-20261226.md).

### 2026-12-26 bilingual terminology context
Exact existing X-ASR BPE/Sherpa 2.0.1 actual compatibility: 5000/5000 token IDs matched official SentencePiece, lowercase English unknown and uppercase valid. Three fixed public ASCEND rows, 2 targets/1 negative, actual same-model context A/B 7/43 MER both, 2/2 terms already caught, no extras, 6 unique finals; context no quality gain, slower first stable, no default or private vocabulary storage. [Report](doc/reports/ASR-P0-XASR-bilingual-context-20261226.md).

### 2026-12-27 capture release ownership
Actual Windows Tk and injected PortAudio close red/green: a late source can no longer retire capture ownership at 2s; pending release blocks new Start/Prepare/Copy and successful close, Stop preserves accepted PCM, Cancel discards and releases models, true release permits next capture. 36/36 isolated tests, no actual microphone/model. [Report](doc/reports/ASR-P2-Capture-release-ownership-20261227.md).

- 2026-12-27：实际录入窗口启动延迟修复。进入后自动准备模型（不采麦），成功结果后保留流式/校正模型最多180秒空闲、低内存释放，下一条新会话复用。固定公开PCM/Tk实测冷2.13s单遍、双遍3.83–16.95s；暖态输入源调用0.31–4.36ms，双遍两条冷暖文本哈希一致。真实设备开流仍待用户验收。[报告](doc/reports/ASR-P2-microphone-warm-start-20261227.md)。

### 2026-12-27 native WeNet dynamic streaming chunk research
Actual pinned CPU WeNet AISHELL2 INT8 49.88MB with Sherpa 2.0.1, default16/4 vs supported dynamic4/16: decoder PCM700→220ms; same four public clips, stable partial all improved vs own default but all still >300ms (545.78–1186.14ms), same Mandarin1/27 mixed10/30 edits, worse than existing default0/27,8/30. Eight unique finals, guarded work completed; no product change, commercial rights not cleared. [Report](doc/reports/ASR-P0-WeNet-dynamic-chunk-20261227.md).

### 2026-12-28 F8 early release prewarm intent (candidate)
Original local Tk red: early F8 release cancelled the loading worker. New product controller atomically withdraws only capture intent, preserves bounded prewarm, starts no microphone until new explicit F8/Start; explicit Cancel/focus/close/memory still releases. Actual Tk and existing 48 unit regressions PASS, exact old-state red. Pinned real model/PCM comparison script prepared but **not run** (commit memory below guard); no measured speed or physical device acceptance claim. [Report](doc/reports/ASR-P2-F8-intent-prewarm-20261228.md).

### 2026-12-28 no-audio capture feedback
Actual Tk button/F8 zero-frame stop previously gave generic recognition failure.
Now reports no audio, retains the device hint, skips final inference, and
explicit retry runs normally; no false result/copy, cancellation and release
ownership unchanged. 49/49 across 13 isolated unit-test processes. No real
mic or model (memory gate not met); see
[report](doc/reports/ASR-P0-No-audio-feedback-20261228.md).

### 2026-12-28 idle model readiness
Actual Tk previously claimed dead idle adapters were fully warm. Idle monitor
now disposes a dead stream pair, and dual-mode status distinguishes a live
stream from an unavailable refiner. No automatic reload/capture, resource
limits and healthy reuse unchanged. 50/50 tests across 14 independent
processes, three controlled lifecycle subcases; no actual model or mic.
[Report](doc/reports/ASR-P0-Idle-runtime-readiness-20261228.md).

# ASR P0：复核 AITalk、Whisper 与 FunASR/Paraformer 实际同机对照（2026-12-24）

对应首期离线ASR选型。应 Neal 18:22 要求，优先可用性/效果，不让尚未确认商业分发的许可结论阻断内部研究。本轮不更换 Octop 或 DSH 模型，不追求重复装模型，未碰真实麦克风、原有录音、日志、用户数据或正在进行的24小时长测。

## AITalk 已有基础（只读）

现存 D:/code/AITalk/Source/aitalk 是 Flutter 项目；其 pubspec.lock 锁定 sherpa_onnx 1.10.27、record 5.1.2、audioplayers 5.2.1。实际存在旧双语 Zipformer 2023-02-20 INT8 encoder 181895032B、FP32 decoder 13876452B、FP32 joiner 12833618B、tokens 56317B；encoder/decoder 加 tokens 与此前当前 INT8 joiner 模型实际 SHA 完全一致，唯一 joiner 不同（旧 SHA-256 5f2adc585dd1bec6421c8bb8660d2a73fc8b9ceb24491ef51399ba2a2f0fc31b）。另有3D-Speaker 116058710B、MeloTTS 170513586B权重素材，未使用；Melo INT8 文件133B，不认定为有效模型。旧源 lib/main.dart 是 Flutter 默认计数器，无识别调用；README 亦仅初始工程说明。目录根其他部分为文档/UI及用户服务页面，未发现独立 Whisper/Paraformer/FunASR 技术实现或可直接用的权重；不据此否定 Neal 早期可能在其他工程或已移除版本中的实际尝试。旧工程不动，也不将素材齐全冒称业务接入成功。

Sherpa-ONNX 是统一推理框架，已用于之前真实 SenseVoice/Zipformer；不是被排除的候选。FunASR 是模型训练/推理/语音处理生态，SenseVoice 和 Paraformer 是其相关模型，本轮实际的是 ONNX 形式由 sherpa 执行，不宣称已比较原生 FunASR Python/PyTorch runtime 或 VAD/标点整套流水线。本机现有研究 Python 和 Octop 便携 Python 未发现 torch、torchaudio、funasr、whisper、faster_whisper；为避免新大依赖，复用原已装 sherpa-onnx 2.0.1，并实际补测两种模型。

## 真正相同语料的对照

固定前轮同一13条普通话 AISHELL-1/173字符、7条自然中英混语 ASCEND/107混合单元；manifest及每个 WAV SHA 全部核验，仅使用原公开获准研究语料。13+7均单次独立请求，不把重测同一条样本计成新增独立样本。三次新进程分组、CPU两线程、进程低优先级，依次运行。原Vosk线程默认，不保证严格同线程。混语仍用汉字+英文词/数字串MER，普通话仍同原NFKC/casefold去标点空格CER。未装简繁转换组件，不修改主分母；实际Whisper显式中文敏感性仅对原13普通话重复一次，auto/zh逐行编辑数相同，混语保持auto。

| 确切实测模型 | 普通话 CER | 混语 MER | 当前结论 |
|---|---:|---:|---|
| SenseVoice INT8（此前）|10/173 5.78%|13/107 12.15%|整段混语、既有低IPC延时对照 |
| Zipformer INT8 joiner（此前）|3/173 1.73%|27/107 25.23%|当前普通话/真正流式主候选 |
| Vosk small-cn0.22（此前）|16/173 9.25%|49/107 45.79%|轻量但通用识别弱，封闭指令未测 |
| AITalk原 FP32 joiner（本轮）|5/173 2.89%|26/107 24.30%|旧路线有效，差距仅1–2编辑，不据小样本强判 |
| Whisper multilingual tiny INT8 auto（本轮）|91/173 52.60%|54/107 50.47%|当前tiny配置不宜成为通用默认 |
| 同一Whisper tiny 显式zh（本轮敏感性）|91/173 52.60%|不适用|指定中文未改善本批结果 |
| FunASR系 Paraformer small INT8（本轮）|5/173 2.89%|13/107 12.15%|小资源、准确率有竞争力，重点候选 |

| 本轮模型/模式 | 普通话 P50/P95 ms | 混语 P50/P95 ms | IPC RTF P95 普/混 | 峰值工作集/commit MiB（两组最大） |
|---|---:|---:|---:|---:|
| AITalk FP32 joiner：计划片段结尾→final |1.30/26.45|1.61/30.66|.204/.118|310.5/771.4|
| Whisper tiny auto：完整WAV IPC |423/1253|422/573|.141/.146|313.2/852.6|
| Whisper tiny zh：完整WAV IPC |390/1184|不适用|.133/不适用|320.8/852.4|
| Paraformer small：完整WAV IPC |348/1195|284/930|.256/.136|186.6/647.5|

- AITalk复用原已存在权重、当前sherpa2.0.1；20ms PCM真墙钟节奏、显式结束，不启端点判断。空会话共6/6无字；普通话首稳定字P95 1722ms，混语1092ms（本轮混语partial为完整混合token前缀，先前INT8为归一字符前缀，因此这项混语时延仅近似对照）。CPU P95 2719/2172ms；原INT8 joiner先前相应普通话/混语计划结尾P95 17.125/23.244ms，工作集约295MiB以上；旧版准确率并未有系统性改进。实际机器并发负载/优先级不同，不仅凭时延差异归因量化。
- Whisper tiny auto 冷ready三次每组约0.99–1.19s，普通话热态P95 1253ms、混语573ms；CPU P95 3188/1641ms。显式zh冷约1.01–1.11s、热态P95 1184ms，逐样本edit数没有改善；task始终transcribe而非translate。此结论只针对tiny/INT8/当前runtime和归一化；不代表Whisper base/small、其他转换或简繁口径，更不代表Whisper整体不可用。
- Paraformer small冷ready约3.66–6.18s，普通话热态P95 638ms，混语热态930ms；CPU P95 859/969ms。其权重+tokens 81,904,027B，显著小于原两模型，峰值工作集也更低；普通话误差接近流式Zipformer，混语与SenseVoice并列最少编辑。仍存在冷启动、长尾、无partial以及commit超过理想500MiB，不能直接设为默认。
- 整段WAV IPC不是实际松键或流式结束；不报告不存在的真实partial，未测硬件、噪声、预热驻留24h、无声/误触发（本轮仅AITalk空会话）。小样本P95接近最大值；不声称达到300ms首字、500ms真松键或98%指令成功。

## 精确来源与复现

- Whisper multilingual tiny INT8，不是英语only： [sherpa ONNX发行固定 revision](https://huggingface.co/csukuangfj/sherpa-onnx-whisper-tiny/tree/18e7b4cce9526312a66981ec3af7b9446b70db66)，[导出说明](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/whisper/export-onnx.html)，[OpenAI源模型说明](https://github.com/openai/whisper)。encoder 12937678B SHA dd5531121627e7e184a6b8f6a6e353edf39b40e328032dfdc146b5a359a3e3d0；decoder 89855289B SHA dd29c14f2104c14c3aca7dc8e13308190bbe4c65be21c82f4b86a27d8326b26b；tokens 816730B 本机SHA b34b360dbb493e781e479794586d661700670d65564001f23024971d1f2fa126，官方Git blob a4edf0b719c10d28cd83f8c294449f99ff5d5dc0。官方权重SHA全部匹配，未把Git blob当SHA256。总103609697B，decoder一次受控Range补余后完整验证。
- Paraformer： [官方sherpa模型目录](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-paraformer/index.html)、[精确发行固定 revision](https://huggingface.co/csukuangfj/sherpa-onnx-paraformer-zh-small-2024-03-09/tree/63ddc3cd0f2810b68289a7b3876e62ef5d53d6df)，[上游ONNX出处](https://www.modelscope.cn/models/crazyant/speech_paraformer_asr_nat-zh-cn-16k-common-vocab8358-onnx/summary)，[FunASR工具](https://github.com/modelscope/FunASR)。发行文档表列中英，原模型元数据偏中文，实际以本次混语结果而非名称判断。model.int8.onnx 81828675B SHA 3ef6c19369b912f7caf3cef8e545c5ccd1a33d9d7ec792a46668dc41c4b229ec；tokens 75352B本机SHA 4b2d964e18b9cf139b473003b6698fb2ed9a2a5ec55b93daa677b28f578897aa、官方Git blob b93796992f79316b1e10dfa6f30a0a8c0962fe53，已匹配。
- 正式脚本 source/benchmarks/benchmark-offline-whisper.py（支持auto/zh/paraformer）及 benchmark-aitalk-zipformer.py；参数 SOURCE_SAMPLE_ROOT MODEL_DIR OUTPUT_FILE，末尾可选mode。以前述固定原语料路径、独立本地权重和输出目录运行，不写源目录。模型仅存正式仓忽略的 D盘 data/workspace/ 两个专用模型目录；原AITalk文件原位只读，无重复压缩包。聚合/每条无转录的原测量、分组、资源与模型SHA在 doc/evidence/aitalk-whisper-paraformer-20261224.json；不提交原语料、文本、模型或DLL。

### 原生 FunASR 下一小步（尚未实测）

[官方 funasr-onnx 0.4.13 PyPI](https://pypi.org/project/funasr-onnx/) 本轮仅查询包元数据，wheel 46051B，实际依赖为 librosa、onnxruntime>=1.7.0、scipy、numpy<=1.26.4、kaldi-native-fbank、PyYAML、jieba、sentencepiece。此版本实际小型CPU本地ONNX推理路径 [官方文档](https://github.com/modelscope/FunASR/blob/main/runtime/python/onnxruntime/README.md) 不必装PyTorch或导出工具，但选定本地模型须配套 config.yaml、am.mvn、tokens.json；[官方包装器](https://github.com/modelscope/FunASR/blob/main/runtime/python/onnxruntime/funasr_onnx/paraformer_bin.py) 还按量化选 model_quant.onnx。现有Sherpa小包只有model.int8.onnx+tokens.txt，内嵌前处理/元数据约定未经原生wrapper确认，且现Octop numpy2.5.1 与其<=1.26.4约束不相容，不能仅改文件名或拼凑配置就声称可复用。不动原安装。建议先查同具体上游checkpoint的完整官方原生ONNX包和原始导出兼容性，若能复用已获准同权重+小配套文件，则只建D盘独立依赖环境（先算真实wheel/依赖总量），本地离线、禁止自动模型hub回退，运行同13+7语料；否则需要新的匹配权重，体积未知、待预检，不默认再下载或安装全PyTorch。官方另一 [C++/GGML路径](https://github.com/modelscope/FunASR/tree/main/runtime/llama.cpp) 亦可本地无Python运行，但需要独立GGUF资产和客户端对照，不与现ONNX同一制品；不急于新建运行时。当前没有原生FunASR性能数据，真正待比较的是wrapper/前端/流式管理、内存及端到端体验，而不是重复下载相同算法体系的大模型。

#### 18:41 原生部署第一阶段预检（随后调整研究预算并实际运行，见下）

- 已定位 [上游 ModelScope 对应原始量化版](https://www.modelscope.cn/models/crazyant/speech_paraformer_asr_nat-zh-cn-16k-common-vocab8358-onnx/summary)，官方公开目录的 model_quant.onnx 81,817,195B，SHA256 246cf7551f0cd8f1a320a02ea5f145c8df2c433703f55cd6a67f4006cfe87c9f，文件revision 69397433ba2c843943d8a27b362008d497fb87a5；源 config.yaml 56,290B、am.mvn 11,203B，精确版本和SHA留证。与已测Sherpa包装后的文件SHA不同，不能改名使用。原发行README明示 funasr_onnx Paraformer quantize=True，旧发行没有独立tokens.json；[Sherpa官方导出字典脚本](https://huggingface.co/csukuangfj/sherpa-onnx-paraformer-zh-small-2024-03-09/blob/63ddc3cd0f2810b68289a7b3876e62ef5d53d6df/generate-tokens.py) 指向配置的token_list，可在后续从官方精确配置复验索引与现tokens.txt一致后生成原生所需JSON，尚未下载配置/进行该转换。
- 机器真实C盘空余约15.24GB、D盘280.53GB、可用RAM约8.49GB，既有24小时长测保持不变。Python3.12.14 Win64，D盘独立目录仅用于预检。官方PyPI全依赖 wheel-only dry-run 因jieba无二进制wheel拒绝；将其明确作为单独官方源码候选，其他33个依赖二进制解析成功，包括NumPy1.26.4、onnxruntime1.32.0、librosa0.11.0、scipy1.17.1、numba0.68.1、llvmlite0.50.0等。发布文件SHA及体积来自官方metadata匹配，非执行/安装结果。
- 对官方文件只读Range取最大8个wheel ZIP中央目录，未下载完整wheel。8个展开实数386,661,497B；33个wheel仅压缩体积合128,704,924B。另正式官方jieba0.42.1源码包19,214,172B SHA055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2，实际tar包目录验证无链接/绝对或越界路径，查看setup.py：标准distutils setup，纯Python和字典包数据，无定制网络下载逻辑；未执行构建，源码包已清理，其jieba目录源码/数据38,261,173B。仅最大的8个wheel展开+原始模型+声明jieba目录载荷合506,739,865B（不是精确最终安装量，还未计其他25wheel、venv、构建和写缓存等）；不能在当时500MB上限内保证完整独立安装，停止下载模型和安装，不绕过依赖、修改原运行时、裁剪第三方包或装PyTorch。公开API/文件HTTP还出现过暂时TLS断开，未反复推送或拉取整包。
- 可复验小证据 [正式清单](../evidence/funasr-native-preflight-20261224.json)，仅保存官方文件元信息/源包尺寸与已核最大8个wheel的中央目录数值，不含权重/源码归档/依赖/语音。原生Python流水线依赖成本高于预期；下一阶段可在确认纯CPU的官方C++ ONNX运行时配套模型/配置及真实发行总大小后再单独测试，或明确独立Python资源预算后使用同checkpoint。该阶段预检本身没有实际识别结果；其后在新的明确1GiB预算内实际部署运行，见下。

#### 18:49 实际原生 FunASR-ONNX 通过

随后内部研究预算放宽到1GiB（不修改原系统或商业发行范围）。真实下载34个官方PyPI wheel、1个官方jieba源码包共147,965,147B，逐个匹配官方 SHA-256；完整ZIP/源码展开量438,656,438B。jieba本地离线构建wheel，SHA256 36935f0c434a0d3ec09244a69c7dd800eaef497ea08eda80d3c133067e61f86d，使用已存在的构建工具、no-index、no-build-isolation、no-deps，不启动额外下载。绝不在原环境安装；D盘独立venv真实安装35个包，版本读回 funasr-onnx0.4.13 / ORT1.32.0 / NumPy1.26.4 / SciPy1.17.1 / librosa0.11.0 / kaldi-native-fbank1.24.0。35个wheel和1个源码归档部署后全部精确删除；未修改Octop/DSH、原Python/系统安装，未装Torch。单独模型目录的原model_quant/config/am.mvn均正式固定文件SHA匹配。

从经验证的原配置直接读取8359项 token_list，严格按Sherpa发布方的字典生成规则重建tokens.txt，所得bytes与此前已测Sherpa同checkpoint发布tokens.txt **逐字节完全一致**，再保存原生wrapper需要的tokens.json (51,386B, SHA256 af1ac50dae95f5c10101c5aa089bf19ceaf046f0873fe1354e9fc2cd574a9763)。没有改名或假造模型配套；原量化图与Sherpa加元数据图不同但上游关系和原词表已实证。最终本轮独立目录含环境、模型、极小证据实际522,219,358B，低于1GiB，未保留重复依赖/源码/压缩权重。

原生 funasr_onnx.Paraformer 真正CPU推理：device_id=-1、quantize=True、batch1、intra_op_num_threads2，原WAV PCM16经IPC输入；同固定13+7语料manifest/音频SHA，3次独立新进程/每组，每段唯一请求。worker Python级审计拒绝外联、远程模型/导出fallback，不宣称操作系统网络隔离。启动每组前守卫可用RAM≥6GiB，低优先级子进程，无实体麦克风、用户录音、音频生成、硬件动作或远程调用。

| 实际原生指标 | AISHELL-1 13条/173字 | ASCEND 7条/107混合单元 |
|---|---:|---:|
| 错误率 | 6/173=3.47% CER | 13/107=12.15% MER |
| 整段IPC P50/P95（ms） | 210/322 | 246/334 |
| 热态IPC P95（ms） | 322（10条） | 334（4条） |
| IPC RTF P50/P95 | .045/.058 | .054/.065 |
| 冷ready三次（ms） | 8461/5005/4787 | 4656/4980/4271 |
| 独立一条首冻结样本的实际CPU（ms） | 484.375 | 546.875 |
| 同一资源复验峰值 WS/commit（MiB） | 214.8/219.2 | 214.6/219.2 |

首轮20条的CPU/内存采样误取Windows venv启动器而非实际推理子进程（5MB/0ms明显不可信）：保留原20条准确率、真实父子IPC墙钟时延、RTF及冷ready，剔除错误资源字段，绝不作为真实运行内存。之后仅固定每组第一条样本各一次，从实际worker自身的GetCurrentProcess/真实进程CPU读取资源数值；不把这两条重复样本加入准确率，不冒称完整20条资源峰值。复现脚本已改为worker自身取资源，允许原始全量复验及单独--resource-only。证据见 [正式部署与真实测量](../evidence/funasr-native-measurements-20261224.json)，只含官方制品精确信息和去标识统计；原样本和转录不入仓。

本机原生FunASR相较已测同源Sherpa Paraformer（中文5/173、混语13/107；整段IPC P95 1195/930ms）准确性接近，实际本次完整IPC P95显著降低，资源复验也值得进一步验证（测量方式不同，不把2条峰值与20条峰值直接等同）；启动约4.3–8.5s仍需常驻/预热策略。与Zipformer真实流式相比，原生是完整音频识别，并无真实partial或硬件松键/端点结果，不推断真实性能全面领先。原生Python环境实际磁盘成本约522MB，而纯Sherpa Paraformer新模型只约82MB且复用原环境；最终需要权衡安装体积、响应、稳定性、边缘平台与处理链。建议下一阶段同一实际硬件交互先验证常驻原生FunASR与Zipformer流式，不贸然切换已用产品默认。此独立原生运行不属于仍进行的原24h长测，当前未验其24h稳定、断网、硬件及指令误触发。

## 下一步

保留现有Sherpa-ONNX轻量本地推理框架。在真实使用链路优先比较流式Zipformer与整段/常驻Paraformer、小样本混语表现保留SenseVoice作为对照；后续按真实硬件按键、热启动端到端、稳定性、噪声/混语及误触发验证。Whisper暂不作为tiny配置默认，有具体适用目标时可考虑不同尺寸而不是现在无限装模型；FunASR原生pipeline如需VAD/标点/流式能力应独立按真实资源测。尚未明确的商业许可不阻塞内部可用性研究，产品对外分发时再按实际制品审查，不改变当前研究范围。

> 2026-12-24 23:36，Neal 明确 AITalk 仅为两三年前的练手项目，未形成 Demo。本页实测只作为历史权重的可复现对照，不把该旧工程视作产品级基准、推荐选型依据或既有可用实现。当前 OSE 决策仍以统一正式基准、真实硬件及稳定性证据为准。

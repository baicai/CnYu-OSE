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

## 下一步

保留现有Sherpa-ONNX轻量本地推理框架。在真实使用链路优先比较流式Zipformer与整段/常驻Paraformer、小样本混语表现保留SenseVoice作为对照；后续按真实硬件按键、热启动端到端、稳定性、噪声/混语及误触发验证。Whisper暂不作为tiny配置默认，有具体适用目标时可考虑不同尺寸而不是现在无限装模型；FunASR原生pipeline如需VAD/标点/流式能力应独立按真实资源测。尚未明确的商业许可不阻塞内部可用性研究，产品对外分发时再按实际制品审查，不改变当前研究范围。

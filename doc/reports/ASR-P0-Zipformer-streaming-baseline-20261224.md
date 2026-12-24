# P0 ASR 同机流式 Zipformer 首轮验证
日期2026-12-24；同一 Win11 x64 / Intel Core 5 220H 12核16线程 / RAM31.73GiB。仅独立D盘研究，不改Octop/DSH/Tasks源码、不安装运行时、不采集麦克风及私人语音、不执行系统命令、不生成音频。

## 资产锁定
官方转换模型 csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20 固定98590b7ed6443e77b714204da2757d75e1a642f4；原模型卡与Apache-2.0文本均保留。四文件官方HEAD返回同一revision、精确size及etag，实际HTTPS下载后重算验证全部匹配（大件断点续传后最终全文件SHA匹配）。未下载完整仓库、其他模型或官方不明授权样音。
- encoder-epoch-99-avg-1.int8.onnx：181895032B SHA256 8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b。
- decoder-epoch-99-avg-1.onnx：13876452B SHA256 2e3b5ec371f8899ee6acd829fd753ba45772df57a91bdf37cde3136354e7db7d。
- joiner-epoch-99-avg-1.int8.onnx：3228404B SHA256 1ed689c5ed19dbaa725d9d191bb4822b5f4855a39e1ffd28cbc1f340d25b2ee0。
- tokens.txt：56317B，git blob 980dd6cd2d71532898b1eac4a4ac9a91302083b6（与官方ETag一致）。合计199056205B = 189.84MiB。
- MODEL_CARD.md SHA256 b6f9458f4208ae821beaaf11dc983486916a4089a2f3677b40f9ff06ec4e6440（官方git blob 81530df8c89dc7f7e5238112a2c3a5855af43f8d），明确apache-2.0；Apache官方条款 SHA256 cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30。
- 官方固定来源：https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/tree/98590b7ed6443e77b714204da2757d75e1a642f4；原代码https://github.com/k2-fsa/sherpa-onnx；使用说明https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-transducer/zipformer-transducer-models.html。以上不等于完整商业分发批准（训练内部语料和其他依赖权利仍待审）；本次不向客户分发权重。

## 实际方法
复用现有安装 Python3.12.12/sherpa_onnx2.0.1/NumPy2.5.1 CPU双线程，不改原环境及现有worker；独立新Python进程调用OnlineRecognizer.from_transducer，按官方encoder INT8、decoder FP32、joiner INT8组合；greedy_search、16kHz、80特征、关闭自动endpoint、会话明确start/input_finished+decode drain。无补零尾段。
唯一固定语料与TSK82 SenseVoice实际基准完全相同：OpenSLR AISHELL-1（公开Apache2.0，学术研究范围）原测试集合前三个片段，来源：https://www.openslr.org/33 与 https://huggingface.co/datasets/hf-audio/open-asr-leaderboard-multilingual-datasets，固定三个样本SHA与真值见samples.json。每段4.0–4.204秒，独立3段/38参考字符；3次启动，每次轮换6次，实际18次处理参考共228字符，3首次/15热态。20ms PCM16原片段按真实墙钟节奏，通过stdin/stdout JSON传输并逐块处理；保留每次partial变更、最后文本、请求响应/worker处理/CPU、计划节奏迟滞、Windows进程峰值。每次新建流且验证没有上一条文字，另每进程最后一次完全空segment，验证三次均不输出文字。没有麦克风/VAD/断网验证/整机UI/硬件松键，因此所有时延以本测试片段开始或计划结束为锚点。
CER口径与SenseVoice一致，NFKC/casefold/去空白去标点，编辑距离/参考字符；P95采用nearest-rank，小样本不能外推真实总体。

## 实测结果与同机对照
|实际指标|Zipformer streaming（本轮）|SenseVoice原整段（前次）|
|---|---:|---:|
|启动到ready（3次）|1459.496 / 1380.674 / 1417.324 ms|1521.618 / 1175.795 / 1273.208 ms|
|有效请求|18/18，空会话3/3空文本|18/18|
|CER|6/228重复字符=2.63%，独立1/38（同一片段稳定差1字）|0/228，独立0/38|
|片段开始到首个稳定partial P50/P95|1076.16/1406.80ms|不具备partial|
|时间锚点为计划片段结束到最终P50/P95|1.252/2.012ms|未用相同节奏；整段WAV IPC首次P95 354.879ms、热态P95 269.587ms|
|显式finish调用P50/P95|0.325/0.600ms|不适用|
|IPC RTF（排除节奏sleep）P50/P95|0.07529/0.08110|前次整体IPC RTF区间0.04012–0.08442|
|worker处理RTF P50/P95|0.05996/0.06555|未分离worker|
|worker CPU时间 P50/P95|828.125/984.375ms（约4s样本）|未分离CPU|
|最大chunk调度迟滞|27.11ms|不适用|
|模型及词表磁盘|199056205B|239549735B|
|进程峰值working set|308658176B = 294.4MiB|356089856B = 339.6MiB|
|Windows峰值进程commit (PeakPagefileUsage)|793071616B = 756.3MiB|841515008B = 802.5MiB|

## 判断：暂不更改产品默认引擎
- 真实逐块流式和显式结束闭环已验证。由于测试音频结束前已形成最终文本，结束后的响应很快；不能把它当实际物理松键/VAD延迟或硬件业务端到端结果。晚到尾词/更短停顿等尚需扩大样本专测。
- 首次partial与稳定partial在这三条样本均约1秒以上，尚未验证精准语音onset，不能证明300ms目标；当前测试测得片段起点口径P95约1.4s。需要明确真实起音标注与流式模型chunk结构/较小候选的研究，不能通过隐藏初段或使用全句预读宣称达标。
- 资源：相对现有SenseVoice，模型少约40.5MB、WS少约45.2MiB、commit少约46.2MiB，但两者commit仍高于500MiB理想预算。
- 三条固定安静录音只能证明小样本链路可用，不能判断整体哪个更准确、命令正确率98%、普通话CER≤5%的全量门槛。首期 Zipformer 仍是流式候选而非已选定默认；现有SenseVoice保持原样。下一步按原范围补Vosk/其他候选、带起音标注的多样独立语料、真实松键/VAD、断网/24h/资源与错误压力门槛，本轮没有执行。
- 不重跑正常业务或历史数据，不自验，则保持“部分已实测”。

## 可复查证据
- 研究目录 asr-baseline-20261224 下官方文件夹 zipformer-98590b7：四个模型文件、official-manifest.json、MODEL_CARD.md、APACHE-2.0.txt，仅保一份模型；权重不上传Tasks。
- benchmark-zipformer-stream.py SHA256 c9a07ccab604a165f679d01371f9a0a043593e4930197db21f3278b5b0ec6a73，zipformer-stream-worker.py SHA256 6e6acd21a0c72ee28d808cf0c0edf51fec59955cc4287fbf757a3bdb365d2eaf，原始zipformer-stream-results.json SHA256 b77511e8d2c5ddffe44ccc601867a7025ac3f1bf34743f0dd616e4e2441913ff。
- 复现：使用现有本机python -B benchmark-zipformer-stream.py；脚本先校验原官方manifest/三样本哈希，新建独立进程，真实按20ms喂数据；不启动Octop GUI、不下载任何模型/语料、不改变安装。三样本留本地作研究用途，不上传语音，仅上传必要结构化结果与脚本及引用来源。

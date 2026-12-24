# P0 ASR 同机基准第一步：既有 SenseVoice INT8 实际测量
2026-12-24 | Windows 11 x64，Intel Core 5 220H 12核16线程，31.73GiB RAM。仅研究，不改 Octop、DSH 或 Tasks，不执行真实指令，不采集个人语音，不生成音频、不下载任何模型。

## 已确认的候选权重
sherpa-onnx 原生 streaming Zipformer 双语模型固定版本 98590b7ed6443e77b714204da2757d75e1a642f4，发布者权重仓库声明 Apache-2.0，官方项目源码 Apache-2.0，官方文档直接指向的上游模型仓库也声明 Apache-2.0，并标注是原 pfluo 模型的镜像。官方说明模型使用社区贡献的内部训练数据，训练语料完整许可/来源未披露；不得将许可标签等同已经完成所有商业分发审查。固定版本及官方文件指纹证据：
- https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/commit/98590b7ed6443e77b714204da2757d75e1a642f4
- https://huggingface.co/csukuangfj/k2fsa-zipformer-chinese-english-mixed
- https://github.com/k2-fsa/sherpa-onnx/blob/master/LICENSE
- https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-transducer/zipformer-transducer-models.html
官方实际示例 INT8 encoder/joiner + FP32 decoder（并非全INT8）：2023-02-20 encoder 182MB SHA256 8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b，decoder 13.9MB SHA256 2e3b5ec371f8899ee6acd829fd753ba45772df57a91bdf37cde3136354e7db7d，joiner 3.23MB SHA256 1ed689c5ed19dbaa725d9d191bb4822b5f4855a39e1ffd28cbc1f340d25b2ee0，约199MB另加tokens。以上 SHA 为发布者文件页面展示值，未下载复核。对照文件清单 https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/tree/main 。实际冻结时需再次锁定精确文件+tokens+许可、下载后SHA、依赖SBOM和NOTICE，不使用不明第三方转载资产。本次尚未运行Zipformer。

## 已安装运行时、语料与复现边界
- 实际安装 Python3.12.12 / sherpa_onnx 2.0.1 / NumPy2.5.1，安装目录现有独立持久worker，以2 CPU线程、auto语言、ITN开启。安装worker SHA256 9e96776d28712734a1ba0a80c528bfee4b428ac7c9a26f3f566948f28856d077（与仓库HEAD脚本文件SHA不同，测试的是实际安装文件）。
- 已有 SenseVoice int8 ONNX 239233841B SHA256 c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51；tokens 315894B SHA256 f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc，均实际匹配原固定清单。权重精确转换仓2365bae许可尚需补证，仅用于原安装内研究，不新增商业分发。
- AISHELL-1 原始公开研究语音 https://www.openslr.org/33 （Apache-2.0，原页面说明学术用途，本实验仅研究，不涉及再分发）。采用HF Audio官方多语言排行榜数据镜像原test分片最前3行：https://huggingface.co/datasets/hf-audio/open-asr-leaderboard-multilingual-datasets ，仅3条原自然语音。本机API检索源： https://datasets-server.huggingface.co/rows?dataset=hf-audio%2Fopen-asr-leaderboard-multilingual-datasets&config=aishell1_zh&split=test&offset=0&length=3 。下载合计394338字节，无私人/客户数据，无生成语音，实际均16kHz PCM16 mono，4.2039375/4.115/4.0秒。
- 固定音频指纹：row0 46dbc998c9d1d48111267c40741dd3200f2e5bcf4075f8c4c97f4451160dce50；row1 5760c7ace0923a499f605d373011c7aaf658e304a0999a493c63669c756384e1；row2 2c566703c6b1b075568cac56810846a48bb127c740d7a36de66084816035dd42。
- 重启3个独立进程，每进程6请求（1首次、5热态），轮换样本顺序；从完整WAV请求写入到JSON reply读回的墙钟时间，包含编码传输后的IPC及识别，计时前已预编码JSON，不含麦克风采集、VAD、应用处理、UI/真实松键事件或首字流式。无新模型下载、不改安装、所有临时脚本与数据放D盘；测试不证明OS层断网。
- CER：NFKC、casefold、去空白和标点；标准编辑距离/归一化参考字符；3条独立样本仅38字，18条重复请求共228参考字。P95使用nearest-rank；小样本不作总体精度/延迟置信结论。

## 本机结果（实际18/18成功）
|项目|实际值|
|---|---:|
|3次独立新进程启动到ready|1521.618 / 1175.795 / 1273.208 ms|
|3次首次请求 p50 / p95 / max|318.687 / 354.879 / 354.879 ms|
|15次热态 p50 / p95 / max|190.908 / 269.587 / 269.587 ms|
|所有请求RTF区间|0.04012–0.08442|
|归一化CER|0/228重复字符；0/38独立字符，仅3条安静语音|
|worker进程峰值Working Set|356089856 bytes = 339.6 MiB|
|Windows PeakPagefileUsage（峰值进程commit口径）|841515008 bytes = 802.5 MiB|

判读：已安装SenseVoice在此小样本的热态完整WAV请求时间小于500ms，但不能称真实松键P95达标，且没有流式partial；首次启动约1.2–1.5秒。实际峰值工作集低于500MiB，峰值commit高于500MiB，必须同时记录，不能宣传仅占340MB。无压力/并发/噪声/方言/指令/24h/断网测试。保留当前基线，不更改生产；下一步真正固化Zipformer streaming模型并在许可、资源边界下同样对照，再扩大独立样本至原研究方案的规模。

## 原始复现资产（本报告不包含音频，也不转发语料）
同一 D盘研究目录 asr-baseline-20261224：
- benchmark-installed-worker.py SHA256 fbdbde1f3300b6b9f1fe273545ba2accc8b33845b4a1adfe4cea2004364f6fa9；
- baseline-results.json SHA256 66827e7ff62b8356abfd71ee56020659560f8d5ed4bbdfec0ce15d06438dc68a；
- samples.json SHA256 517e3992d9cf155d4f8986524ff4e27475756796113133f2f8fc584865b0e87a。
复现：使用本机python -B benchmark-installed-worker.py，仅访问已安装的只读模型及三个已验证音频文件，输出结果JSON。独立工作量仅此最小验证，不将全部P0同机基准标完成。

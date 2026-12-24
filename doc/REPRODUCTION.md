# 可复现研究说明与资料许可

## 2026-12-24 起：D盘存储硬约束

在 Windows PowerShell 开始每次研究之前运行：

    . D:\code\CNYU-OSE\source\tools\Use-OSEStorage.ps1 -CheckOnly
    . D:\code\CNYU-OSE\source\tools\Use-OSEStorage.ps1

第一行只预检；第二行创建缺失的项目专用目录，并仅设置当前进程/子进程环境，不改 Windows 全局变量。工具检查D盘、现存目录及祖先无reparse point。新模型保存到 $env:CNYU_OSE_MODEL_ROOT\<model-id>\<fixed-revision>，即 D:\models\CnYu-OSE；下载缓存 $env:CNYU_OSE_CACHE_ROOT、临时目录 TEMP/TMP/TMPDIR、新venv $env:CNYU_OSE_VENV_ROOT 均位于正式项目的忽略 data/workspace。工具将HF、Xet、Datasets、Transformers、ModelScope、Torch、Numba、Pip及其他实际常用缓存明确指向D盘，并禁用户site/bytecode。该脚本不是系统级文件防火墙；不允许新工具自行回落C盘，若其真实缓存目录不能确认，先停止该安装/下载。不能把系统已安装Python或Octop runtime搬迁，也不要在其C盘目录写模块；使用进程环境、-B和D盘独立venv。不要全局设置或复制私有凭据/token到新缓存。

新下载必须预先核官方文件大小、版本和SHA，明确D盘目标及空间；下载/构建完成及时清理重复压缩件和临时文件。现有真实模型位置不变：旧共享D研究根有Zipformer/Vosk和固定公开语料，OSE data/workspace下有Whisper/Paraformer/FunASR独立已测资产；C盘Octop/SenseVoice已安装资产只读，均不重复搬运。下次迁移须实际确认无其他引用且SHA/版本可核，不修改已归档原证据。

脚本中显式模型目录仍须实际位于D盘；对于新Zipformer可设置 CNYU_OSE_ZIPFORMER_MODEL_DIR 指向上述项目专属模型版目录，对于新原生FunASR可设置 CNYU_OSE_NATIVE_FUNASR_MODEL_DIR，不设则精确保留原相对布局。Whisper等既有脚本接受显式MODEL_DIR；输出参数/工作目录一律D盘。需原安装的SenseVoice可只读使用原 CNYU_OSE_OCTOP_ROOT，不能用该目录作新模型/安装/TEMP目标。此变更不改变任何既往实验的模型版本、哈希和结果；历史记录的脚本SHA用于原当时运行，当前脚本增加路径检查属于后续复现规范。

1. 安静普通话采用 AISHELL-1（https://www.openslr.org/33）；中英混语采用 ASCEND（https://huggingface.co/datasets/CAiRE/ASCEND，论文 https://aclanthology.org/2022.lrec-1.788/）。数据集镜像、冻结采样规则及行索引见 `doc/evidence/manifests` 和各 sample-hashes 文件；行索引只对应已公开数据集，不提供说话人、样本文本或原音频。仅在许可确认、独立授权用途及存储容量满足后由复验人员取得官方语料，自行构建本地 `samples.json`（原脚本要求 file、row_idx、sha256、text，以及针对分层样本的本地匿名标识）。使用本地哈希确认 WAV 单声道、16kHz、PCM16；不要将文字音频上传仓库。模型版本和真实 SHA 见对应manifest、报告及 zipformer-actual-sha.json。
2. Windows Python 3.12，现有 Octop 便携 Python / sherpa_onnx 原安装作为研究运行时，原本机版本及模型文件哈希在报告。脚本接受环境变量 `CNYU_OSE_OCTOP_ROOT` 指向已授权现有运行时根目录，默认保留历史 `~/.octop-demo`；不安装额外软件、不下载权重。Vosk 通过官方 C ABI 0.3.45；未批准完整依赖/训练来源商用分发。Apache-2.0文本是上游许可证证据，非本项目或全部资产统一分发授权。
3. 复现脚本原始相对布局保留于 `source/benchmarks/`。脚本会在执行目录写原始结果或临时运行记录，**不直接在跟踪源目录运行**。复验时将必要脚本按相对布局复制到独立、忽略的 `data/workspace/`（包括 aishell-stratified、ascend-mixed、vosk 等目录）；再在该本地目录根据公开来源/版本和 SHA 放置获许可的本地模型、运行时、样本清单和 WAV。模型文件、native-runtime、tokens.txt、samples.json、原始结果始终忽略。正式研究保留原运行资产位置，旧24h已保护停止但仍有复现引用，不重复复制或删除。示例对于完成准备的数据目录，可运行 `python data/workspace/benchmark-zipformer-stream.py`、`python data/workspace/aishell-stratified-20261224/benchmark-zipformer-stratified.py`，按 README 选择现有单一路线；不要同时启动长时soak。原脚本严格输入资产SHA或Git blob hash核对，`zipformer-actual-sha.json`补充本机实际SHA256，不将 ETag 当SHA。
4. `python source/benchmarks/hardware-timing-20261224/parse_timing.py --self-test` 仅校验统计程序（合成时间戳不是实测硬件），实际文件仅接受独立授权试验日志。生产或既有私人日志禁止读取；统计不复制文本、身份、设备或路径。
5. `doc/evidence/import-manifest.json` 逐个记录原报告/脚本SHA256及导入仓库SHA256。部分报告本地路径脱敏，脚本 runtime 根目录参数化，故两列可能不同；聚合只保留严格数值，排除原始配对记录和转录。正式语音数据/模型的后续迁移另核活动进程、许可证和存储预算。

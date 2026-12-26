# CnYu OSE · Offline Speech Engine Research

独立离线语音技术研究工程。正式本地根目录为 `D:\code\CNYU-OSE`，仓库 `https://github.com/baicai/CnYu-OSE.git`；唯一主线 main。本项目优先 Windows ASR，后续评估音频前处理、KWS/意图、离线 TTS、跨平台、资源管理及统一 SDK。不变更 Octop/DSH 或其他生产系统的当前默认引擎，不将研究结论冒充产品验收。

- [37项研究规划](doc/RESEARCH_PLAN.md) · [CnYu Tasks 项目](https://demo.cnyu.net/projects/prj_ceae0480d7404d2e883dd5fb)
- [实际研发状态](DEVELOPMENT_STATUS.md)
- [报告](doc/reports/) · [脱敏汇总与版本证据](doc/evidence/) · [许可证](doc/licenses/)
- [复现方法与本地数据边界](doc/REPRODUCTION.md) · [研究脚本](source/benchmarks/)

仓库仅存受审核的研究文档、代码、聚合结果、公开来源及散列。模型权重、运行时、音频、原始转录、原始结果、实时 soak 日志、凭据和临时文件全部排除。原24h任务已因资源保护提前结束，真实终态见研发状态和报告；不自动恢复，也不迁移或复制其他工程依赖。

## 本机存储（Windows，D盘）

- 新模型唯一项目目录：D:\models\CnYu-OSE。与已有 D:\models\ollama 独立、不共用目录、不重复下载同一制品。
- 项目数据/复现样本/原始结果：D:\code\CNYU-OSE\data\workspace；下载和第三方缓存位于 _cache；TEMP/TMP 位于 _tmp；新隔离 Python 环境位于 _venvs。全部为 Git 忽略目录。
- 每次新研究在 PowerShell 中先 dot-source D:\code\CNYU-OSE\source\tools\Use-OSEStorage.ps1，确保进程与子进程的缓存、临时目录、模型根均在D盘；使用 -CheckOnly 仅预检路径。禁止把测试文件、模型、缓存或venv写入C盘。原C盘已安装的Octop/SenseVoice/runtime可只读复用，禁止迁移、修改或删除。
- 当前已实测模型仍保原D盘路径（历史复验脚本正在引用），及已安装C资产只读。未为目录调整重复复制大文件。新模型直接放新项目模型目录，最终按实际SHA和版本管理。详见复现规范。

## Windows capture reliability
Launch `D:\code\CNYU-OSE\source\tools\Start-MicrophoneWindow.ps1` for explicitly selected local audio input. If device release is delayed, the UI says it is still releasing, remains responsive, prevents a second capture and only completes close after the SDK returns. This is a safety behavior, not a guarantee that a hung driver will recover. [Regression proof](doc/reports/ASR-P2-Capture-release-ownership-20261227.md).

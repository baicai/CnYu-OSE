# OSE P0 真实远场会议自然轮换语音小样本（2026-12-25）

## 来源、许可与固定输入

- 公开原数据由 AISHELL-4 / Beijing Shell Shell Technology Co., Ltd 提供，官方 [OpenSLR SLR111](https://www.openslr.org/111/) 标注 CC BY-SA 4.0；作者 [Interspeech 2021 论文](https://www.isca-archive.org/interspeech_2021/fu21b_interspeech.pdf) 说明真实8通道会议录音及语音活动/转录。发布者 [AISHELL 官方 HF 文件](https://huggingface.co/datasets/AISHELL/AISHELL-4/tree/c059452/test) 元数据 Apache-2.0 与原数据许可不同，采用更严格的原数据 CC BY-SA 4.0，不按代码许可证推断音频权利。不对外再分发原录音或其摘取片段。
- 先按 test/wav 字节量排序检查最短前四个录音的公开 TextGrid。按最早能够覆盖多人真实连续轮换且有完整干净转录的时间段选择 `S_R004S02C01`，冻结8.32899–28.51897秒的7条完整标注、5位轮换说话人。先验检查发现短于1.5s的第六条遗漏，尚未下载音频、未跑模型便将同窗口所有完整标注纳入；无交叠、无遗漏的有字标注、无需猜主讲人。未从模型结果选择片段。原始发布者固定 revision `c059452`，同名文件位于 test/wav 和 test/TextGrid。真实 HTTP 206 Range bytes 0–6291455，共6,291,456 B；完整 FLAC 未下。解码验证456305帧、16kHz、PCM16、8通道，切片全部可读；直接读取原始channel0、20.19s，不做混音/增强/音量/补静音/重采样。相同 WAV/PCM SHA及精确时间和标注聚合见 `../evidence/natural-meeting-20261225.json`；不包含姓名、声音、实际转录或模型文本。下载总量低于20MB，原录音摘取和必要公开真值留D盘ignored workspace，非Git对象。

##真实结果（同一段 54 归一字符；单条会议小样本，不是总体排行）

| 现有模型/运行方式 | 字符编辑数/单位 | CER | 真实时延口径 |
|---|---:|---:|---|
| Sherpa-ONNX 2.0.1 / Zipformer INT8，20ms原PCM实时节拍 | 33/54 | 61.11% | 模型启动7668.72ms；首个非空partial900.89ms（不是稳定首字）；末尾finish超原计划音频2.22ms |
| 原生 FunASR-ONNX Paraformer 相同已核INT8权重，既有研究standalone worker | 12/54 | 22.22% | 完整进程（含冷加载、一次识别、退出）7108.69ms；识别CPU2375ms，峰值WS226029568B/commit230801408B；不是暖态IPC、无流式partial |

原 resident 适配器严格只允许既有20份固定研究文件：此次新录音第一次提交被拒，不改原 allowlist 或正式IPC；再用既有独立 benchmark worker 的固定已核权重、禁止网络和D路径保护，仅发送此次已冻结的合法WAV，实际得到上表第二行。两个模型独立串行，起始RAM11.59/11.31GiB；不是双遍流程或产品性能。进程退出。54个单位含按原归一方式保留的非汉字字符；两者分母完全一致。未报告或存储识别正文。

## 同一PCM的现有 Silero VAD 观察

7条发声标注共15.49498s；现有Silero v5.0/Sherpa实际得到7段、检测总时长12.534s，与标注相交12.49499s，漏标注语音3.000s（19.36%），标注外0.039s。6段输入过程中返回、最终1段依赖显式finish。记录所有检测时间区间；起始RAM11.33GiB。不是逐帧置信校准/VAD完整验收，标注外时长也不是按噪声类型定义的误报。

## 工程意义和下一步

现有流式候选在这一实际远场多人轮换小段漏字明显大于原生整句识别；VAD检测出7段却漏约3秒标注语音，尤其短说话人完整性。因此不能仅凭安静普通话准确率或段数一致就替用户提交最终文本。先固定多条不同真实会议/设备/距离和自然背景标签、保同一原始输入与人工真值；将全员转写与指定主讲人跟踪分成两个任务，真正的同时重叠和主讲人目标必须有说话人标注及明确被评价说话人；非重叠的5人轮换不证明排除非主讲人。评价VAD时间交集、漏检、标注外时长、每位说话人错误及源音频延迟，只有明确可用的成熟去噪/说话人模块才做对照；本轮不下载更多模型、不改产品默认、没有训练、没有实际硬件/物理按钮、没有“去噪已达标”。

复现：`source/engine/prepare_natural_meeting.py` 在原D盘既有FunASR研究Python环境运行，参数为 `D:\code\CNYU-OSE\data\workspace\natural-meeting-20261225` （已存在专属ignored目录）；原官方Range与PCM SHA强校验。`source/engine/verify_natural_meeting.py` 同一路径参数后加 `stream` 或 `refiner`，串行执行；`vad` 使用现有Octop便携Sherpa运行时，`PYTHONPATH`原packages，只读该运行时。保8GiB启动/6GiB硬底线、真实模型文件SHA和现有离线网络保护。复写脚本路径仅D原目录，经语法校验；不重跑已取得的同一证据。原素材/私有本地真值均不含于仓库。

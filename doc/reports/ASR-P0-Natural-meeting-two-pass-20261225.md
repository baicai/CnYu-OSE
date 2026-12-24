# OSE P0 真实双遍联动：自然会议同一PCM（2026-12-25）

在原 [真实自然会议小样本](ASR-P0-Natural-meeting-20261225.md) 上做真正单会话联动，不再把独立模型比较视作双遍。发布来源 AISHELL-4 SLR111 / CC BY-SA 4.0、同一20.19秒原自然8通道录音的channel0、5位说话人7条轮换标注（无重叠），固定PCM/WAV及54字符真值均与上轮一致；无新下载、新音频生成、混音、增益、用户声音或模型变更。不上传原录音、转录正文或模型输出。

## 实际单会话链

原共享 `SpeechSession` 已具备流式partial、非可提交draft、整段refiner、带前驱序号唯一final。此次利用原Zipformer worker和同一20ms节拍真实输入；明确finish后把draft公布给同一会话回调，关闭流式worker才启动既有本地独立FunASR benchmark worker。原resident二十文件白名单不放宽。Refiner输入逐字节核对收到的PCM与固定WAV完全一致，按原整句输出 **全量替换** draft，不声称模型融合/热词校正算法，也不自动触发命令。每个partial/draft的replaces链严格单调，只有最终非空final可提交。实际共15个partial、一个非提交draft、一个唯一committable final，缓冲清空、状态结束、两进程顺序退出。真实起始RAM11.63GiB，关闭流式后11.65GiB；Refiner读等待每0.2秒资源guard，45秒超时终止。原本地无网络worker与权重校验保持。

| 同一会话 | 实际结果 |
|---|---:|
| 20.19s/54字符流式draft编辑数 | 33（61.11%） |
| 整句替换final编辑数 | 12（22.22%） |
| 首非空且最终流式前缀稳定 partial | 778.42ms |
| 流式冷ready（在输入前） | 3705.67ms |
| 显式finish→draft | 1.82ms |
| 冷refiner ready / ready→response / 完整进程 | 5245.42 / 1412.48 / 6886.18ms |
| Refiner CPU / 峰值WS / commit | 2000ms / 226373632B / 231260160B |
| 显式finish→唯一final | 7001.16ms |
| 首输入→final（含原20.19s音频节拍和第二遍） | 27192.57ms |

此次实证仅同一单条自然会议、明确顺序冷启动模式。首稳定778ms明显超过建议300ms；7秒最终交付明显超过建议松键500ms。不能把快速draft作为最终提交，不能声称暖双模型低延迟。实际物理鼠标松键未采集。若需要提高可用性，下一阶段可仅在资源允许的受控研究里考察已存在的预热refiner、限定场景的draft/最终选择策略及其真正端到端延迟；在有证据之前不更改产品默认。原自然会议VAD漏检、降噪和主讲人排除仍另需真实多场景、背景/重叠及目标说话人标注，不能以此次全员转写改进替代。

## 保守异常处理与复现

原 `test_session.py` 本轮实际9/9通过，覆盖refiner失败仅终态error、draft公布一次、取消中丢弃迟到结果、空输入及唯一final；这些是状态机单测，不是另一次真实引擎异常注入。该研究执行器的等待超时或低于6.01GiB会终止子进程并由原会话进入error；此次真实成功路径未触发，不声称真实引擎中途取消验收。脚本在D盘、固定WAV/PCM SHA/自然输入、只用原权重与standalone worker：`python -B source/engine/verify_natural_meeting_two_pass.py`（先设TEMP/TMP至专属研究D目录，已完成上一报告的本地样本准备）。小化证据见 `../evidence/natural-meeting-two-pass-20261225.json`。不含实际语音/转录、凭据、个人消息、产品代码或实盘操作。

# Windows 离线 ASR：自然噪声语料选型与真实按键阶段计时（2026-12-24）

## 结论
已有 AISHELL-1 安静普通话及 ASCEND 中英混合的同机三引擎结果，不能外推自然噪声和物理按键。此轮未取得满足“小而可审计、真实自然噪声/远场、原始转录及可明确许可”四项约束的独立样本；未下载大包、未另装模型、未生成声音、未读取原用户日志/录音，故没有新 CER 或实测硬件耗时。优先验证现有鼠标端到端阶段计时，之后在独立批准测试会话中补自然噪声。

## 数据源实证与判定
- AISHELL-5 发布者通过 OpenSLR SLR159 提供 CC BY-SA 4.0、165 参与者的真实车内自然谈话、四路远场和用于对齐的近场录音、TextGrid。Eval1 1.6 GiB / Eval2 1.8 GiB，最小 Dev 1.8 GiB；非语音 Noise 12.4 GiB。官方 https://openslr.org/159 ，论文 https://arxiv.org/abs/2505.23036 。下载整个压缩包超本轮上限；只有厂家演示时不得假定有官方逐片对应转录或许可。挑选合格短片时须保留原具体条件及原许可归属。
- AliMeeting，OpenSLR SLR119：Alibaba Group 发布者说明真实会议，CC BY-SA 4.0，多房间、2–4人、15–30分钟/session，真实转录；Eval 3.42 GB，Test 8.90 GB。https://www.openslr.org/119 。检索到第三方 Hugging Face 近/远场镜像每个近场约65MB、远场长会话，且其卡片标为 CC BY-NC 4.0，与原资源页面有差异；只有 RTTM，不是短片对应文字。不能当作可商用/逐条小样本。
- AISHELL-4 原 OpenSLR https://openslr.org/111/ CC BY-SA 4.0，Test 4.9 GiB；发布者网站 https://www.aishelltech.com/aishell_4 当前显示 CC BY-NC-SA 4.0。许可冲突未澄清，不做内部产品训练/测试素材假定。
- WenetSpeech https://www.openslr.org/121/ 明列视频/播客聚合来源和 CC BY 4.0，但未对任意片段确认具体语音权利或是否夹音乐，转录有弱标/ OCR/ASR，未访问其音频。SpeechIO HF 重新打包版本缺逐条权属说明，不采用。其他声学增强数据不是自然噪声。
- 后续如获得发布者具有可逐片访问的官方子集，固定每种采集条件按发布清单排序的首5个不同匿名会话（无重叠段、2–10秒、明确有转录），不得看模型分数后换样。最多15段/10MB、保留官方引用和本地SHA，三个现有模型同一原波形（仅合法必要的单通道/采样率转码，记录处理），先报告同条件CER、首稳定字、计划结束至最终文本、冷/热内存/CPU，不能把多说话人漏识归为普通单人准确率。已用 AISHELL-1/ASCEND 不重复算为新样本。无权属/转录/下载大小证据就停止，不替换成合成噪声或非授权录音。

## Octop 当前真实源码只读证据
Git HEAD 8262c6bbcb6e79a5c422e540edbfc9d354cc01c2，现有工作树本来有独立未提交/未跟踪改动，本轮没有修改源文件。以下来自该 Git HEAD：
- desktop/src/mouse_bridge.go 150 日志 bridge.key_received(key,action) 是 SDK frame 解码后，非物理开关时间；163 AI key 是唤醒窗口，**不录音**；181 speech down 建 PCM、198 speech up 取出 PCM，200 小于3200字节丢弃；204 WAV 交给 agent，按完整录音发送，不是流式解码。
- desktop/src/mouse_agent.go 156 audio.received，后台 goroutine 启动；177 asr.started，194 asr.result；206 commands.route，214/221 commands.execute_start/ok；224 dictation.sent_to_chat 是广播意图，不是 UI 已收到；241 dictation.insert_ok 是本地输入提交，不能等同目标应用已渲染。
- desktop/src/mouse_offline.go 149 worker.start、182 worker.spawned、203 worker.ready、224 worker.transcribe_started、235–245 真实退出/解码错误/90秒超时；当前 worker 一次完整 WAV，未提供首稳定部分结果日志。
- desktop/src/mouse_debug.go 23–72 写本地 JSONL，RFC3339Nano wall-clock、PID、阶段与 data，2MB滚动；75–90 特定命令可能保存短 command_preview，通用输入只保存长度与hash。本次没有打开现有日志；测试只采新独立专属受控片段，输出只保阶段耗时/数量/成功类别，不导出文本、PID、hash、窗口、路径、设备或历史用户日志。

## 实际可执行验收计划
1. 同一 Windows 主机、相同鼠标 firmware/device/USB方式、同安装版本/模型与线程，不改当前默认模型。仅由同意参与的测试人员在隔离测试环境主动说预定无个人信息的文本；测试数据和日志限定在 D 盘本地，勿录背景人员。禁止真实关闭/支付/外部系统等有副作用指令，用空白离线输入框和无副作用验收命令；测试完成后删除独立原录音，仅保统计。单次讲话2–6秒，至少30个热态试次、10个冷态试次；另分安静/真实环境噪声两组，每组首轮30个相同预声明文本、顺序固定或预先随机，各试次之间等待完整结果，严禁并发/重叠/自动执行。
2. 在真正测试窗口记物理按钮松开和实际目标应用可见文本/命令成功的独立高频时间基准。已有日志没有物理开关瞬间、麦克风首音或 UI paint。需要后续经独立授权的测量工具（例：外部物理按键触点/同步高频摄像与光学可见反馈，明确时钟及误差），或在正式受控工程改动中增加共同时钟 monotonic/correlation_id、SDK callback 入点、音频首/末帧、首稳定 partial、UI 插入确认。当前不修改 Octop 源，不把仅日志阶段说成物理测量。
3. 现有日志可立即拆段：SDK down→capture_start；SDK up→capture_end；up→asr_start；asr_start→result；up→result（宿主可测承诺）；result→command_execute_ok/插入成功/聊天广播；up→terminal。另 worker_start→ready 冷启动、worker_request→result。以既有实际 stage 及同一 PID 按串行试次解析；日志 wall-clock 逆跳、滚动缺段、重叠、失败应分别记异常和失败，不用补值。冷模型标记以当次 worker.start 事件，有效 n 独立；未记录 startup 不代表系统级所有缓存均热。
4. 在真实测试结束后，只把该独立测试日志路径交给 parse_timing.py。它不读取现有日志位置、不保存文本，只输出上述阶段毫秒、冷/热 p50/p95（nearest rank）和完整/拒绝数。合成时间戳自测通过（up→result 500ms, up→terminal600ms；缺最终事件拒绝；command_preview 不输出）；这不是实际硬件耗时。若真实系统产生跨PID链路/并发，停止该解析，使用实际 correlation_id 协议补齐后再验。
5. 预声明判定：物理松键→可见最终输入 p95≤500ms、流式首稳定字 p95≤300ms、指定无副作用命令成功率≥98%；失败/超时/空结果进入总分母，不能只统计完成项。现有阶段日志最多证明 SDK up→应用内部事件，不可替代完整物理指标。当前 installed SenseVoice 是完整录音后解码，不能宣称流式首字。真机验收须另做断网/恢复、有焦点失焦、24h运行、不同硬件连接，不能把同机文件 IPC 或安静样本结果当过线。

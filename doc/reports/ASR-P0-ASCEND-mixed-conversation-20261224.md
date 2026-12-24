# P0 ASR：真实中英混合自然对话同机配对初测
2026-12-24 | 仅内部研究，未改变任何产品默认模型；这是混合语言对照，并非噪声、真实按键或商用验收。

## 合法语料、选样与隐私边界
- 来源：HKUST CAiRE团队官方 ASCEND，https://huggingface.co/datasets/CAiRE/ASCEND ，CC BY-SA 4.0；查询日仓库revision https://huggingface.co/datasets/CAiRE/ASCEND/commit/737e9800ae31be9932ba8464c80366559bd28424；官方论文 https://aclanthology.org/2022.lrec-1.788/ 及 https://github.com/HLTCHKUST/ASCEND 。研究团队事先给予参与者录音和发表说明并取得书面同意，数据为自行采集的中英自然对话人工转录，并非从视频/音乐抓取。保留署名、许可证及其衍生内容分享规则，不转发原音频、不宣称已取得全部权利商业许可。
- 预先声明在test split 1315行，固定十个30行窗口，自offset=500+floor(j*815/10)，只取mixed标签、参考同时有中英文、2–10秒、sports/education/technology主题，避免persona和可识别个人内容；模型未运行前固定。前置元数据审阅排除不完整[UNK]和不必要参与者身份相关内容，均未下载相关语音，不按识别结果替换。网络一次中断后按原顺序仅续一次，最终7条（row667,748,917,989,1081,1153,1247），两位匿名说话人，2.23–6.86秒，957112B、小于10MB。数据集不是独立噪声/口音标签；两位说话人不构成多口音结论。
- 原公开数据rows接口 CAiRE/ASCEND, config=main, split=test, offset=上述行号, length=1。原真值与选中行/ID一致，全部16kHz PCM16 mono，下载后样本SHA冻结；D盘仅留7个必要样本，不上传语音及原对话内容。供项目附件使用的sample-evidence-public.json只含行号、topic、时长、字节、哈希，无说话人ID/原对话文字；原本机复现清单及结果留在D盘。
- 选择规则及其产生顺序证据：sampling-plan.json SHA256 66b04de0eaadc2185fc7bc6678f58ffe32713f670ebdd395898c2dfb199f7e2f；pre-model-selection-amendment.json SHA256 db7d53786b3da6675f343de01191441d9ca8a2babe55054647ff0b7b57d7197c；privacy-selection-audit.json SHA256 432a0f2d69acff71236bf26dd4adc9186b76d7165985076bd50793123b194768。移除含排除行内容的中间元数据，保无正文审计。

## 基准方法与结果
同此前Windows11 x64、Core5 220H、31.73GiB RAM；原安装Python3.12.12、sherpa_onnx2.0.1、2 CPU线程，保同一现有SenseVoice int8权重和上轮已验证Zipformer 98590b7 encoder INT8/decoder FP32/joiner INT8，不下载或安装新模型。各3次独立进程启动、每条仅识别一次、同序分组，7+7成功，流式另有3个空会话均无输出。逐row_id验证同音频、同参考、同分母，无重复/丢失。
- SenseVoice原实际安装worker完整WAV IPC，Zipformer真实20ms逐块PCM IPC、partial、explicit input_finished/drain；后者结束基于计划片段结束而非硬件松键，首稳定partial从clip起点而非人工标注起音，禁用自动endpoint、未测VAD。
- 在模型执行前固定MER混合单元：NFKC、casefold；每个汉字一单元、每个连续英文词（含内部apostrophe）一单元、连续数字一单元，空白和标点不计；编辑距离/混合参考单元数。汉字流和英文词流分别删除另一种语言单元后独立算编辑距离，仅诊断语言识别/分词问题，不能加总为MER或与纯中文CER直接相比。英文缩写拆词敏感（如字母间空格）；不事后调整分词让指标好看。

|真实指标|SenseVoice整段|Zipformer流式|
|---|---:|---:|
|成功样本数|7/7|7/7；空段3/3|
|混合错误率MER（107单位=91汉字+16英文词）|13/107 = 12.15%|27/107 = 25.23%|
|汉字流诊断|4/91 = 4.40%|17/91 = 18.68%|
|英文词流诊断|10/16 = 62.50%|13/16 = 81.25%|
|进程ready，三次(ms)|1398.822/1420.614/1151.932|1427.924/1642.556/1308.589|
|整段WAV IPC P50/P95(ms)|318.616/347.646|不适用|
|首稳定partial，clip起点P50/P95(ms)|不支持partial|754.542/1075.203|
|计划片段结束→final P50/P95(ms)|非同模式|1.263/23.244|
|显式finish P50/P95(ms)|不适用|0.274/22.032|
|IPC RTF P50/P95（不含实时节奏sleep）|0.072/0.100|0.064/0.072|
|worker累计CPU P50/P95(ms)|421.875/656.250|734.375/1078.125|
|进程峰值working set|366174208B (349.2MiB)|309878784B (295.5MiB)|
|峰值commit(PeakPagefileUsage)|858210304B (818.5MiB)|794218496B (757.4MiB)|

P95 nearest-rank，此处n=7接近最大值。混合样本中SenseVoice明显少错误；与之前中文安静配对13条的方向相反。两者英文词流错误较高、只有两位匿名说话人，不以少量样本外推，不得直接选单一模型全场景。Zipformer末尾输出快，但首稳定文字时间仍未证明300ms目标、两者commit超500MiB理想预算。继续保留两者、推迟产品默认切换；合适场景和语言路由需要更广泛真实样本。

## 真实鼠标/按键测点：现有Octop源码只读发现（未实测设备）
Octop HEAD 8262c6bbcb6e79a5c422e540edbfc9d354cc01c2：
- desktop/src/mouse_bridge.go:120 收到SDK PCM16/16000Hz音频并在按键会话内累积，但正常有效帧没有逐帧时间记录；150 bridge.key_received 有speech down/up，181 bridge.recording_started，198 bridge.recording_finished。speech up之后打包完整WAV，AI键是唤醒，不应当成语音按键。
- desktop/src/mouse_agent.go:156 audio.received、177 asr.started、194 asr.result、206 commands.route；desktop/src/mouse_debug.go:40 写RFC3339Nano壁钟、PID、stage，按大小轮转。没有统一utterance ID、独立硬件物理按键时钟、首个稳定partial或音频真实起音标注。
- 下一真实按键基准应先用授权专用测试硬件及非敏感公开clip/自愿测试员（无用户私录），只串行单次语音避免无ID交叉；利用现有日志阶段字段只提取时间差、状态和bytes，不采集文字/设备ID/原声音；speech up SDK事件→recording_finished→audio.received→asr.started→asr.result 可分离现有业务处理速度。SDK事件到宿主不等于物理松键，需要专门外部时间基准或硬件可验证时间戳，不能把它称物理按键。
- 后续获得明确研发范围时在独立实验适配层统一单调钟、一次会话临时ID、首末PCM累计时间、人工语音起点标注，禁用真实指令执行，仅用可控结果接收器；至少冷热各30次、不同片段/短句/按键错配与超时单列。比较各阶段P50/P95，原日志只读不依赖个人使用记录。现场噪声/真实按键/断网/24h仍未做，不修改原应用。

## 证据与复现
D盘本地研究目录 ascend-mixed-20261224，新下载仅7条原始公开语音，未改模型或项目代码。
- sample-evidence-public.json SHA256 1e3ce266336fc98244ce74afb5560da29aae6cd5b609edf10c85a7430ce78c6d；本地samples.json SHA256 4b6e2ff1ed116a81d1002fde09cd5918bc57e3b3f484700340286c2cffd6e305。
- mixed-paired-summary.json SHA256 74eeae13f9c7346c2ca8072c88b6058049e00df4a8f8cceac35a00d26f0b6f3b（逐独立行单元计数及聚合）。
- benchmark-sensevoice-mixed.py SHA256 dd22907e9933633b5c6c2ea2dd05e90b30d5bb775664f16fc173c79409c29aa9；benchmark-zipformer-mixed.py SHA256 da62968cce3c919ffd39bfd384ec77de81e2e41f08f65cee8642db4d0fa56aec；score-mixed-pairs.py SHA256 986700801db29cbee4792c75098d58614d3a1f4585c1b231a0002960bcd616c9。
- 本地原始结果sensevoice-mixed-results.json SHA256 14a10bf72e10aecae7807ba8d466ffa85683ed2c91bae33681936bd93c1a4905；zipformer-mixed-results.json SHA256 0899633c1ab6e7c878bf943875a92cad9ab41879f9c48ee38d32662156ae065b；原始含公开对话转录，留本机，不作为附件转发。
- 复现使用本机python -B依序执行两个benchmark和score脚本；先核样本与既有模型SHA，原安装及应用不动。下一步优先明确授权真实噪声/口音、起音及硬件按键方案，不再重复同小语料。

# P0 ASR：Vosk small-cn 0.22 实测及三引擎同分母对照
2026-12-24 | 本机真实研究，非生产模型切换、非整体商用/硬件验收。

## 正式来源、精确资产与安全边界
- 模型：Alpha Cephei官方清单 https://alphacephei.com/vosk/models ，明确 vosk-model-small-cn-0.22 为中文轻量模型、Apache-2.0，官方链接 https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip 。实际HTTPS HEAD 43,898,754字节、Last-Modified 2022-05-01、ETag 626ecdbc-29dd782；HTTP ETag不是加密校验，未发现发布者SHA，严格记录本次官方HTTPS下载+实际完整长度+本机SHA256 3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba，而不宣称与官方发布hash匹配。模型内README是中文移动模型及SpeechIO结果，不是独立许可证文件，权重许可证据来自官方清单。使用权/依赖和训练来源完整商业分发仍须审查。
- 运行时：PyPI 官方Alpha Cephei https://pypi.org/project/vosk/0.3.45/ ，Windows amd64 wheel 13,997,596B，PyPI发布SHA256 6994ddc68556c7e5730c3b6f6bad13320e3519b13ce3ed2aa25a86724e7c10ac，实际下载SHA完全匹配；该发行无provenance attestation，PyPI标Apache及官方源 https://github.com/alphacep/vosk-api/blob/master/COPYING ，轮内METADATA的License字段为UNKNOWN（不能忽略）。C ABI按照官方固定版本说明 https://github.com/alphacep/vosk-api/blob/v0.3.45/src/vosk_api.h 。
- 两个原官方包在D盘单独下载，预先核路径、不允许绝对路径/跳目录/链接/重复或Windows保留名、限定解压数及大小；仅解出14个模型文件68,292,271B及官方wheel内4个DLL（libvosk及随包3个依赖）+metadata共54,043,381B，合122,335,652B。无pip、无未知额外依赖、不装系统、不改变Octop或Python现有安装；用标准ctypes按官方C ABI调用4个DLL。原始包清单和逐文件SHA保留，基准成功后已重算解出文件hash并清掉两个重复压缩包57,896,350B，只留唯一必要模型/DLL与小证据。源Apache-2.0条款与先前官方Apache文本保留，商业分发需另审依赖/授权，当前不对外分发。
- 本机Windows11 x64、Core5 220H 12c16t、31.73GiB RAM、原安装Python3.12.12。Vosk C ABI使用原生默认线程行为（没有通过API明确设置双线程）；前两轮SenseVoice/Zipformer明确2线程，因此资源差别是本次实际运行配置结果，不是严格相同CPU线程对比或一般化性能定论。

## 同分母真实样本及可复现协议
- 普通话：此前已冻结13个独立AISHELL-1安静录音/12说话人/173参考字，预声明首10/123字；全程复用已存在原样本SHA/真值，不加、不换、不重复旧3条数据。
- 中英混合：此前ASCEND公开授权自然对话7段/2匿名说话人，107混合单元（91汉字+16英文词），复用同一D盘样本和SHA。AISHELL-1原数据Apache-2.0、学术研究，镜像总许可CC BY-NC-SA但子集明确Apache；ASCEND CC BY-SA4.0且研究参与者事先书面同意录音、公开。来源 https://www.openslr.org/33 ；https://huggingface.co/datasets/CAiRE/ASCEND ，论文 https://aclanthology.org/2022.lrec-1.788/ 。不追加任何语料下载，不上传原音频/身份或对话转录。
- 各语料三次独立Vosk新进程；完全同前研究的row id与stride=3分组，每个片段唯一请求，13+7共20次全成功；每进程另空段1个（6/6空文本）。流式20ms PCM16 IPC按实际墙钟节奏，Vosk默认端点如产生最终段就保存并拼接，明确final_result flush、释放session；每次start新识别器，不遗留上条内容。前次Zipformer与SenseVoice接口语义保留不混淆。统计P50、P95 nearest rank；首稳定partial定义为最终结果及后续partial均保留此非空前缀，缺失明确报告；存在处理滞后时按原计划片段结束计入全部积压，不隐藏不及时响应。CPU process_time、原进程峰值working set与Windows PeakPagefileUsage（commit口径），只比较研究worker。
- 普通话统一字符NFKC/casefold/去空格标点CER；ASCEND统一每个汉字或英文词（数字串）作为一个混合单元MER，不用纯字符CER冒充MER。真实配对程序断言三模型的全部row_id集合、无重复和归一化参考一致。HAM/Latin单独流编辑仅诊断，不可相加或与普通话CER直接比较。

## 三引擎配对准确度（小样本事实）
|数据|SenseVoice|Zipformer|Vosk small-cn|
|---|---:|---:|---:|
|普通话预声明首10/123字|10/123=8.13%|2/123=1.63%|12/123=9.76%|
|普通话13/173字|10/173=5.78%|3/173=1.73%|16/173=9.25%|
|中英7/107混合单元|13/107=12.15%|27/107=25.23%|49/107=45.79%|
|中英汉字流诊断91字|4/91|17/91|46/91|
|中英英文词流诊断16词|10/16|13/16|16/16|

Vosk是明确中文轻量模型，不以其混语差代表Vosk全部模型；没有测它的封闭grammar、独立英文模型、其他版本、真实指令准确率。前两模型在安静和混语小样本的优势方向不同，不能选择单一默认全面替换。

## Vosk实际处理计时、资源
|测量|普通话13条|中英7条|
|---|---:|---:|
|成功请求/空会话|13/13、空3/3|7/7、空3/3|
|冷ready(3次，ms)|1099.265/806.688/842.765|856.320/875.434/874.586|
|首非空partial clip起点 P50/P95(ms)|1635.921/2489.196|1543.480/2656.789|
|首稳定partial clip起点 P50/P95(ms)|1681.814/2489.196（12条有、1条无稳定partial）|1765.664/2839.652|
|计划片段结束→final P50/P95(ms)|99.586/1007.079|1194.363/3993.133|
|显式finish IPC P50/P95(ms)|76.838/110.981|321.998/496.644|
|每段最大chunk节奏迟滞P50/P95(ms)|1038.024/1706.414|1360.457/3721.693|
|IPC RTF P50/P95（不含sleep）|0.891/1.236|1.531/2.000|
|纯worker处理RTF P50/P95|0.758/1.099|1.321/1.828|
|CPU累计处理 P50/P95(ms)|2953.125/4609.375|5453.125/7406.250|
|进程峰值working set|181772288B=173.4MiB|228642816B=218.1MiB|
|峰值commit|575115264B=548.5MiB|629673984B=600.5MiB|

- 冷/热分离：普通话首次3个稳定partial P95 2105.980ms、计划结束P95 107.388ms；热态10个（9有稳定partial）稳定首字P95 2489.196、计划结束P95 1007.079。中英首次3个稳定首字P95 2656.789、计划结束P95 3076.280；热态4个稳定首字P95 2839.652、计划结束P95 3993.133。n小P95接近最大值，报告完整真实数据，勿推广。
- 对照同机原Zipformer普通话流式IPC RTF P95 .079、首稳定1714.377ms、计划结束17.125ms；混语RTF .072、首稳定1075.203ms、计划结束23.244ms。SenseVoice原完整WAV IPC普通话P95 448.868ms、混语347.646ms，首partial不适用，不把整段IPC与真实松键等同。Vosk在当前<20ms同步IPC节奏出现明显积压，尤其混语RTF>1未实时完成，不能凭模型小就宣称速度快。理论上异步缓冲/其他frame大小可能不同，未测不得据此改结论。
- 内存方面Vosk比Zipformer普通话295MiB/commit757MiB和SenseVoice351.8MiB/commit819.6MiB小，但Vosk两语料commit仍超过500MiB理想值。模型磁盘也远小于两条原路线；这是明确资源优点，但不补偿识别/时延差。
- 所有首字基于片段起点，不是人工真实起音；所有计划结束不是真实硬件松键或VAD、麦克风、系统命令路由。300ms首字及500ms真松键未证实；24h/断网/实际硬件/命令负样本未验。

## 判断与下一步
三路线真实同机小样本已形成：首选继续 Zipformer流式候选（普通话更低CER、明显快于当前Vosk；首字不达期望），保持现有SenseVoice整段作为对照及混语研究候选（本批混语MER更低；无partial）；Vosk small-cn不进入通用默认/混语候选，若确有小体积封闭指令需求，再通过官方grammar真实测量、误触发/漏触发，与现有路线同分母验收。此次没有grammar结果，不泛化Vosk全部版本。下一步聚焦可获得许可的真实噪声/口音、准确标注起音和物理按键端到端；不再无穷安装模型或加安静数据，不改变Octop/DSH产品。

## 精确复现证据（D盘研究目录 vosk-small-cn-20261224）
- download-manifest.json SHA256 5eedc5c65b3079de9637f1f91e3920c83982fae077e42c2f9bff7d718a0d42c4；extracted-manifest.json SHA256 1f117a8b575b11dfdb5eafb53e39e1b377b74381659389540a60d4dcf24fd890
- three-engine-paired-summary.json SHA256 da0a4af1c5742d26082976bd3c1d1a4b1b27045c4ec402e9f32e245ab2e49d6b（无转录/身份、全部配对统计）；vosk-measurements-no-transcripts.json SHA256 a3b480f59cd2cc6069050764071fd3c6c846645cfa54aad24eba9e5e2897eb5a（20请求原始时延/CPU/内存、偏差、空段及统计，已移除转录/说话人和partial正文）。
- extract-official-vosk.py SHA256 2b7f48ac5649aae16b8d3a49af33088769eb0b724c7930eba959a3103c5b8792；vosk-stream-worker.py SHA256 0296e3ba5aa8834d2029637925ed5efa2ed0a78577fefe18fecc7945770dd115；benchmark-vosk-stream.py SHA256 2a5f4fce1176cc1259061877c572606ac12c4de2cb5961e572333a6aee336bf6；score-three-engines.py SHA256 98659e51a840e81efbf2722d85d5d6778521e48223729ed91bdc4397bbbbf3cc。
- 本地含真实公开转录的vosk-aishell-stratified-20261224-results.json SHA256 4928383999ac089837a64457533e5f0627dd4f688310bbe1e5bdd22107915e34；vosk-ascend-mixed-20261224-results.json SHA256 18ecd1c1cf202d4f3fe36ef104f458a20c34d327fc282b90d9c82ff450e306d8；仅本机保存、不上传。
- 本机复现：python -B benchmark-vosk-stream.py aishell-stratified-20261224；随后相同脚本参数 ascend-mixed-20261224；再 python -B score-three-engines.py。执行前脚本验证已解官方资产所有SHA、固定原样本SHA，一次模型会话完成，不触用户麦克风/指令、不复制模型、无需安装。

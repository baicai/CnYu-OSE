# P0 ASR：13条独立 AISHELL-1 语音的同机配对对照
2026-12-24，阶段性实测；不是整体准确率、硬件松键或商用验收结论。

## 先冻结样本，后运行模型
- 源：OpenSLR AISHELL-1（https://www.openslr.org/33，Apache-2.0，网站注明学术研究用途）；原公开test镜像 https://huggingface.co/datasets/hf-audio/open-asr-leaderboard-multilingual-datasets ，镜像main在查询日为 fe1a37252229ee76ae742d62657bd13be1671ad3；整体镜像卡为CC BY-NC-SA 4.0，AISHELL-1子集逐项说明为Apache-2.0；仅本地研究，不转发音频、不作商用授权结论。通过datasets-server公开rows接口按config=aishell1_zh、split=test、offset和length=1获取原语音和对应真值；总行数7176实证。镜像快照是查询日卡片证据，不冒称rows接口明确支持固定revision；原下载样本逐一SHA冻结。
- 在模型输出前写入 sampling-plan.json（SHA256 1cd156378e7e45691ba65a35bd8e75c7f557b29d70bd502db2ec019d9d5587f4），把7176行按30个等宽行号区间取中点 floor((i+0.5)*7176/30)，读取顺序先 i mod3=1，再0，后2。第一批10条横跨整个split，预定30条、不按模型结果筛选。原3条样本（row0–2）明确排除。
- 真实首10均下载，10个不同说话人；第11行HTTPS握手错误后按同一预定顺序仅续一次，最终前13条成功，第14条2272再次握手失败，即停止。当时两个模型均尚未跑这批音频。实际冻结13条/12不同说话人/1946652字节，远低于10MB上限；2.512–8.912秒，原16kHz PCM16 mono。前10本身保留为预声明均衡子集，不以13相对结果挑选。新独立样本顺序为358,1076,1794,2511,3229,3946,4664,5382,6099,6817,119,837,1554；每行id/原语料文件名/说话人/真值/时长/音频SHA见samples.json。未混入前三段历史数据、生成语音或私人录音。
- 固定13条的samples.json SHA256 c36d177fcda607fb58c8db82718de74d342b2b0ecdfacbc112486ed0030fa45d。源语料仅留本机D盘研究目录，不上传音频。

## 严格同分母方法
本机Windows 11 x64、Intel Core 5 220H 12c16t、31.73GiB RAM；复用安装Python3.12.12/sherpa_onnx 2.0.1/NumPy2.5.1 CPU 2线程及前次已校验的唯一SenseVoice/Zipformer权重文件；不安装/下载任何新模型，不修改Octop、DSH或Tasks。每引擎各3次独立新进程启动，每段仅识别一次，按相同 run index stride=3 顺序分组，各3首次请求与10热态。两模型音频SHA、参考文本、独立row_id集合及归一化真值一致；结果逐条join验证，13+13条无丢失/重复；Zipformer另做3个空段。
- SenseVoice真实安装worker：完整WAV请求→IPC JSON结果，加入Windows GetProcessTimes累计CPU差。
- Zipformer原20ms实时节奏PCM16 IPC→partial→input_finished+drain，记录CPU时间、排除节奏sleep的IPC RTF、首稳定partial及计划片段结束到final；无自动endpoint/VAD、无尾部补零。
- CER统一NFKC、casefold、去标点/空白、编辑距离除以参考字符，P95 nearest-rank，n=13时接近最大值，统计量不能推广。保留每次结果、失败及原始样本映射。首字起点为片段开始而非精确人工起音标注，结束是计划片段结束而非真硬件松键。两种时延属于不同接口，不能当相同真实产品时延。

## 样本真实准确度
|固定集合|独立说话人/字符|SenseVoice|Zipformer|配对逐条结果|
|---|---|---:|---:|---|
|预先声明前10条|10 / 123|10/123 = 8.13%|2/123 = 1.63%|Zip较好4，相同5，SV较好1|
|冻结全部13条（3新增不重复）|12 / 173|10/173 = 5.78%|3/173 = 1.73%|Zip较好4，相同7，SV较好2|

两种固定分母方向一致，Zipformer本小样本字符错误数下降（13条差7字），但样本/说话人有限，无全体显著性或整体达标宣称。不同引擎本身ITN/解码口径差异保留，不能推断单独算法因素。原历史3条0/38与1/38不加入这次计数。

## 阶段性时延及资源实测（13条全部）
|真实测量|SenseVoice|Zipformer|
|---|---:|---:|
|新进程ready(ms，三次)|1456.238/1351.114/1169.518|1291.466/1423.441/1550.823|
|整段WAV IPC P50/P95(ms)|210.925/448.868|不适用|
|首次完整WAV P50/P95(ms)|335.194/417.364|不适用|
|热态完整WAV P50/P95(ms)|192.964/448.868|不适用|
|首稳定partial，片段起点 P50/P95(ms)|不支持partial|1081.329/1714.377|
|计划片段结束→final P50/P95(ms)|未按片段节奏测|1.188/17.125|
|显式finish调用 P50/P95(ms)|不适用|0.254/16.127|
|IPC RTF P50/P95（不含自然播放sleep）|0.049/0.084|0.074/0.079|
|CPU累计时间P50/P95(ms)|406.25/906.25|859.375/1734.375|
|OS进程峰值working set|368865280B=351.8MiB|309358592B=295.0MiB|
|峰值进程提交内存口径(PeakPagefileUsage)|859439104B=819.6MiB|793931776B=757.2MiB|

Zipformer峰值chunk调度迟滞7.65ms、空段3/3输出空文字。预声明首10的敏感性：SenseVoice整段IPC P50/P95 232.062/448.868ms，Zipformer首稳定partial 1080.749/1714.377ms、计划结束1.104/1.495ms，和全部13的方向判断一致；第11–13条中存在单次16ms finish，完整结果保留未排除。

## 决策与后续
1. Zipformer作为流式候选继续保留，真实配对集中比现有SenseVoice的CER低、工作集和commit较低；CPU累计时间较高，且两者commit超过500MiB理想预算。这不是即刻替换生产默认的根据。
2. 流式结束响应快，首字却慢。13条从片段开始到稳定partial P95约1.714s，尚未证明起音到首字300ms；没有实际硬件松键、端点/VAD、真实命令处理，不能称500ms真实松键达标。SenseVoice不具备partial，整段IPC不等于真实松键。不能删除前置等待从而虚增表现。
3. 下一阶段停止无限追加安静语料；另行设计明确许可的噪声、混语/中英切换及标注起音、真实按键端到端、命令与负样本、24h/断网/缓存恢复；同一固定分母逐层测。保持产品代码及当前两模型不变，Vosk、其他模型与完整P0仍未测，不作全部验收。

## 复现与证据
原模型文件仅D盘上一轮唯一一份，未复制。当前目录内样本13条、sampling-plan.json、samples.json、两个运行脚本、两个原始JSON、paired-summary.json；附结构化报告和必要证据，不上传声音。
- benchmark-sensevoice-stratified.py SHA256 3237a9b1060c5389ab53ae76ec692e636bd1e3bb6ed8e99343dfe12734ec7821
- benchmark-zipformer-stratified.py SHA256 bb4ebf2850a5d590b5b2c71e657b8dc7e44f982093e4d77dbe6738dbce2a90de（沿用上级zipformer-stream-worker.py SHA256 6e6acd21a0c72ee28d808cf0c0edf51fec59955cc4287fbf757a3bdb365d2eaf）
- sensevoice-stratified-results.json SHA256 66c686a911ecab49ac68a6efa8a8e0d168a77cc134fbcb9aef759a3344e035a8
- zipformer-stratified-results.json SHA256 01e0bdeb2dc758ae53188c11b64824c3df53276f3c51325b41acbf958a01a6b6
- paired-summary.json SHA256 7843e9769129f9df7f533a06808ef346e4beb3092c4db38810e59054fbc43852
复现用本机python -B benchmark-sensevoice-stratified.py、python -B benchmark-zipformer-stratified.py，脚本读取本地固定语音SHA及既有模型，禁止修改原安装或调用真实麦克风/系统命令。原始结果可按row_idx关联，共173参考字，统计不依赖重复样本。

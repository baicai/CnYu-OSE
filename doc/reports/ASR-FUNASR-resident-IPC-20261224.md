# 原生 FunASR 常驻预热与 Octop JSONL 接口研究实测（2026-12-24）

目标：在既有真实FunASR ONNX整段准确率/时延研究基础上，验证本地常驻预热、连续请求、失败隔离与重启接续，避免新HTTP服务或新执行平台。对应离线语音首期可用性/跨平台SDK研究。仅研究原公开固定20样本中的4条，不是新准确率样本、硬件按键实测或生产替换。

## 当前实际 Octop 兼容合同（只读源码）

- 原Octop（D:/code/imaohao/octop）desktop/src/mouse_offline.go SHA256 6b55bbc6df0c920cac6de7e95fbcB42665a45f370f478f5782ae94e7c45518fe：持久worker实例由mutex串行控制，启动后读取一行 JSON ready:true，输入逐行 wavBase64，输出 text 或 error；旧Go解析忽略额外JSON字段，UTF-8及替换字符严格拒绝，输出scanner最大64KiB。startup等待45s，transcribe等待90s，超时reset结束原进程，下次新请求才重新启动。普通识别错误不主动重启。
- desktop/native/sensevoice_worker.py 源码SHA256 2a8255b7f73a9f1462700f70eb9edd210bdd65e2427f9d2a515cae4049d81e2d，已装本地portable worker SHA256 9e96776d28712734a1ba0a80c528bfee4b428ac7c9a26f3f566948f28856d077，非同一文件字节；当前可见合同一致。现worker输入16kHz单声道PCM16 WAV，无压缩、100ms以上、45秒以内，非法请求统一recognition-failed，stderr不保存音频/路径。
- mouse_bridge.go 的 speech down 开始采集、up 时产生真实 bridge.recording_finished，短于3200字节（100ms）原业务丢弃，再交agent.onAudio；mouse_agent.go 有 audio.received、asr.started/asr.result/asr.failed、commands.route、commands.execute_start/ok、dictation.insert_ok 等真实业务测点。后续硬件试验可用已有节点，以匿名试验ID、单调时间和数值标识串起松键→ASR排队/完成→提示或插入，避免采集语音/转录/设备ID、避免读取含命令preview的历史私人日志。当前并未执行真实鼠标、操作系统命令或文字输入。

## 最小研究实现

source/adapters/native_funasr_ipc.py：直接按上面JSONL合同复用本地持久推理方案，用已真实校验的 funasr-onnx0.4.13 + ORT1.32.0、同源model_quant/config/CMVN/8359词表、2CPU线程、一次模型载入，原ready/text/error fields保持。研究额外可选 requestId（1–64 ASCII白名单，旧Go忽略附加字段）；无ID旧请求亦真实可用。请求ID用于关联，不是幂等命令或防重放承诺。研究资源从实际worker自身进程读取（不取Windows venv launcher PID）。无HTTP、无端口、无后台自启动、无用户凭据/设备访问，Python审计拒绝连接/远程subprocess。没有OS级网络隔离结论。

研究边界：只接受正式公布的20个原语料SHA-256，调用方只能传WAV bytes，绝不接受文件路径、模型选择或执行命令；未知内容在WAV解析前即拒绝。实际模型路径为启动参数并精确核验四文件SHA；合法样本与输入长度/格式均校验。错误固定字符串，可返回经正则校验的requestId，但不反射错误内容或路径。不是产品worker：实际产品尚需适配真实用户授权录音的数据边界、模型管理和外部worker生命周期；不能直接将研究fixture门禁搬成可用生产录音入口。

## 真实本机E2E

2026-12-24 18:53，D盘已存在原生FunASR独立环境，无任何新增模型/依赖。使用原AISHELL-1和ASCEND固定manifest中每组前两条（公开row 358/1076/667/748），每条两次组成单worker8个成功请求，额外错误恢复、超时重启测试按明确序列执行。旧24小时SenseVoice/Zipformer长测原进程不动；启动前检查可用RAM≥6GiB，研究子进程低优先级、2线程，实际结束时无研究worker持久运行。

| 实际路径 | 本轮实测 |
|---|---:|
| 首次cold ready | 7,719ms |
| 单worker连续8次 | 8/8返回非空合法UTF-8 |
| 7次暖态IPC P50/P95 | 377/921ms |
| 实际worker峰值WS/commit | 223,920,128B / 229,056,512B（213.5/218.4MiB） |
| 5种格式/字段/ID错误 | 5/5统一拒绝，未死进程 |
| 错误后同worker正常请求 | 成功，287ms |
| 人工1ms测试deadline | 实际等待超时，原worker终止确认，不自动重发 |
| 下一新worker cold ready | 5,105ms |
| 不同worker下一新请求 | 成功，832ms |
| 所有已启动实际worker | 确认终止，无后台长跑 |

五项故障：非法JSON、非法base64、空base64音频payload、额外路径字段、非法ID。另独立直接解析普通非音频opaque ASCII bytes，确证未知SHA在WAV解析前拒绝（未生成波形）。本轮空输入是无效payload拒绝，不代表合法自然无声录音、噪声或静音的模型正确行为，无合成音频。1ms为刻意可复现研究客户deadline（并非原90秒业务值），不等自然故障或硬件断线；将原真实worker准确结束后新启动并发送独立新请求，不重放过期请求。旧Go的launcher/child PID区别是后续产品集成真实待验证点。

暖态单次321/334ms的原13+7结果不是每次都能达到的保证。本次真实暖态P95 921ms，6/7暖态≤500ms而1次长尾921ms，冷启动后新请求也达832ms；小n的P95接近最大值。需要真实常驻、并发负载/长时资源、端到端真实按键及误触发验证，不能据单轮平均或低延时挑结果宣布松键500ms达标。两份公开同类数据的重复推理没有产生新增独立准确率（保持原13+7报告）。

## 复验

source/benchmarks/benchmark-resident-funasr-ipc.py 接收 SAMPLE_ROOT、现D盘独立NATIVE_ROOT、忽略的OUTPUT_JSON；真实测试4固定公开样本/8连续请求、5故障同worker恢复、1次超时重启；在已准备精确资产前提下运行，不重复装模型、不读取用户私人数据。测试程序为短时进程，正常及异常路径关闭stdin、按已持有真实worker句柄终止并等待，最后只清自己的launcher树；无开机自启。所有测试证据仅留数值、公开样本索引/SHA和版本；参见 [去转录正式证据](../evidence/funasr-resident-ipc-20261224.json)。本轮不作产品默认切换、实际硬件或24小时新结论。

建议：复用原Octop串行IPC而非重写平台，后续独立受控原生worker常驻预热/生命周期适配 + Zipformer流式在同一真实设备测量，原业务模型缓存/下载、权限、焦点路由、指令安全状态及D/安装目录管理优先保持，正常用户录音路径需单独验收。

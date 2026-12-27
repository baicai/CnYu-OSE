# F8 早松开只撤回录音意图，保留正在准备的模型（2026-12-28）

## 真实问题与候选修复

原版 `956b6bb099ee03f8086016a670aa207a2b8e475c` 的后台预热会在首次 F8 尚未启动采集时被松键动作直接 Cancel。模型加载耗时期间用户短按再试，可能每次把同一加载进程停止，下次重新冷启动。不是识别算法首字延迟，也不是麦克风采集性能结论。

现仅产品预热路径（已有 `start_during_prepare`）中，F8 早松开撤回这一次 capture intent，已开始的同一预热 worker 和 ID 继续准备，到 ready 后仍等待新的明确 F8 或开始按钮；不存在自动采集。冷启动直接 F8 也走同一可撤销门控。控制器锁内原子判断 capture intent 和转换到 recording，`Event.wait()` 被唤醒不代表仍获授权；已撤销时不能在准备完成边界启动采集。启动真正采集后的 F8 松键仍走原 Stop 确认流程。显式 Cancel、焦点离开已撤回的预热、窗口关闭、原内存/超时限制仍正常释放资源。非产品研究控制器保留原早松取消行为。普通开始按钮、唯一 final、手动复制、模型配置与实际麦克风输入接口均未改变。

## 已验证的实际状态行为（非真实模型时延验收）

在原精确 source 的实际本地 Tk 测试中按住/松开 F8，候选新断言失败：`cancelling != preparing`（旧路径真正取消）。候选相同 GUI/state 测试通过：预热期间早松无 source 调用、无最终结果、同一 job/worker 继续准备；再次显式按 F8 仅一次采集及唯一 final。直接冷启动早松、ready/withdraw 边界竞态、显式取消/焦点离开/关闭/内存压力均验证，0未授权 capture。12个模块共48项测试实际分进程通过；原公开 PCM 注入的 F8/手动开始/复制语义、预热超时及原设备释放所有权测试仍绿。这是实际 Tk 控件和控制器状态测试，重量 ASR 由测试替身隔离，不能代替真实模型时延或实际用户/麦克风验收。

真实模型对照脚本 `source/engine/verify_f8_withdrawn_warm.py` 已建立：从固定旧 Git 精确文件（SHA256 校验）和候选路径分别启动实际原本地模型、Tk、同一既有已授权公开 PCM，验证首次早松0采集/0final、再次显式 F8 到 source 的真实 wall time、factory 次数、是否同一 job、唯一 final 和文本 digest 完全一致。独立低优先级单模型工人，既有2线程、D盘临时目录、物理及提交内存启动均需>=9GiB，运行6.01GiB硬门槛。该脚本 AST及固定旧源码SHA已核，**尚未启动真实模型**：本轮物理9.17/提交7.70GiB，后续8.82/7.30GiB均不足门槛。等待其他并行构建完成、资源恢复后仅执行此固定对照一次，不修改/降低资源门槛，不称已实证时延改善。

运行：dot-source `source/tools/Use-OSEStorage.ps1`；在原唯一 D 项目中创建专用 `data/workspace/_tmp/f8-release-prewarm-20261228`，再 `python -B source/engine/verify_f8_withdrawn_warm.py <该目录精确路径>`。原有模型路径、PCM、无真实设备/键盘/剪贴板权限，真实用户需重开本地体验窗后可以验收，当前仍待。

2026-12-28 02:09 CST: admission 11.60GiB physical / 10.33GiB commit. Actual baseline with pinned local model/public PCM/Tk reached every business assertion (early release captured no input; later explicit recording produced one final), but the fixture incorrectly treated asynchronous `WarmRuntime.close()` as synchronous and exited before persisting timing evidence. Candidate arm did not start. The fixture now waits bounded 30 seconds for real model disposal and asserts idle slot/disposal gone, without weakening business or resource criteria. No comparative latency claim or repeat model load this window.

2026-12-28 03:20 CST: actual paired local model run PASS (`0f6fc5e85ef41c022c2ae71ffaad049e2cfb8868`; old fixed source `956b6bb099ee03f8086016a670aa207a2b8e475c`). One baseline and one candidate arm, same pinned Zipformer and public PCM SHA `40d9795f338fe65596f77daf8dac2474231764ad2b8b4d708c03b544adf36680`.

| Actual Tk F8 fixture, same PCM | old | fixed |
|---|---:|---:|
| Early release capture/final count | 0/0 | 0/0 |
| Second explicit F8 click to PCM acquisition source (ms) | 1581.8727 | 0.4472 |
| Factory invocations | 2 | 1 |
| Used original initial job | no | yes |
| Final count / text edit count | 1/0 | 1/0 |
| Minimum physical / commit GiB | 10.43 / 10.16 | 10.54 / 10.36 |

Both final digests exactly `f94742b7a0e4d233e1969fc6be7b3d644f68c99754ebdc7ce6376ac92bf09609`, both arm stderr empty, actual asynchronous model disposal completed. Evidence `doc/evidence/f8-intent-prewarm-actual-20261228.json` SHA256 `37ac99570963c08aa47cd7f54c32ae5835f7ad4a6b0796583b48c2fd282ebe09`. These are single paired source-call delays after the candidate has warmed; not physical microphone capture latency, first text latency, overall ASR latency or a percentile/general population estimate. No physical mic, physical key or clipboard access; no model download. Real user microphone acceptance remains outstanding.
Git normalizes raw Windows CRLF evidence to LF; Git blob SHA256 b7962f12f310a6b112730c98f4168a62213bc4995e7824e366f3aaa058b8cfc0 (same JSON values, raw file digest above).

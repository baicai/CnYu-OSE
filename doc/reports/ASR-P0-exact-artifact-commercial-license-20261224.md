# ASR P0 精确模型制品与商业分发许可核查（2026-12-24）

对应 Tasks TSK75。补充此前框架许可及实际基准报告；按已实测文件身份查公开发行信息，不重新下载权重或语料，不代表法律意见、商业批准或新模型选型。

## 结论

| 已实测制品 | 精确权重发行许可 | 商用分发判定 |
| --- | --- | --- |
| SenseVoice 2024-07-17 ONNX INT8 | 发行方 LICENSE 指向 FunASR 模型条款；源模型还有其他许可不同的发行版 | 当前制品暂缓商用打包、代下载或以用户直下载规避；待权利人确认确切版本与使用情形 |
| Bilingual Zipformer 2023-02-20 | 精确 ONNX 发行卡及上游权重卡均标 Apache-2.0 | 具备较清晰的许可候选基础；完成依赖、训练资料来源及分发合规复核后再决定 |
| Vosk small-cn 0.22 | 官方模型表明确此版本 Apache-2.0 | 具备候选基础；需核实解包 DLL、构建来源、通知及训练资料出处 |

三个模型均维持内部研究用途和原测量结论；未批准商品默认模型、商业打包、实际产品接入。框架的 MIT/Apache 许可证不自动覆盖模型权重、训练数据与二进制依赖。

## 1. SenseVoice：确切官方发行与未解决的条款

- 已安装模型来自 [发布目录固定 revision 2365baeacb507f821a0c8120fcee3d484dba7a07](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/tree/2365baeacb507f821a0c8120fcee3d484dba7a07)；model.int8.onnx 为239233841字节，原本机 SHA-256 c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51 与 [发行方文件页面](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/blob/2365baeacb507f821a0c8120fcee3d484dba7a07/model.int8.onnx) 公布 SHA-256 完全一致（本轮只读网页，没有下载权重）。原 tokens.txt 315894字节 SHA-256 f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc 来自既有本机检测，非本轮重新测量。
- 精确发行目录存在 [71字节 LICENSE](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/blob/2365baeacb507f821a0c8120fcee3d484dba7a07/LICENSE)，指向 FunASR 许可。上游 [SenseVoiceSmall Hugging Face 权重卡](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) 亦标 model-license 并指向 FunASR；原转换使用的上游 checkpoint 精确 revision 尚未确认。不能以项目 [SenseVoice MIT 代码](https://github.com/QwenAudio/SenseVoice) 代替权重许可。
- [FunASR MODEL_LICENSE v1.1](https://raw.githubusercontent.com/modelscope/FunASR/main/MODEL_LICENSE) 将权重及衍生物列入范围，第2节允许使用、复制、修改和分享但带条件，包含来源、作者及模型名称归属。第3节有关参考学习的表述、第4节的限制及后续条款的终止与修订、争议条款仍需结合发行方说明确认，不自行扩大其含义。
- [Fun-ASR #99](https://github.com/QwenAudio/Fun-ASR/issues/99) 的项目成员在2026-05-20给过自有模型（含SenseVoice）可商用并保留归属的一般性回复。然而更精确的 [SenseVoice #334](https://github.com/QwenAudio/SenseVoice/issues/334) 涵盖 ONNX INT8 衍生权重、商业应用随包/下载及更新、App Store 与直接用户下载；2026-12-20 项目成员明确重开议题，说明之前回复并非针对许可证权利人的最终确认。12月22日的相关问题仍待确认。不可将一般性回复认作该确切权重版本的明确商业分发授权。
- [ModelScope 官方 SenseVoiceSmall 页面](https://modelscope.cn/models/iic/SenseVoiceSmall) 展示 Apache-2.0；[官方 SenseVoiceSmall-GGUF](https://huggingface.co/FunAudioLLM/SenseVoiceSmall-GGUF) 同样宣称 Apache-2.0，但不能证明这些发行与已装 ONNX INT8 的原始 checkpoint、具体文件和发行权限同一；不将另一版许可追溯套用，不更换已测模型。
- 项目公布的大规模、多语言训练研究说明不是 Small 确切发行训练数据逐项权利清单；未验证完整数据、声音权益/第三方使用限制。内部研究可继续依现有用途；商业制品在取得精确书面许可前不进入发行清单。

## 2. Zipformer：Apache 权重明确，数据来源仍需补证

- 已测 [ONNX 精确发行](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/tree/98590b7ed6443e77b714204da2757d75e1a642f4) 的 [同 revision README](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/blob/98590b7ed6443e77b714204da2757d75e1a642f4/README.md) 明确 Apache-2.0；[上游 pfluo 模型](https://huggingface.co/pfluo/k2fsa-zipformer-chinese-english-mixed) 与其 [镜像](https://huggingface.co/csukuangfj/k2fsa-zipformer-chinese-english-mixed) 同标 Apache-2.0。原已验证 encoder/joiner INT8、decoder FP32、tokens 共199056205字节，文件 SHA/来源见 doc/evidence/zipformer-actual-sha.json 和官方清单。token ETag 是 Git blob 标识，不冒称官方 SHA-256。
- [训练实现 icefall](https://github.com/k2-fsa/icefall/blob/master/LICENSE) 和 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/blob/master/LICENSE) 源代码 Apache-2.0；[官方模型文档](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-transducer/zipformer-transducer-models.html#csukuangfj-sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20-bilingual-chinese-english) 说明社区贡献者使用内部大量数据训练，上游卡有12k_hour配置和 MUSAN启用记录，不能据此确认全部训练数据许可、时长或来源。AISHELL、WenetSpeech 的评估数字不是训练数据清单。 [MUSAN 官方 SLR17](https://www.openslr.org/17/) 标 CC BY4.0，若实际训练使用则需保留归属并核对其他条款。
- Apache-2.0 权重是商业候选的有力证据，分发时仍需保留许可证、适用 NOTICE、来源与修改声明； [Apache 官方条款](https://www.apache.org/licenses/LICENSE-2.0) 也涉及专利许可与终止条件，并不代替数据及第三方权利核查。建议向贡献者确认确切原始 checkpoint、完整训练数据类别/商业使用依据及归属文件，再作产品发行决定。

## 3. Vosk 与运行时依赖

- [Vosk官方模型目录](https://alphacephei.com/vosk/models) 明确 vosk-model-small-cn-0.22、42MB、Apache-2.0（不能据此推断其他模型）。原 ZIP 43898754字节，本机 SHA-256 3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba；服务器 ETag 626ecdbc-29dd782 不是 SHA-256，未发现发行方公布 SHA-256。原下载/解包清单位于 doc/evidence/manifests/vosk-small-cn-20261224；未取得该模型完整训练集清单，模型表 WER 所列数据不能当作训练来源。
- [Vosk API 0.3.45 官方 PyPI](https://pypi.org/project/vosk/0.3.45/) Windows AMD64 wheel 13997596字节，SHA-256 6994ddc68556c7e5730c3b6f6bad13320e3519b13ce3ed2aa25a86724e7c10ac 与原本机记录相符；[API 源许可](https://github.com/alphacep/vosk-api/blob/master/COPYING) Apache-2.0，但原 wheel METADATA 的 License 字段曾呈 UNKNOWN，不能代替包内依赖核证。
- Windows wheel 实际包含 libvosk.dll、libgcc_s_seh-1.dll、libstdc++-6.dll、libwinpthread-1.dll。GNU [libstdc++ 许可说明](https://gcc.gnu.org/onlinedocs/gcc-13.4.0/libstdc%2B%2B/manual/manual/license.html) 涉及 GPLv3 与运行库例外；[winpthreads 源码](https://github.com/mingw-w64/mingw-w64/blob/master/mingw-w64-libraries/winpthreads/src/thread.c) 有许可声明。未证明这些 DLL 的编译版本、精确许可组合及源码/通知义务的履行；不能因为 Python wheel 开源而忽略。
- 原实测 [sherpa-onnx 2.0.1](https://pypi.org/project/sherpa-onnx/2.0.1/) 是已装运行时。 [ONNX Runtime 许可](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) 与 [第三方通知](https://github.com/microsoft/onnxruntime/blob/main/ThirdPartyNotices.txt) 须结合实际构建版本，Python、NumPy、其他原生依赖亦须独立清点。当前未冻结生产安装包完整组件/来源/许可证清单，不能认定发布依赖已审齐。
- [AISHELL-1 SLR33](https://www.openslr.org/33) 有Apache许可标注及学术研究用途描述；[ASCEND](https://huggingface.co/datasets/CAiRE/ASCEND) 为 CC BY-SA4.0。它们是本项目既有评估材料，不证明任何模型训练数据的商业权利；本仓仅保存去标识测量、来源、指纹及复现说明，不含原语音或实际转录内容。进一步商业训练、公开衍生物须另核适用条件。

## 4. 发布前实际工作

1. 先形成精确制品登记：完整版本、官方出处、SHA-256（没有官方 SHA 的明确标为本机 SHA）、代码/权重/训练资料/依赖分别归档许可与来源；针对 SenseVoice 特定 ONNX INT8 获取权利人对商业使用、转换/量化、再分发（包括独立下载、应用更新、离线安装及第三方渠道）的书面说明，Zipformer/Vosk补数据出处和权利声明。
2. 运行时与模型包可结构上分离，采用清晰用户选择及校验；仅对有相应合法分发依据的具体制品开放安装/下载，保留归属、变更与通知，不能用下载步骤规避缺失许可。独立审 Windows DLL/依赖的实际安装包、来源和通知条件；确认后留存可追溯版本。
3. 原准确率、延时、内存和离线稳定性研究独立推进。不得因为某一许可证更宽松就默默替代现有模型；未通过商用许可、完整依赖审查或产品验收，不发商业安装包。上述权利问题是发布门槛而非宣称任何模型本身不可商用。

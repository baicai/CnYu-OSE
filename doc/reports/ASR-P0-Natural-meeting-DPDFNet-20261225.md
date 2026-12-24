# P0 real natural meeting noise enhancement: DPDFNet baseline (2026-12-25)

**Conclusion:** exact baseline DPDFNet can process this meeting in real time on the present Windows CPU, but it did not improve ASR. Preserve the current raw-ASR default; do not equate real-time enhancement or reduced noise with better recognition. This is one natural far-field sample, not a calibrated noise condition and not a speaker-isolation experiment.

## Exact artifact/runtime

Official [Sherpa release speech-enhancement-models](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speech-enhancement-models) asset 374787734, [dpdfnet_baseline.onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/speech-enhancement-models/dpdfnet_baseline.onnx), 8,791,035 bytes, GitHub official digest SHA256 debaf0e8893479fca91b8b4c1eae8db195aa8980ccc9012f5809fde2b738151a verified once directly. [DPDFNet original author code/license](https://github.com/ceva-ip/DPDFNet), Apache-2.0 repo license, retained license SHA c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4. Exact [installed v2.0.1 official Python online example](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/python-api-examples/online-speech-enhancement-dpdfnet.py), source Git blob a8afb2bec9be89151b915a4d8b886a338a54828d. [Sherpa model guide](https://k2-fsa.github.io/sherpa/onnx/speech-enhancement/dpdfnet.html) documents causal model family and native 16 kHz baseline; online attenuation setting remains default (0). GTCRN was not downloaded: official release 535638-byte asset lacks published digest in GitHub API, although upstream repo MIT. No need for another model before this comparison. No commercial redistribution approval asserted.

Model retained only D:\models\CnYu-OSE\dpdfnet-baseline-374787734, official manifest and upstream license. Existing Windows Sherpa-ONNX 2.0.1 same native runtime and original verified Zipformer INT8/FP32/INT8 files, CPU 2 threads, greedy search, endpoint disabled. No runtime install, older models unchanged. Exact DPDFNet config.validate passed, SDK frame shift 160 samples (10ms), 16kHz. Two paths use same in-process original recognizer with separate streams, 20ms pacing; enhancement path routes actual 20ms input through OnlineSpeechDenoiser then directly feeds returned samples to the same ASR and flushes both on explicit finish. Same existing SpeechSession event contract; no product default change, no new microphone, no raw or enhanced audio written/returned. Original and enhanced input to ASR both exactly 323040 samples; output finite check, exactly one committable terminal each.

## Same-denominator actual result

Original public AISHELL-4 S_R004S02C01 channel0 20.19s exact existing WAV SHA d970a80e4c46e4ffd014bb77b0c84f0c26fe3d10bb048b58e6b071804269e255; source [OpenSLR111 CC BY-SA4.0](https://www.openslr.org/111/), five speakers sequential turns, seven complete labeled speech spans, normalized 54 reference units. No overlapping speech in fixed segment, no calibrated SNR label. No new recordings downloaded, synthesized, mixed or normalized beyond original PCM16 conversion to float. Prior original 33/54 CER independently reproduced.

| Actual same-run measure | Raw→ASR | Online DPDFNet→ASR |
|---|---:|---:|
| Character error rate | 33/54=61.11% | 38/54=70.37% |
| Output units |21|16|
| Partial events |15|10|
| First nonempty/stable partial ms |754.97|756.79|
| Clip input start to first ASR audio ms |20.35|23.49|
| Explicit finish to unique final ms |0.042|1.275|
| Planned clip end to final ms |0.508|2.319|
| Total wall ms |20190.51|20192.32|
| Sum ASR calls compute wall ms |962.45|953.70|
| Sum enhancement calls compute wall ms |0|2367.33|
| Enhancement flush ms |0|1.14|
| Final committable event count |1|1|

Enhancement cumulative call wall / source duration ~0.117 (not CPU time alone); integrated actual 20.192s for 20.19s clip, online path kept up on this particular run. Recognizer cold ready 1097.09ms, cold DPDFNet initialization 75.63ms, separately measured and excluded from playback metrics. Process monitored with 200ms watchdog, conservative preflight >=9GiB for two loaded models, minimum available 10.346GiB, hard stop <6.01GiB, peak working set 312172544 B, peak commit 327692288 B (whole process); worker exit0, stderr zero. No persistent background worker, no generated/enhanced audio file, no transcript retained.

The real-time cost is acceptable for this one PC condition, but CER deteriorated by five edits (9.26 percentage points) and partials fewer. Stable first character still nowhere near 300ms; explicit SDK finish timing is not physical key release. Comparable results on natural known-noise and clean/quiet cases are needed before optional ASR enhancement could be enabled; generic denoising, target isolation and VAD are separate decisions. No mandatory enhancement or claim of noise suppression quality without clean reference. [Small measured evidence](../evidence/natural-meeting-dpdfnet-20261225.json), research source/engine/verify_natural_meeting_dpdfnet.py.

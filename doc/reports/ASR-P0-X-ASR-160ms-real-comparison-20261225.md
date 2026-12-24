# P0 X-ASR 160 ms real CPU comparison (2026-12-25)

**Do not replace the current streaming default.** The shorter officially exported acoustic stride did not improve first stable partial on the four fixed clips. It did improve mixed-language accuracy on this small sample, but Mandarin worsened. No physical-key/microphone testing or generalized pronunciation conclusion.

## Verified candidate and method

One download of [official no-punctuation X-ASR Chinese/English release](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-x-asr-160ms-streaming-zipformer-transducer-zh-en-int8-2026-06-05.tar.bz2), 134370008 bytes, SHA256 bdf2c0f2474d34bf479871b0f298c74a6f6bf15f24a492dc5401aa3041811915 matched official API digest. All archive member types, unique names and paths verified before extracting only five exact regular files (INT8 encoder, FP32 decoder, INT8 joiner, tokens and BPE). Candidate supplied test recordings neither extracted nor played, archive scripts never executed. Extracted files/metadata fingerprinted in evidence. Model type zipformer2, T=29, decode_chunk_len=16, vocab_size=5000; strict ready around 300 ms initial feature window/160 ms stride, versus old T39/stride32. Neither is first stable character guarantee.

Existing Windows Sherpa-ONNX 2.0.1 CPU runtime, original worker, 20 ms PCM wall-clock pacing, 16 kHz mono PCM16, greedy, 2 threads, endpoint observation only. Temporary same-drive hardlinks adapt only filenames expected by original worker; no copies, different model metadata clearly recorded. No-punctuation and existing normalization: NFKC/casefold, Mandarin character edit score excluding punctuation/space; mixed Chinese characters + English words/digits. Exactly the prior four public clips via original fixture allowlist/hash, no new audio or real user input. Model installed independently at D:\models\CnYu-OSE\x-asr-160ms-zh-en-int8-2026-06-05; original model untouched. Upstream Apache-2.0 [license](https://github.com/Gilgamesh-J/X-ASR/blob/main/LICENSE), license file SHA c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4 retained with models. Not commercial redistribution certification.

## Actual measured comparison

Prior single-stream endpoint-observation evidence common-engine-stream-endpoint-20261225.json, same four waveform SHA, previous separate run rather than contemporaneous paired randomization. New first nonempty and first stable match on all four; stable prefix must persist across subsequent partials and stream final. Times ms from planned clip start. No hypothesis changed after observing scores.

| Cohort / fixture row | Units | Old stream edits | X-ASR edits | Old first stable ms | New first stable ms | New partials |
|---|---:|---:|---:|---:|---:|---:|
| Mandarin 358 |17|0|2|1079.04|1355.57|15|
| Mandarin 1076 |10|0|1|1080.95|1345.24|9|
| Mixed 667 |13|2|1|440.34|713.57|10|
| Mixed 748 |17|6|4|439.08|690.25|12|

Mandarin CER 0/27=0% -> 3/27=11.11%; mixed MER 8/30=26.67% -> 5/30=16.67%. All four first stable latencies increased, all still >300 ms. Model ready 10638.23 ms versus previous 5870.56 ms; this includes actual process startup/load and is not inference latency. No separately isolated encoder CPU/RTF measurement was performed; do not turn real-time-paced wall duration into compute RTF.

Explicit finish signal to sole final: 0.486/0.602/0.303/62.247 ms. Clip planned end to actual final: 10.56/41.52/256.74/63.19 ms. The much larger third clip-end lag includes processing backlog prior to calling finish; tiny finish time cannot erase that real delay. All finals unique, no automatic endpoint in these four clips; empty input and actual cancel controls emitted no committable final and worker retired. This is SDK replay, not actual physical release latency. Peak working set observed maximum 304635904 bytes, peak commit 318984192 bytes including separate cancel-control worker, not global memory. Hard memory guard 200ms sampled min available RAM 11.38 GiB; both owned worker processes terminated. No dual model, no product defaults changed.

The candidate is retained unpromoted, not discarded or statistically pronounced worse on all Mandarin. Prior warm dual path is separate: 4/4 SDK finish <500 ms but slow first stable. Additional representative cases or alternate runtime decisions must have a concrete hypothesis/measurement goal, not repeat these clips until a desired result appears. See [exact evidence](../evidence/x-asr-160ms-real-comparison-20261225.json) and source/engine/verify_x_asr_160ms.py for reproduction. No raw speech/recognition text in Git.

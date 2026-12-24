# P0 shorter streaming candidate and speaker-isolation release verification (2026-12-25)

## Recommended next bounded experiment: X-ASR 160 ms

The previously tested bilingual Zipformer has a 320 ms decoder stride and approximately 400 ms initial feature window; its measured first stable partial missed 300 ms. A materially shorter **officially exported** candidate exists. [Sherpa X-ASR official model guide](https://github.com/k2-fsa/sherpa/blob/master/docs/source/onnx/x-asr/index.rst) documents Chinese/English transducer streaming exports at 160/480/960/1920 ms. The [same installed SDK tag export script](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/scripts/zipformer-transducer/x-asr/export-streaming.sh) maps milliseconds to chunk_size via ms/20; 160 ms maps to 8. This is model export stride/configuration, not verified first available frame, first stable character or hardware latency. Do not equate nominal 160 ms with <=300 ms stable partial. Do not replace ONNX metadata or change old model's chunk length.

Official release metadata retrieved 2026-12-25 via [GitHub REST asr-models tag](https://api.github.com/repos/k2-fsa/sherpa-onnx/releases/tags/asr-models). Actual no-punctuation asset name has no no-punct suffix:

| Exact archive | Bytes | Published SHA256 |
|---|---:|---|
| sherpa-onnx-x-asr-160ms-streaming-zipformer-transducer-zh-en-int8-2026-06-05.tar.bz2 | 134370008 | bdf2c0f2474d34bf479871b0f298c74a6f6bf15f24a492dc5401aa3041811915 |
| sherpa-onnx-x-asr-160ms-streaming-zipformer-transducer-zh-en-punct-int8-2026-06-05.tar.bz2 | 133898007 | 8a6fca056e1a342546edd78be4d50274e2c01898e7b8ae8fc336f6410319c399 |

Download link: https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-x-asr-160ms-streaming-zipformer-transducer-zh-en-int8-2026-06-05.tar.bz2 . No weight downloaded this round. The original [X-ASR model card](https://huggingface.co/GilgameshWind/X-ASR-zh-en) metadata fetched at revision 689ff18c584d29910da37b6fe904db0c1489c9d1 declares Apache-2.0; [publisher source and deployment](https://github.com/Gilgamesh-J/X-ASR) support bilingual streaming with optional punctuation/casing. Exact archive contains the separate encoder.int8.onnx, decoder.onnx, joiner.int8.onnx, tokens.txt and BPE assets according to tagged export and guide (guide lists approximate component sizes for 480 ms, not measured 160 ms expanded bytes). No commercial redistribution certification implied.

Actual installed Windows CPU sherpa_onnx 2.0.1 OnlineRecognizer.from_transducer exposes tokens, encoder, decoder, joiner, modeling_unit, bpe_vocab, model_type and provider=cpu, 16 kHz/80 features. Same tagged source has X-ASR exporter and example test_onnx_streaming.py. This verifies existing runtime interface matches without requiring a new SDK; exact model load, metadata T/stride, actual provider operations and memory remain unmeasured. Next: one no-punctuation INT8 asset only, verify published SHA, safe extraction under D:\models\CnYu-OSE, inspect exact model metadata and use 20 ms PCM/greedy/2 CPU threads matching prior baseline, RAM startup >=8 GiB and hard stop <6 GiB. Same original four public clips: stable partial, unique final, CER/MER, RTF and memory. Keep product default/model selection unchanged. If load or accuracy regresses, report rather than claim faster deployment.

Other candidate: FunASR native official Paraformer streaming demo [source](https://github.com/modelscope/FunASR/blob/main/examples/industrial_data_pretraining/paraformer_streaming/demo.py) documents 600 and 480 ms input strides (0,10,5 and 0,8,4, 60 ms steps); separate lookahead. No verified smaller supported release here. Existing tested FunASR is offline final refiner, not streaming weights. Whisper remains offline/windowed in our installed configuration. Do not download either for this comparison.

## VoxLock release compatibility correction

The exact [VoxLock 1.2 official release](https://github.com/arbazsiddiqui/voxlock/releases/tag/sherpa-onnx-models-v2) explicitly requires SDK support for all enrollment outputs (sherpa-onnx PR 4120); **installed 2.0.1 takes v1.1.1**, not v1.2. Official compatible [v1.1.1 release tag sherpa-onnx-models](https://github.com/arbazsiddiqui/voxlock/releases/tag/sherpa-onnx-models), commit 08ed37c, source weights revision a50f4e1d, Apache-2.0. Author release notes and GitHub REST independently agree:

| Exact pair | Bytes | Published SHA256 |
|---|---:|---|
| voxlock_enroll.onnx (FP32) | 12476014 | 5d06048c156bb8cd422d29848e6d38fb26a7b39f6f7fd92eccf2a6ed1ce003c6 |
| voxlock_chunk_int8.onnx | 66608910 | df61a9d0062b0adbcf1182302b1eb8b815f15ac47ea4923e8e164c1aff64121d |

Total 79084924 bytes (75.42 MiB). Existing interface exposes the pair + explicit voice sample; release requires exact 3 s reference, 16 kHz, FFT512/hop128, 100 feature frames per chunk, roughly 800 ms feature horizon (not measured wall delay). No weight fetched. Keep this optional research lane separate from short-window ASR: mandatory front-end isolation could hurt first-partial goal; do not adopt silently or auto-enroll louder/first qualifying speaker. Author test call is a simulated mixture, and reference taken from model output; neither meets our natural independent enrollment and overlap acceptance criteria. Do not download them as evidence.

## Real overlapping data acquisition boundary

Original public AISHELL-4 OpenSLR 111 CC BY-SA4.0; prior report names a real 0.716 s labeled two-speaker overlap late in S_R004S01C01 and independent 30.63-44.21 s reference. This round queried eight next-smallest official test TextGrids at frozen HF revision c059452 (S_R003S03C01, M_R003S01C01, L_R004S01C01, S_R003S01C01, M_R003S02C01, S_R003S02C01, L_R004S06C01, M_R003S04C01), only annotation bytes. Strict early <=60 s query required two complete Mandarin intervals >=3 characters each, overlap >=0.5 s, no third labeled span, separate same-target nonoverlap >=3 s enrollment within 60 s. All eight returned no pair under that gate. This is not corpus-wide absence. Their complete FLACs are 247236065-264787277 bytes, not acceptable under 20 MB recording limit.

Potential exact late-segment route is standard authorized HTTP byte range on original public FLAC, using real FLAC SEEKTABLE and validated independent frame decode + sample index. No seek table/range map was verified; arbitrary byte offset or compressed duration ratio cannot establish sample alignment. Early candidate could instead allow bounded prefix range if actual Content-Range, decoder timestamps and labeled full reference/target intervals fit <=20 MB. Otherwise stop, no whole recording or generated/mixed sample. No audio, transcripts, private identities, model weights or new runtime fetched this round.

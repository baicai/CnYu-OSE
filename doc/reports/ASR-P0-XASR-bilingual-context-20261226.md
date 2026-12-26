# X-ASR bilingual terminology context — actual controlled test, 2026-12-26

## Compatibility

The previous seven fixed Chinese context arms on the existing Zipformer did not improve MER (25/107 both). Existing standard FunASR Paraformer lacks the separate contextual bias embedding graph; it cannot be advertised as a hotword-aware model. The existing, non-default exact X-ASR 160ms INT8 export has its own `bpe.model` and token table. Sherpa 2.0.1 OnlineRecognizer API requires a **text** `bpe_vocab` file of pieces and scores, not the binary model. Official SentencePiece 0.2.1 cp312 Windows wheel downloaded to isolated D storage, size 1,054,671 bytes and SHA256 4cdc7c36234fda305e85c32949c5211faaf8dd886096c7cea289ddc12a2d02de, matched exact official PyPI JSON. Its native processor gave 5000/5000 pieces with identical IDs to X-ASR's own token table. Lowercase `smartphone`, `applications`, `business`, `related`, `project`, `memory` all encode as unknown ID4002; uppercase encodes exactly in vocabulary. For example BUSINESS is ID4456, APPLICATIONS [4671,4836,4161,4003]. The generated vocabulary SHA256 87dc17294dc4a7b75568c14722acc16c7a4fde3221510f251061a4e2dfc84be9. Keep user input case normalization model-specific; never substitute another model's token table or silently discard unknown pieces.

## Predeclared targeted test, not blind generalisation

Target terms BUSINESS and APPLICATIONS were chosen from previously authorised public ASCEND corpus reference rows 1153 and 1247; row667 contains neither and is the negative control. A first preflight for a longer phrase was rejected by exact reference count assertion before loading the recognizer; the two single-word vocabulary was fixed before any recognition arms. The target selection is reference-derived, not independent evaluation or actual private professional speech. Existing exact no-punctuation X-ASR INT8 and local Sherpa 2.0.1, modified beam search width4 with same score1.5, cjkchar+bpe, new per-session stream, 20ms PCM real-time feed, two CPU threads, lower-priority worker. Original full waveform SHA and model manifest verified. No fabricated audio, user microphone or external API.

| Public row | Reference units | Baseline edits / caught / extras | Context edits / caught / extras | Baseline / context stable partial ms |
|---|---:|---:|---:|---:|
| 667 (negative) | 13 | 1 / 0 / 0 | 1 / 0 / 0 | 694 / 1345 |
| 1153 | 16 | 3 / 1 / 0 | 3 / 1 / 0 | 1175 / 1192 |
| 1247 | 14 | 3 / 1 / 0 | 3 / 1 / 0 | 1383 / 1465 |

Both arms 7/43 MER (16.28%), 2/2 target terms and zero extra occurrences. All six runs produced one unique committable final, no stderr, initial RAM 10.370 and 10.594 GiB, minimum 10.208 GiB, peak working set 305,872,896 bytes, peak commit 326,533,120 bytes. All context stable latencies exceed 300ms; no accuracy improvement, and latency was worse in this sample. Correct BPE encoding and context invocation are demonstrated for limited English terms, not evidence of better specialised recognition. Do not enable this model or hotword configuration by default or introduce user term storage/automatic learning based on this result.

## Reproduce only under existing resource protections

[Numeric evidence](../evidence/xasr-bpe-context-20261226.json) and `source/engine/verify_xasr_bpe_context.py`. Use `source/tools/Use-OSEStorage.ps1`; prepare exact official wheel into a fresh `data/workspace/_tmp/xasr-bpe-context-20261226/runtime` using pip --no-index --no-deps --target, after independently matching the official SHA. Set session-only PYTHONPATH to that isolated runtime, the existing Octop portable packages and OSE engine folder; OMP/OPENBLAS/MKL=2, offline settings. The script checks two 10 GiB available readings and has a watchdog hard-stop at 6.01 GiB, 130s, no model download. The test-specific wheel, export and temporary result copies are removed after retaining code/numerical evidence; the pre-existing model remains on D. No product inference change.

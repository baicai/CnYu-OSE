# P0 context/hotword compatibility and independent vocabulary coverage (2026-12-25)

**No inference run in this round.** Actual Windows available RAM 5.985 GiB at inspection, 6.038 GiB at follow-up, below 8 GiB startup gate and initially below 6 GiB hard stop. No workers or new downloads. Do not lower threshold or claim hotword recognition improvement without running.

## Mature supported behavior, not text replacement

[Sherpa contextual biasing reference](https://k2-fsa.github.io/sherpa/onnx/hotwords/) requires modified beam search, supports cjkchar, bpe, cjkchar+bpe. Installed sherpa_onnx 2.0.1 was introspected: OnlineRecognizer.from_transducer supports decoding_method, max_active_paths default4, hotwords_score default1.5, hotwords_file, modeling_unit, bpe_vocab, and OnlineRecognizer.create_stream(hotwords: Optional[str]). In exact [v2.0.1 transducer C++ implementation](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-recognizer-transducer-impl.h), per-stream CreateStream replaces slash separators with newline then invokes EncodeHotwords with the configured actual modeling unit and token table; encoding failure is logged and skipped. ContextGraph is initialized/consumed in modified_beam_search, not greedy. Check encoding success rather than silently use a failed or missing list. Per-stream fresh graph, do not carry user terms/shared memory across accounts/tasks. No manual correction, server upload or arbitrary post hoc substitution. [Official example/model API](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/python-api-examples/streaming_server.py).

Old tested Zipformer local official manifest holds encoder/decoder/joiner/tokens, no bpe.model. Eight frozen Chinese terms have all characters in its token table. It can support a deliberately Chinese-only bias experiment (modeling_unit=cjkchar) on mixed speech, but do not fake English word tokenization or infer BPE mapping from other models. X-ASR exact downloaded no-punctuation candidate has its own bpe.model, separate optional future test only; X-ASR did not defeat old model latency/Chinese CER and is not adopted. No need to download a new model.

Existing installed funasr-onnx 0.4.13 local source Paraformer ordinary class has generic kwargs but ContextualParaformer specifically accepts hotwords, builds bias embedding and requires companion model_eb_quant.onnx (or model_eb.onnx) plus contextual acoustic graph. The already measured ordinary quantized Paraformer small directory has only model_quant.onnx, config.yaml, am.mvn, tokens.json: no embedding weights. [Official model zoo](https://github.com/modelscope/FunASR/blob/main/model_zoo/modelscope_models.md) distinguishes contextual Paraformer weight edition; [official ONNX wrapper](https://github.com/modelscope/FunASR/blob/main/runtime/python/onnxruntime/funasr_onnx/paraformer_bin.py) implements separate class. Do not pass a generic hotwords option to basic checkpoint and announce working contextual correction. Full contextual checkpoint evaluation separate scope, not required now.

## Independent frozen vocabulary and actual held-out coverage

Use authors' published [ASCEND LREC 2022 Table 1](https://aclanthology.org/2022.lrec-1.788.pdf#page=2), four independently given topic headings and prompt concepts + Chinese equivalents. The topic taxonomy is independent of held-out utterance references; lexicon frozen before this round's transcript coverage check, no mining reference or model guesses. Canonical JSON term list SHA579446aa8408e60a0f01f9014bfaad7914cbd27af2a512cc390e1ca2ea6845d6, 16 terms, eight Chinese and eight English. The exact words are researcher-defined context terms, not any user's vocabulary; [frozen list](../evidence/hotword-topic-lexicon-20261225.json). Original ASCEND corpus CC BY-SA4.0, prior fixed seven test speech samples already locally permitted. Counting only matching normalized Chinese char/English word spans, not disclosing transcripts or speaker IDs:

| Fixed samples | Reference mixed units | Frozen term occurrences |
|---|---:|---:|
| Row667 | 13 | 1 (Chinese) |
| Row748 | 17 | 0 |
| Row917 | 16 | 0 |
| Row989 | 5 | 0 |
| Row1081 | 26 | 0 |
| Row1153 |16|0|
| Row1247 |14|0|
| Total |107|1|

One positive / six negatives, no English-positive terms. Insufficient for general hotword recall and professional jargon claims. It is nonetheless a valid narrow Chinese context injection smoke-test cohort (all seven, not selecting the apparent positive later). Do not add terms from reference, force injection or optimize score after observing output. No audio or transcription published.

## Next reproducible bounded evaluation (when resources meet gates)

- Old verified Zipformer, exact Chinese eight-term subset, cjkchar encoding and token presence, 20ms mono16k PCM, CPU2, same seven fixed public mixed utterances. Initial RAM >=8 GiB and 200ms watchdog hard stop <6.01. No new weights/audio. Baseline **modified_beam_search** no hotwords, active paths4, versus same model with independently frozen hotwords score1.5 (same decoder settings). Existing greedy performance only historical context; do not attribute beam-search change to bias.
- Prefer fresh stream per utterance, same speaker/voice clips never used to infer user identity. Same conversation lexicon explicitly enabled for all samples including six negative controls. Inspect SDK warnings and fail on skipped words. Record exact event timing first nonempty/stable partial and clip-end/finish to one committable final. Explicit cleared lexicon next request verifies no leakage; no text postprocessing correction.
- Report overall MER denominator107; target occurrence recall (single positive, descriptive only), six negative utterances/94 units false additions of frozen terms relative to reference; compare exact normalized whole-word/phrase occurrence counts (no substring false positives). Record both modified-beam variants and per-clip error changes, no favorable selection. No generalization from one target. English-positive validation requires independent additional natural cohort + correct model-specific BPE, not fabricating transcripts or using private data.
- Long-term context/memory should be explicit user-selected/domain word lists with bounded scores, provenance/namespace/expiry/clear and opt-out; no automatic learning from private conversations or user account sharing. Post-recognition language correction needs separately validated semantic fidelity, not pretend dictionary replacement is model-level hotword bias.

This round proves available APIs and limited held-out coverage only. No product default, account settings or allowlist altered.

### Actual protected attempt at 09:15 CST
Windows initial explicit available readings 11.603 and 11.419 GiB permitted starting the exact predeclared seven-sample modified-beam4 A/B harness (worker low priority and 200ms guard). Actual guard stopped the run before the 190s deadline; at 09:16:08 CST available RAM rebounded to 6.322 GiB, owned worker absent, stderr zero, complete result JSON absent. Because this abort preceded the deadline, resource protection <6.01 GiB fired; exact minimum reading not retained by executed version. No complete accuracy, latency or injection results claimed, no partial data reused. No retry or effect on product. The research script source/engine/verify_frozen_hotwords.py now additionally records any future guard abort reason/reading and drains no unused stdout pipe; those observability edits are post-attempt, not benchmark results.

### 11:17–11:20 guarded retry: deadline, not RAM
Two measured available RAM samples 15.939 GiB at 11:15:48 and 15.963 GiB at 11:16:48 CST (60s), CPU12%, no existing research workers. Ran exact frozen harness once, without changing model/score/beam/fixtures. Actual 190s deadline expired: reason=deadline, observed available 15.627 GiB, monitored min15.396 GiB, three startup samples 15.595/15.460/15.427 GiB, worker retired, stderr0 and no complete result; 11:20:30 no worker and RAM15.493. [Exact abort record](../evidence/hotword-deadline-20261225.json). No per-case output recorded by harness, so no evidence whether decoder cost, startup, API or another internal issue caused this absence. Do not claim hotword metrics or extend the deadline blindly. Next independent diagnosis, if requested, instrument per-stage and per-row progress and one predeclared positive/negative bounded smoke pair without changing beam4/score1.5 and without treating partial runs as the seven-case result.

### 11:48 single known-positive native phase diagnostic: both arms complete
Real RAM 17.518646 GiB at 11:47:00 and 17.414959 GiB at 11:48:00 CST, CPU6%, known OSE worker count0. Same exact original ASCEND row667, 4.56s, WAV SHA 2a1a75f1a57c20dd89077ef2cefa2c0fd948414196a2c2d4732d8e0c35b7e93a, 13 mixed units and one independently frozen Chinese keyword occurrence. No reference terms added. One independent baseline process then (only after success) one independent biased process, same old model, modified-beam4/cjkchar, score1.5, 2 CPU threads, 20ms paced PCM, 60s global arm deadline/10s native step/30s startup step, 32 decoder-call per-drain cap; 200ms watchdog <6.01GiB. Instrumented every native step begin/end, no transcript or audio trace. Both processes exit0 with stderr0, no word encoding warning, terminal final exactly one each.

| Measurement | No hotwords | Frozen 8 Chinese words |
|---|---:|---:|
| Mixed edits / units | 3/13 | 3/13 |
| Reference keyword occurrences caught | 1/1 | 1/1 |
| Additional vocabulary occurrences | 0 | 0 |
| First stable partial ms | 488.45 | 471.36 |
| Clip end→final ms | 45.64 | 45.85 |
| Explicit finish→final ms | 44.48 | 44.46 |
| Recognizer load ms | 3508.37 | 4149.18 |
| Whole owned process wall ms | 10453 | 9750 |
| Decoder calls | 14 | 14 |
| Decoder cumulative/max ms | 999.06/97.75 | 957.63/112.13 |
| Checkpoints begin/end | 1438 | 1438 |

Both accepted 228 chunks with maximum 1 decoder call per drain; all phase checkpoints completed (last get_final_result end, no unfinished phase). Both reached one committable final, no actual thermal/physical key performance measurement. Peak working set max309981184B, peak commit max324689920B, available RAM minimum17.004845 GiB. One positive smoke only: target already caught without bias; no observed recognition benefit or added term in this clip. First stable still beyond 300ms. No negative-case coverage here; do not confuse zero added term in one positive with no false injection. Previous seven-case 190s deadline remains unexplained; this fresh-process 4.56s case provides native phase timings and shows decoder not stuck on this case, not evidence why the earlier multi-clip run failed. Timing includes small instrumentation overhead and different cold starts, not statistical significance. No additional clips run. Exact [aggregate diagnostic](../evidence/hotword-single-diagnostic-20261225.json), research source/engine/diagnose_frozen_hotword_single.py. No product, default, allowlist, new weights or recording changes.

### 12:16 two earliest frozen negative clips: four independent diagnostic arms
External available RAM 17.125GiB at 12:15:14 and 17.068GiB at 12:16:15 CST (61s), CPU18%, known active OSE workers zero. Existing instrumented code restricted to rows748/917 (two earliest untested negative clips), 8 frozen Mandarin terms, old model, modified beam4/score1.5, baseline process then hotword process per clip. Each <=60s, native step <=10s/30s startup, each drain max32, 200ms watchdog <6.01GiB. Exact original waveform hashes verified. All four exit0, stderr0, no encoding-warning, one committable final each, no unfinished checkpoint. No user audio or new downloads.

| Frozen row | Reference units | Mixed errors baseline→hotwords | Extra term occurrences baseline→hotwords | First stable ms baseline→hotwords | Planned clip tail ms baseline→hotwords | Explicit finish ms baseline→hotwords |
|---|---:|---:|---:|---:|---:|---:|
|748|17|4→4|0→0|504.98→501.77|1.53→91.00|0.248→0.284|
|917|16|6→6|0→0|845.95→920.74|69.71→67.47|67.56→64.47|

Two negatives together 10/33 errors (30.30%) both, no added vocabulary occurrence in either. Combined descriptively with prior separate positive-row diagnostic: three of seven cases, 13/46 errors both, one positive caught by both, zero extra observed in two negative cases only. Not complete seven-case evidence, no general hotword benefit/zero false-injection claim, no English-positive or professional vocabulary field test. On row748 extra clip-end lag occurs before explicit finish; don't erase 91ms lag by only quoting finish. Stable first character remains >300ms in all cases. Whole process max 9219ms, maximum native decoder step 321.262ms, per-drain maximum1, maximum process WS310251520B/commit325099520B, lowest available RAM16.635GiB. Checkpoint counts 1004 each row748 arm, 1238 each row917 arm, all completed. Previous combined seven-case deadline still unexplained. [Actual aggregate two-pair evidence](../evidence/hotword-negative-pair-20261225.json). No rerun of positive or remaining four negative cases, no default or allowlist change.

### 12:47 next two earliest frozen negative clips: actual four arms
External available RAM 15.1775 GiB at 12:46:18 and 15.0536 GiB at 12:47:19 CST (61s), CPU4%, known active OSE workers zero. Same instrumented independent processes, frozen rows989/1081 only, no prior row repeated. Same old model, modified beam4/score1.5, 8 frozen Chinese words, original hash-verified mixed public speech. Per-arm 60s/10s native/30s startup, drain cap32, 200ms watchdog floor6.01GiB. Four exit0, stderr0, no hotword encoding warning, one committable final each, no unfinished checkpoint.

| Frozen row | Ref units | Mixed errors baseline→hotwords | Extra terms baseline→hotwords | First stable ms baseline→hotwords | Planned clip end→final ms | Actual finish→final ms |
|---|---:|---:|---:|---:|---:|---:|
|989|5|3→3|0→0|843.57→1033.78|84.52→4.04|0.222→0.236|
|1081|26|0→0|0→0|603.09→690.25|2014.51→1485.39|0.265→0.237|

This pair 3/31 errors both, no extra vocabulary occurrences. Combined descriptively with previous independent 3 rows, now 5/7, MER 16/77 both, one known positive already caught in both, four negatives with no observed term injection. The last two original negative clips remain untested. No generalized benefit claim. Fixed row1081 343 PCM chunks/21 decode calls, total decoder wall6431.61→5174.73ms, max1444.19→422.65ms; clip-end backlog exceeds 1.4s despite tiny actual finish call. Do not confuse SDK final flush with perceived stop-to-text. Other row112 chunks/6 decode, total1051.15→1398.21ms, max243.37→343.83ms. Each arm max1 decode per drain, completed native checkpoints 710/arm on row989 and 2156/arm on1081. Whole process max19187ms, minimum available RAM14.517433GiB, peak WS310726656B, commit325361664B; prior full-cohort deadline remains unlocalized. Different process startups and OS load, instrumented timing only, no significant latency claim. [Exact pair aggregate](../evidence/hotword-negative-pair-2-20261225.json). No raw audio/text, product, default or allowlist changes.

### 13:16 final two negatives and complete frozen cohort readback
External RAM15.8749 GiB at 13:15:34 and 15.6623 at 13:16:34 CST, 60s; CPU1%, known OSE workers zero. Last two fixed clips 1153 and1247, independent baseline then hotword worker, same protected instrumented harness, no earlier five rerun. Four arms exit0, no stderr/encoding warning, one final each; per-arm max22.750s, per-drain max1, checkpoint counts1404/arm row1153 and1480/arm row1247, all finished. Last-pair results:

| Row | Ref units | Errors baseline→hotwords | Extra terms | First stable ms | Planned clip end→final ms | Actual finish→final ms |
|---|---:|---:|---:|---:|---:|---:|
|1153|16|6→6|0→0|1417.83→885.25|4932.30→2.60|0.248→0.152|
|1247|14|3→3|0→0|916.55→842.71|128.55→139.08|0.259→0.165|

Now all seven original fixed samples have completed on both arms. Cross-checked exact seven unique original public speech SHA against the original sample-hash evidence, all 107 reference units, exactly one predetermined positive term and six negative clips/94 units. Fourteen independent fresh-process results in four protected windows, no duplicates; each worker normal exit, zero encoding warnings, final exactly once, no unfinished native phase. Do not claim original failed combined 190-second multi-clip test has been diagnosed; these are split independent processes. Aggregate:

| Measure | Modified-beam4 no words | Modified-beam4 plus eight Chinese terms score1.5 |
|---|---:|---:|
| MER |25/107=23.36%|25/107=23.36%|
| Independently known target word caught |1/1|1/1|
| Negative clips with extra vocabulary occurrences |0/6|0/6|
| First stable ms min/median/max |488.45/843.57/1417.83|471.36/842.71/1033.78|
| First stable >300ms |7/7|7/7|
| Actual planned clip end→final median/max ms |84.52/4932.30|67.47/1485.39|
| Actual planned clip end→final >500ms |2/7|1/7|
| Actual finish-call→final max ms |67.56|64.47|
| Committable exactly-once finals |7/7|7/7|

No CER isolation for mixed-language text, report MER. No observed recognition-benefit or false injection in this one tiny independent vocabulary cohort; one positive is already correct without bias and six negatives cannot prove a general zero false-insertion rate. No English positive and no professional jargon efficacy claim. Latencies descriptive across four separate sessions with OS/runtime cold variability, no statistical speed improvement claim. Some runs significantly accumulated actual clip-end backlog (not visible from short final-call timing); max actual decoder call 1460.34/422.65ms, no per-step time limit violation. All phase records aggregate; actual minimum available memory14.517 GiB, no worker remained. Hardware press/release not measured. Keep raw greedy product default, offer hotword context only as opt-in after proper domain vocabulary/evaluation, do not enable globally. [Final pair](../evidence/hotword-negative-pair-3-20261225.json) and [all seven cross-checked aggregate](../evidence/hotword-full-seven-aggregate-20261225.json); no raw transcript/audio/identity or user secret in Git. Source file diagnostic supports explicit frozen pair selectors only; no model changes.

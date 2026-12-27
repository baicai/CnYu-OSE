# WeNet native dynamic streaming chunk: controlled A/B, 2026-12-27 / 28

## Conclusion

One genuine new structural path: on the **same exact** WeNet INT8 streaming graph, the native SDK can accept the smaller chunk without re-exporting or modifying a model. First actual decoder call reduced from 700 ms to 220 ms PCM. Stable output improved on all four frozen samples compared with the model's own default, but none met the original <=300 ms stable-partial goal. The current original bilingual Zipformer remains the default (Mandarin 0/27 edits, mixed 8/30 vs WeNet 1/27 and 10/30). Do not conflate first decoder call with the first stable emitted text. No generalised accuracy or physical-microphone claim.

### Source and scope

- [Sherpa-ONNX 2.0.1 native model code](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/sherpa-onnx/csrc/online-wenet-ctc-model.cc#L89-L99): length `(chunk_size-1)*subsampling_factor+right_context+1`, stride `chunk_size*subsampling_factor`; `required_cache_size=chunk_size*num_left_chunks`. [Same tagged exporter](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.1/scripts/wenet/export-onnx-streaming.py#L145-L185) exports dynamic feature/cache/mask input time axes, default 16/4. Underlying [WeNet U2++ AISHELL2 configuration](https://github.com/wenet-e2e/wenet/blob/main/examples/aishell2/s0/conf/train_u2%2B%2B_conformer.yaml) enables dynamic chunk training. The author's published chunk4 scores refer to its separate unified model, not this exact INT8 U2++ conversion.
- [Exact publisher revision c2ed0a51e6ce1c8de05a4e72cf83a0570b70b4b4](https://huggingface.co/csukuangfj/sherpa-onnx-zh-wenet-aishell2/tree/c2ed0a51e6ce1c8de05a4e72cf83a0570b70b4b4): `model-streaming.int8.onnx` 49,879,334 bytes, LFS SHA256 `b5bfb4a559b3efa80ff973b55989d897b617ebc533e31ff5c05974fed0103a4d`; tokens 45,912 bytes, Git blob SHA1 `5478d9ad9ee70bc7e1f98a6f003b7f7260b9f1ef`. Actual download and both hashes verified; no other weights, publisher test WAVs, package install or remote model execution. Model metadata `wenet_ctc`, `chunk_size16`, `left_chunks4`, subsampling4/context6, 12 blocks, vocab5235. Publisher card declares AISHELL2 source, but actual ONNX generic `url` points AISHELL1 (the tagged exporter hardcodes that URL despite dataset setting); provenance is not certified beyond the exact publisher export. [WeNet model licensing](https://github.com/wenet-e2e/wenet/blob/main/docs/pretrained_models.md#model-license) follows underlying dataset; [AISHELL2 rights owner](https://www.aishelltech.com/aishell_2) limits free use to academic/noncommercial research unless permitted. Retain as noncommercial research only; no commercial release decision. No licence claim based solely on framework code.

### Real local Windows CPU results

Two separate below-normal native worker processes, Sherpa 2.0.1 exact existing runtime, two CPU threads, greedy CTC, 16k mono PCM16 20ms paced, existing `SpeechSession`, unchanged existing stable-prefix-across-subsequent-partials-and-final definition, same original four public waveform hashes. Default 16/4 vs chunk4/left16 holds 64 encoder frames of history. No physical key or microphone, no text/audio output stored.

| Existing row | Units | Edit count 16 / 4 | Stable ms 16 | Stable ms 4 | First decoder PCM ms 16 / 4 |
|---|---:|---:|---:|---:|---:|
| AISHELL 358 | 17 | 1 / 1 | 1354.85 | 1027.68 | 700 / 220 |
| AISHELL 1076 | 10 | 0 / 0 | 1352.03 | 1186.14 | 700 / 220 |
| ASCEND 667 | 13 | 4 / 4 | 714.52 | 545.78 | 700 / 220 |
| ASCEND 748 | 17 | 6 / 6 | 709.64 | 550.62 | 700 / 220 |

All eight unique committable finals, no stderr, both workers exited 0. Decoder compute RTF 0.0153–0.0219 (16), 0.0358–0.0413 (4); this excludes frontend and PCM wait. Model instantiate wall 288.3 / 403.5 ms (not end-to-end readiness); explicit finish-to-final 0.026–7.04 ms. Peak working set 139,862,016 / 136,953,856 bytes and commit 158,343,168 / 157,376,512 bytes. Two physical/commit preflight readings >=9GiB per arm, 200ms guard min 11.261 / 9.769GiB across both, hard stop6.01GiB and 130s per worker, no resource breach. These are sequential arms, n=4, not statistically representative.

Use existing `source/tools/Use-OSEStorage.ps1`, then `python -B source/engine/verify_wenet_dynamic_chunk.py` with the verified pinned model in D:/models/CnYu-OSE and original authorized sample directory. Output path must be fresh `data/workspace/_tmp/wenet-chunk-ab-20261227`. See [numeric evidence](../evidence/wenet-dynamic-chunk-ab-20261227.json). No model default, business SDK code, device permissions, or latency threshold changes. Next investigate a **native causal bilingual** model whose actual first audio window is <200ms, or a new explicit research arm with documented origin/rights and meaningful independent sample goal, not unsupported further reduction of native config. This experiment proves configuration and resource compatibility, not product acceptance.

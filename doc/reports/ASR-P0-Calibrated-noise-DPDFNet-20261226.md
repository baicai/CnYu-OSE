# P0 calibrated noise enhancement with existing DPDFNet (2026-12-26)

**Conclusion: no evidence to enable this enhancement by default.** Existing causal DPDFNet runs in real time on this workstation and has bounded resources, but the measured clean-reference waveform metrics did not improve. An unexplained output alignment/phase mismatch remains; metrics alone cannot establish perceptual damage or ASR deterioration on these synthetic clips. Do not conflate enhancement measurements with recognition improvement. Previous real far-field meeting CER33/54→38/54 is a separate negative ASR result; preserve original raw-ASR default.

## Exact test
Existing official Sherpa 2.0.1, original DPDFNet baseline 8,791,035B SHA256 debaf0e8893479fca91b8b4c1eae8db195aa8980ccc9012f5809fde2b738151a, no new model/runtime. [Official release asset](https://github.com/k2-fsa/sherpa-onnx/releases/download/speech-enhancement-models/dpdfnet_baseline.onnx), [original DPDFNet Apache-2.0 repository](https://github.com/ceva-ip/DPDFNet), existing [previous natural meeting exact comparison](ASR-P0-Natural-meeting-DPDFNet-20261225.md). Native online DPDFNet, 16kHz mono, 160-sample hop, 2 CPU threads, attenuation_limit_db=0 official default, 320 samples supplied every20ms. Author documents finite model window/roughly10ms ongoing buffering; that is not a guarantee of same-clock sample alignment.

Frozen authorized public AISHELL idx2 SHA40d9795f338fe65596f77daf8dac2474231764ad2b8b4d708c03b544adf36680 (4.667s / 74,672 samples /11 known normalized characters). Clean reference unchanged except explicit common gain if needed (gain=1 in all actual cases). NumPy 2.5.1 random seed 20261226 generates no musical signal: Gaussian broadband plus 64-sample moving-average colored noise, same fixed realization; calibrated full-clip10dB/0dB mixture from clean RMS. Non-real room noise; not a speech overlap or natural noise corpus. Raw and enhanced PCM16 quantized explicitly, monitored saturation; actual model output retained only transiently. No physical microphone, system clipboard, user's sound, recording files or transcript persisted.

## Real measurements and alignment limits
First actual run used original sample clock, all three conditions completed. Input/output exactly74,672 samples. Zero input/output clipping. Measured full-clip clean untouched input numerical epsilon made its raw SNR extremely large (not a finite meaningful comparative SNR), but output metrics around -3.35dB clean/10dB and -3.29dB 0dB. All three had the same best positive correlation lag79 samples within the fixed search ±160 samples. Independent startup memory for ASR **9.99<10GiB** stopped the ASR branch, no recognition run.

To assess obvious timing confound, one lightweight enhancement-only repeat calculated a single fixed lag from the clean control (actual 79 samples ≈4.94ms); applied this to all conditions and compared raw and enhanced against identical overlap of 74,593 clean samples. Also preserved original-clock metrics. This bounded alignment is not an assertion that all internal delay/phase is corrected; correlation projection gain around0.25 even on clean suggests possible residual time/phase difference. No per-noise-case optimization or search for desired score.

| condition | aligned raw SNR | aligned enhanced SNR | aligned enhanced SI-SDR | projection gain | 20ms compute p95 | first returned samples |
|---|---:|---:|---:|---:|---:|---:|
| clean | exact clean input | -1.69dB | -11.65dB | 0.250 | 3.38ms | 24.15ms |
| 10dB full clip | 10.00dB | -1.68dB | -11.60dB | 0.251 | 3.41ms | 23.85ms |
| 0dB full clip | 0.00dB | -1.53dB | -11.31dB | 0.253 | 3.56ms | 23.52ms |

Clean-output RMS gain -0.113dB; noisy output RMS gains -0.114/-0.316dB relative to clean; zero saturation all cases; all sample lengths equal. Actual wall time4.670–4.673s versus4.667s input; lightweight inference kept up on this sample. First run startup RAM10.121GiB/min9.931GiB, peak WS104,083,456B/commit115,228,672B; independent enhancement-only repeat startup10.049/min9.976GiB, peak WS104,607,744B/commit115,695,616B. Both complete worker exit0, hard guard6.01GiB. Repeat explicitly did not retry ASR preflight or load original recognizer.

This evidence establishes actual low resource cost, sample count and clipping behavior, not perceptual or speech quality gains. Given unexplained clock/phase issue, one future focused evaluation on a known timing-alignment control or an independently annotated natural noise condition can verify waveform correspondence before interpreting SNR as distortion. Do not keep repeating synthetic data to select favorable results. ASR before/after remains unmeasured here; raw path stays default.

Evidence:
- [first run](../evidence/calibrated-dpdfnet-20261226.json), SHA256 6057BEA90A26C5D3D967F2F9D33B195B348BC14EDFF0AA04F1FDAE0BC18F5588;
- [fixed small-lag alignment repeat](../evidence/calibrated-dpdfnet-aligned-20261226.json), SHA256 7E8031E2F1EAD76F9B834F2B08CCC34DD3F10DFBD4C3E263EEAA5296F783FCB0.

Reproducer `source/engine/verify_calibrated_dpdfnet.py <new D workspace evidence path> --enhance-only` for lightweight diagnostics (preflight≥8GiB +6.01GiB hard RT monitor); only omit --enhance-only in a later authorized suitable resource window, optional ASR independently gated ≥10GiB, verified original model and fresh utterance streams. No product default change and no model download. 

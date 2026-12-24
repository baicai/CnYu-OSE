# P0 real overlap and target isolation, VoxLock 1.1.1 (2026-12-25)

**Result: do not enable target speaker isolation with this candidate by default.** On one authentic far-field Mandarin simultaneous speech interval, known target transcript recognition went from 5/9 edits to 9/9 edits (empty output) after isolation. The disappearance of an interfering character is not success if all target words disappear. No conclusion about all target isolation systems, other recordings or speakers.

## Authentic bounded source

Original AISHELL-4 [OpenSLR111](https://www.openslr.org/111/) public CC BY-SA4.0 source, frozen [AISHELL/AISHELL-4 test revision c059452](https://huggingface.co/datasets/AISHELL/AISHELL-4/tree/c059452/test), original file S_R004S01C01, 239206836 bytes. Source FLAC 16kHz/8-channel/PCM16 fixed 1152-sample blocks, 37,534,528 samples; original FLAC has STREAMINFO/comment/padding, **no seek table**. Exact HTTP 206 and Content-Range with stable ETag verified. Instead of assuming compressed byte offsets correspond to time, standard original FLAC fixed-block frame index plus CRC8 header and CRC16 frame checks found consecutive frame numbers in strictly bounded Range requests. Each extracted frame's integrity and sample number chain checked, including final complete frame. Subset container STREAMINFO count and MD5 adjusted (original compressed frames untouched; no generated or mixed audio). Original beginning prefix control decoded identical PCM to extracted frames zero and one. Middle subsets independently libsndfile-decoded 8-channel fixed-frame exact sizes and sliced exact sample offsets; original channel 0 only, no gain/resampling/mix. True TextGrid SHA 0cad5eb74526f99cc72e330f83cd59115298c2cadc60eaa71e3102d6d62ec51f. The eight attempted candidate annotations in prior report remain unchanged.

| Data | Source sample indices (half-open) | Encoded frame indices (inclusive) | Exact source Range |
|---|---|---|---|
| Independent 3-second target reference, anonymous ordinal 0 | 490042–538042 | 425–467 | 3242132–3592981 |
| Full target+interferer union | 8057343–8099979 | 6994–7031 | 52405409–52676610 |

Reference is independently selected from the target's nonoverlapped annotation 30.62762–44.20657s, takes first three seconds only. Target 504.04911726966134–506.2487s, nine characters; interferer ordinal 2 503.58391–504.76501089539875s, three characters; actual annotated overlap 0.7158936257s, no other labeled speech in union. Anonymous ordinal is not real identity, no speaker recognition of any private person. Extracted original 42636 PCM samples (2.66475s), reference exactly 48000 samples. Audio requests 3,324,610 bytes in script + 65,536 preliminary metadata probe, annotation query 88,876 bytes = 3,479,022 bytes total, under 20 MB. All source ranges and hashes in preparation manifest. No full recording, generated audio, synthetic mixture, original supplied model tests or identity/phone/mic data. Audio and truth kept only in ignored D workspace; no transcripts/audio published.

## Model and measured isolation

Official [VoxLock 1.1.1 compatible release](https://github.com/arbazsiddiqui/voxlock/releases/tag/sherpa-onnx-models) (not v1.2), original 12,476,014-byte FP32 enroll + 66,608,910-byte INT8 chunk. Official published SHA256 5d06048c156bb8cd422d29848e6d38fb26a7b39f6f7fd92eccf2a6ed1ce003c6 and df61a9d0062b0adbcf1182302b1eb8b815f15ac47ea4923e8e164c1aff64121d; both exact download digests matched. Apache-2.0 release weight license, [source license](https://raw.githubusercontent.com/arbazsiddiqui/voxlock/08ed37c/LICENSE) retained SHA cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30. D:\models\CnYu-OSE\voxlock-1.1.1-sherpa2.0.1 only; no new runtime. Original installed Sherpa 2.0.1, CPU 2 threads, OnlineSpeechDenoiser with explicit verified independent 3s reference path and cfg.validate passed, no stderr or fall-back warning; SDK does not expose independent enrollment outcome, so cannot assert target embedding quality. Do not silently replace selected target with first/loudest speaker. Online 20ms wall-clock PCM feed, flush, exact 42636 output float32 samples and finite validation (not same as original audio), no waveform saved. Then release denoiser and compare same original Zipformer (old official model hashes verified) independently on original vs isolated output with same 20ms pacing/decoder. This is sequential controlled ASR scoring, **not measured integrated online end-to-end pipeline**.

| Metric | Original speech | After target isolation |
|---|---:|---:|
| Recognized units | 7 | 0 |
| Target edit errors / 9 reference characters | 5/9 (55.56%) | 9/9 (100%) |
| Interferer-only reference characters present / 3 | 1/3 | 0/3 |
| Full interferer phrase present | no | no |
| First stable partial | 781.07 ms | none |

Do not interpret character presence as proven speaker assignment. No SI-SDR or isolation quality measure available without clean simultaneous target waveform. Empty ASR output is observed; not proof that samples are silent, or that speaker suppression was correctly directed. Candidate cold ready 4382.65 ms; first audio output 225.00 ms (not stable text); cumulative online calls 13019.93 ms + flush 136.88 ms, total denoiser wall 13201.22 ms for 2.66475 s, compute RTF about 4.89 (not real-time). ASR cold 3112.40 ms. No integrated latency claim. Process peak working set 320000000, peak commit 331493376 bytes, three preflight readings >11.9 GiB, 200ms watchdog minimum 11.567 GiB, owned worker exit0, no fallback warning, no persistent process. No original product settings or allowlist change.

Next research hypothesis must establish whether independent enrollment reference actually contains sufficient far-field clear speech/voice separation and distinguish target loss from noise reduction; no automatic adoption, no repeat same example to seek favorable result. Need multiple predeclared natural overlap references, same single denominator, and a true real-time capable route. Model can be retained unpromoted. Preparation script and evidence demonstrate the general bounded frame-index acquisition technique, not general permission to collect arbitrary speech. No physical key/microphone, no claim 300ms or 500ms target attained.

- [Source extraction evidence](../evidence/real-overlap-source-20261225.json)
- [Measured result](../evidence/real-overlap-voxlock-20261225.json)

# P0 — Truthful idle model readiness (2026-12-28)

## Reproduction

The existing idle slot was considered warm without checking the worker process.
Actual Tk with controlled adapter lifecycle reproduced two failures on previous
main 3da771a: a dead stream was still advertised as ready and not disposed
within the 2-second fixture observation window; a dual-mode refiner exit
left an incorrect fully warm label. Neither condition opens a microphone.

## Repair

Check the retained stream's existing process handle before advertising warm
readiness and before storing a pair. The existing 200ms idle monitor treats a
dead stream as a reason to release the pair, using the same owned disposal
path and preserving the 180s idle and memory limits. No automatic reload or
new background loader. Dual-mode readiness distinguishes a retained stream
without a live refiner; the next explicit start tries the original refiner
startup rather than promising that both models are resident. Healthy warm
reuse is unchanged. No model, configuration or recognition changes.

## Evidence

- Actual Tk baseline: two failing single/dual subcases.
- Candidate: three controlled process cases (healthy stream then exit,
  healthy dual then refiner exit then stream exit, stream-only retained
  in dual mode) passed. Healthy stream stays while refiner is unavailable;
  dead stream and pair close once; no job/capture is started by the monitor.
- 14 isolated unittest processes, 50 tests passed. Existing previous warm
  retention, expiration/pressure/close/take, cold-F8 release, no-audio
  retry, capture ownership, exact PCM meter and final-only copy regressions
  passed; actual readiness fixture then rerun with the third subcase.
- Current actual host read-only snapshot 6.87 GiB physical / 4.91 GiB commit;
  no real model launch (research gate not met). Adapter lifetime controlled
  with injected process handles; no real microphone or user audio.
  Results are actual UI/fixture behavior, not new accuracy/latency metrics.

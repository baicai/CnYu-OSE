# P0 — Explicit no-audio capture result (2026-12-28)

## Actual failure and repair

The existing window indicated that no frames had arrived while recording, but
Stop or F8 release then called final recognition with zero accepted PCM and
replaced that actionable feedback with the generic recognition-failure status.
Actual Tk/controlled capture reproduced this for both gestures: the controller
returned "recognition failed", with zero audio and no final.

A completed live capture with zero accepted bytes now exits before invoking
final recognition, reports a specific no-audio outcome and retains the relevant
device-feedback message. Cancel still wins its race, does not generate a final,
and the existing release ownership rules remain. The status distinguishes this
condition from a driver error, memory protection, and an actual ASR failure.
It does not classify a nonempty low-amplitude recording as empty; no threshold,
model, PCM, VAD, or recognition timing changes.

## Verification

- Exact previous main 6290d807: real Tk button/F8 two subcases reproduced
  'recognition failed' instead of 'capture no audio' (red).
- Candidate: both subcases passed. No final, no copy, no call to model finish;
  source released, a fresh explicit recording with injected PCM starts normally,
  one final and no automatic clipboard copy.
- 13 independent unit-test processes, 49 tests total passed, including previous
  microphone release ownership/45-second limit, F8 cold intent and prewarm,
  public PCM meter identity, memory guard, copy, and session final/cancel.

All sources are injected fixtures; no real device, user audio or actual model
was accessed. Current checked host memory 8.22 GiB physical, 5.08 GiB available
commit; no new inference was attempted. D-drive-only storage setup was used.
This improves clear feedback and retry behavior, not accuracy or latency.

# Optional live whole-sentence correction (2026-12-26)

The actual optional mic application now supports a user-selected second
pass, using the existing mature local FunASR ONNX model and native runtime
rather than inventing a decoder or converting weights. In
`source/tools/Start-MicrophoneWindow.ps1`, select a device and optionally
enable "启用整句校正" before entering; explicit Start remains the only
capture entry. Default is the original single-pass profile. The public
frozen-WAV replay remains independent.

- Worker default remains original allowlisted public WAV contract; new
  explicit session-pcm mode has a separate strict schema: exactly requestId
  and pcmBase64, valid ID, 16k mono little-endian PCM16 (3200 bytes minimum,
  45s/1,440,000 bytes maximum, even length). No file paths, user-specified
  model directory, outbound network, subprocess by the worker, or audio
  persistence. The model is still validated by the original four exact
  hashes and pin funasr-onnx 0.4.13 / onnxruntime 1.32.0. Existing source
  receives streaming frames through SpeechSession's existing bounded session
  buffer; no new WAV is created for refinement. Existing pipe is local to
  the app child process, no listener.
- Stream+refiner are started with two independent 9GiB checks, two-thread
  CPU preferences, below-normal worker priority and 200ms 6.01GiB hard-floor
  supervision. Original mic-only default has existing 8GiB gate. On
  cancellation or memory protection the child inference transport is retired;
  on explicit Stop, the capture source closes before full PCM goes to refiner.
- Five-second request/response deadline including bounded transport write;
  cancel, invalid ID/error, invalid Unicode or empty output cannot replace a
  successful first pass. Explicit optional fallback returns exactly the
  completed first-pass draft as the unique final, labeled "校正未完成，保留流式结果".
  A user cancellation suppresses all final output (including any late
  response or fallback). No default fallback is added to other SpeechSession
  callers, so original research semantics remain fail-on-refiner-error.

Actual UI verification used a different genuine frozen public clip, AISHELL
index 2 SHA `40d9795f338fe65596f77daf8dac2474231764ad2b8b4d708c03b544adf36680`.
It was replayed into the **same mic-session factory and explicit
session-PCM worker** (no microphone opened, no new PCM file). A real hidden Tk
window's Start, Stop and text control verified 9 partials, one draft, one
unique final from FunASR and exact displayed final. This single 11-unit
sample had zero edits, not a population accuracy claim. Available RAM
13.476/13.591GiB before, minimum 12.873GiB; worker pair closed.
See `doc/evidence/session-pcm-refinement-20261226.json` (counts/hash only).

Four injected control cases verify strict direct PCM/ID/no path (old contract
still rejects direct PCM), timeout fallback, error/empty/default behavior,
and late fallback suppression after cancel. They are deterministic controls,
not measured real inference timeouts. Original 9 session + 3 replay and
3 mic lifecycle controls still pass. Real microphone, physical keys and
arbitrary user's speech quality require voluntary user operation; this
work did not record private audio or write to the clipboard.

Next: targeted real user-operation acceptance (mic device, hold/release,
latency and quality), then only if needed adapt approved hardware capture
and text target integration without global hotkeys. Avoid redoing small
frozen corpus as an accuracy study.

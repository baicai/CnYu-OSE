# Windows public replay input window (2026-12-26)

This is the first controlled Windows input application slice, not a new ASR
accuracy comparison or release of a microphone product. Launch on the existing
D-drive project with `source/tools/Start-PublicInputWindow.ps1`; no install or
new model is needed. It uses the existing read-only Octop Python/Tk runtime
and previously verified D-drive research assets.

- Source: explicit, fully replayed frozen public mono PCM16 WAV only. The
  existing native FunASR worker permits exactly approved WAV hashes, so
  arbitrary microphone or incomplete clips are deliberately unavailable.
  Start initiates replay after local model load; Stop becomes available once
  replay ends and explicitly requests the unique final. Cancel is available
  before/through refinement; it does not submit a result.
- Reuse: existing SpeechSession, Zipformer stream worker and native FunASR
  whole-sentence refiner, unchanged. CapsWriter's mature callback/recording
  lifecycle is a design reference; its sounddevice package is absent in
  the installed environment, so no copied client, installed dependency,
  global hotkey, clipboard, websocket or microphone access.
- Bounded source: request-tagged immutable 20ms PCM callbacks, queue 64,
  45s total cap, invalid/overflow fail terminally, late request rejected.
  Dedicated worker owns recognition; duplicates cannot start while worker
  active. Cancel suppresses late outputs; frame data is not persisted.
  Text is displayed in a read-only Tk control only, no OS text injection.
  On window close, worker is cancelled and allowed to release; no new job.
- Scope: model workers below-normal with two-thread preferences; startup
  requires 9GiB and watchdog monitors every 200ms, hard floor 6.01GiB.
  No user or private audio, model download, network or paid API.

Actual controlled Tk widget regression was passed using original mixed-language
public clip SHA `2a1a75f1a57c20dd89077ef2cefa2c0fd948414196a2c2d4732d8e0c35b7e93a`.
Start -> six partial updates -> explicit Stop -> one draft and one final;
shown text exactly equalled final (13 original normalized units, two edits).
The real window then started another fresh worker pair, rejected the old
request callback and cancelled with no final/text; close confirmed workers
finished. Available RAM 13.309/13.345GiB initially, minimum 12.818GiB.
First automation attempt timed out because its click preceded Tk's periodic
button state update; workers cleaned up. Retest waits for actual enabled
buttons. Evidence stores counts/hash only, not transcript/PCM. The Tk window
was instantiated with normal widgets but hidden during automated verification
to avoid interfering with the user's desktop.

Three additional independent opaque-byte controller cases verify lifecycle,
duplicate start, late callback, cancel while refining, overflow, factory
failure and subsequent successful recovery. All 3 passed; the original
SpeechSession suite remained 9/9. These fault controls are not audio samples.

Next: connect the existing proven local capture host through this callback
contract when a supported adapter/runtime is available. Define physical key
start/stop and controlled target focus contract, confirm suitable approved
real microphone use with explicit start, then measure key and output latency.
Do not add a global hotkey or automatic paste in this research window.
A production refiner must support arbitrary user audio, unlike the frozen
research worker. Default OSE engines/config remain unchanged.

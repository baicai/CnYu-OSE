# Optional real microphone entry (2026-12-26)

Added a separate explicit user-operated local Windows microphone window, using
the mature sounddevice RawInputStream (PortAudio), rather than custom audio
device code. Local D-drive runtime is installed and ready; no change to the
existing Octop Python or default public replay/engine path.

- Start: run `source/tools/Start-MicrophoneWindow.ps1`. Select a compatible
  input device (no default selection), enter the recording window and then
  click Start. Loading the model precedes opening the microphone. Stop
  closes capture and drains accepted frames, then displays one final; Cancel
  stops capture and discards pending result. Closing cancels. No OS clipboard,
  global hotkey, sound playback, network, audio file or automatic submission.
- Current live profile uses the existing actual Zipformer stream only:
  native FunASR research IPC is deliberately frozen-WAV/hash restricted, so
  it must NOT be opened for arbitrary user audio. The existing dual-model
  public replay remains unchanged. General-purpose local whole-sentence
  correction is a separate next milestone.
- RawInputStream 16kHz mono int16, 320 samples/block; callback passes bytes
  into the existing bounded tagged queue (64 blocks). Device settings are
  validated before opening; PortAudio error, overflow, unexpected ends or
  exceeding 45s cause a terminal failure rather than silently losing data.
  Stop/cancel release the PortAudio context. The existing single model
  starts only with 8GiB free in two checks; monitor hard floor 6.01GiB.
- Official [PyPI sounddevice 0.5.6](https://pypi.org/project/sounddevice/0.5.6/)
  Windows AMD64 wheel is 1,009,630 bytes, SHA256
  `7f4162f514f007b0bf25a3ccfed3f1705bc2ec311888a90232729eec4f57a4f4`,
  trusted publishing provenance; package MIT, Requires-Dist cffi.
  Existing CFFI available; installed only this exact wheel into
  ignored `data/workspace/sounddevice-0.5.6-runtime` with no dependencies,
  no index, no compile. Package licenses including bundled library notices
  remain in installed dist-info. Wheel was removed after verification.
  Reproducible explicit preparation script
  `source/tools/Prepare-MicrophoneRuntime.ps1` verifies hash, refuses to
  overwrite an existing runtime and does not run automatically on launch.
  [Official checking hardware](https://python-sounddevice.readthedocs.io/en/0.5.3/api/checking-hardware.html)
  and [official raw streams](https://python-sounddevice.readthedocs.io/en/latest/api/raw-streams.html).

Actual evidence: sounddevice 0.5.6 import, PortAudio V19.7.0-devel; 12 inputs
enumerated, 5 supported the exact chosen format via check_input_settings.
Real Tk idle window was instantiated with a selected device and confirmed
no worker/no stream. RawInputStream was guarded to disallow any real capture
during tests. No device names, identities, microphone audio or transcript
stored. Permission/error/recovery, start-stop releasing the context exactly
once, and cancel releasing without final were verified with injected SDK
lifecycle doubles (not a claim of real microphone/permission failure).
Three mic + three replay controller + nine original session tests passed.

Actual public replay regression after mic integration completed with the
same previously frozen clip: 6 partial, one draft/one final displayed
exactly, real repeat-start/cancel no final and late frame rejected; minimum
RAM 12.846GiB. No new accuracy claim. Evidence:
`doc/evidence/mic-device-check-20261226.json`,
`doc/evidence/input-window-after-mic-20261226.json`.

Remaining actual acceptance: Neal may voluntarily choose a device and record
a short utterance to verify real mic permission/start/stop and recognition.
No personal audio was captured by the agent; no device/physical hardware
hotkey or cross-application insertion claim. Product general-purpose refiner
and physical key integration remain separately unverified.

# Explicit final text correction in Windows OSE — 2026-12-26

The existing final-result Text was permanently disabled. A user who saw an ASR mistake could only copy the unmodified output and leave OSE to correct it. The existing desktop and replay window now offers an explicit Edit result (`编辑结果`) and Restore original (`还原原文`) after the same unique final is complete. No extra modal or automatic copy. The original immutable controller final is retained separately; the text widget becomes editable only after the explicit edit action. The copy button and receipt distinguish modified text from the original result. Empty edits, stale or cancelled sessions, unfinished results and unrequested copy remain blocked. An explicit next session resets the edit and discards it. The existing F8/Prepare/manual controls are unchanged. The application saves neither audio nor corrected text and does not learn user vocabulary automatically.

## Acceptance evidence

- Red: the actual Tk test failed because the original Window had no edit action. Green: actual Tk controls on a synthetic, non-private text fixture receive `PCB draft`, explicitly edit to `PCB corrected`, copy to an injected memory sink, reject empty text, restore the original and copy it, then start a fresh session and verify no previous revision survives. A later cancelled session cannot export the prior revision. Original controller snapshot and single final remain unchanged; no real clipboard writes or microphone streams.
- 35/35 existing and new test functions passed in individual processes. A combined unittest discovery invocation had a Tk variable destructor/thread error; isolated processes avoid cross-test Tk teardown interaction. Final button-label distinction and actual Edit/Restore invocations were then retested along with the existing copy/retry regression (2/2).
- Available memory at preflight 9.79 GiB, below 10 GiB inference gate; no model load or engine quality measurement. The interaction test uses controlled synthetic recognition text, not an ASR accuracy claim. Model/default inference and private user data unchanged.

## Experience

Run the existing `source/tools/Start-MicrophoneWindow.ps1` and explicitly choose device and recording method. After a final arrives, click Edit result, change the text, and copy the revised text; Restore original returns the original model output. Physical microphone/key and real-world recognition accuracy remain separate acceptance tasks. Short-window engine and terminology/context research remain open.

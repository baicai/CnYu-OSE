# Explicit final text copy (2026-12-26)

The existing shared Windows input window now has a visible "复制识别结果"
button. It works for the mic and public replay, in the original single-pass
or optional dual-pass configuration, with no change to the engines.

- Available only when the current request has exactly one nonempty final,
  shown text matches that final, worker cleanup is finished, and the
  window is not closing. Partial/draft, stale request, cancellation,
  errors and active inference never trigger output. Explicit first-pass
  fallback final is still a valid result, with its existing warning.
- Standard Tk selectable read-only text, `exportselection=False`, and
  default virtual Copy suppressed on this text control, so its only
  clipboard-output action is the explicit Copy button. Production action
  uses standard Tk clipboard_clear/clipboard_append to copy the full result;
  it never reads existing clipboard content, installs global shortcuts,
  automatically copies, types into other applications or changes focus.
- Successful copy shows "已复制识别结果"; failures show "复制失败，请重试".
  These status messages clear with the next request. The result itself
  remains unchanged. Clicking again is an explicit retry.

Actual regression: a real Tk window (hidden in testing to avoid changing
the desktop) and existing public dual replay recognized a frozen approved
sample SHA `ab51c312c06c8769a675ddb7aed31d91b439f427e3f19334d8af0a4ad06ce177`.
13 partials, one draft/one final, selected text identical to final;
one explicit button click wrote that complete text exactly once to an
injected in-memory sink. No automated or default clipboard access. All
three root clipboard methods were guarded, observed calls zero. No text
was persisted, no actual microphone, no new accuracy result. RAM before
12.057/12.104GiB, minimum 11.483GiB; workers closed.
See `doc/evidence/final-copy-20261226.json`.

An additional injected, actual Tk control test verifies idle/partial/draft
cannot copy, copy failure and retry success, stale result immediately
after restart rejected, cancellation clears feedback and does not copy.
The previous 19 session, mic, replay and PCM control tests all passed.
Physical user microphone, hardware key and cross-application insertion
remain unverified; no automatic insertion is included. Next iteration
should be informed by real voluntary user experience, not redundant
accuracy or clipboard tests.

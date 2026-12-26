# Replace per-gesture startup delay with actual readiness (Windows)

The five-second deliberate pause was inherited from research preflight into the interactive microphone factory. Both SDK adapters already verify explicit ready acknowledgement and model identity. Removed that unconditional pause, retaining original memory thresholds before allocation, the periodic 200ms live guard with 6.01GiB hard floor and post-readiness memory checks. Explicit release/cancel during startup cannot open the microphone: the watcher stops an already-created native worker during startup, cleanup runs, cancellation is not a recognition failure. No background prewarm, system resident process, second input or implicit recording. Original actual session startup acknowledgement and 45-second capture behavior retained.

Before/after both use original real Tk local F8 software gesture, exact frozen public PCM, same Zipformer/FunASR pair and explicit copy in a controlled sink. Not physical key/mic latency; single observations only.

| Input | Software press-to-capture before | After | First stable streaming prefix after capture | Software release-to-final after | Edit count after |
| --- | ---: | ---: | ---: | ---: | ---: |
| AISHELL index 2 | 21131.14ms | 3372.81ms | 1707.65ms | 100.13ms | 0 / 11 |
| ASCEND index 0 | 8454.10ms | 3711.87ms | 432.36ms | 118.89ms | 2 / 13 |

The deterministic five-second sleep removal is real; other observed startup differences may include OS/cache/load variation, so do not attribute all latency reduction to the change. Both exact source buffers and final error counts unchanged; one draft, one refiner final and one controlled copy per run. The 300ms stable-prefix target is not met; 3–4s observed remaining cold startup is a legitimate next UX gap. No production accuracy or physical microphone claim. Preflight >=10GiB each, lowest observed 9.867GiB. 30/30 tests passed including startup ready before capture, removal of fixed delay and release during adapter initialization no source/no final. Aggregate [before](../evidence/actual-hold-capture-public-20261226.json) and [after](../evidence/actual-hold-capture-readiness-20261226.json); reproducible source/engine/verify_actual_hold_capture.py.

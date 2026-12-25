# Narrow upstream source snapshot

Project: https://github.com/HaujetZhao/CapsWriter-Offline
Source revision: 84912d5218ee5e51e216c54dc15a1cb0f466eb76
MIT license, retained verbatim in LICENSE. These two files are unmodified.
No other client/server/keyboard, configuration, logger, runtime, audio or weights included.

- base.py: core/server/engines/base.py; SHA256 fc3d6cd8c53f9275e23a6d288bc64cb1f030b327145993c36db2f4882b10b483
- asr_engine.py: core/server/engines/paraformer_onnx/asr_engine.py; SHA256 c5a64b8e435f0be62db05af2534359cb118eb245d0bb348e3dda06051342631b
- LICENSE: SHA256 a79d5745b690b0ea72608cf1d1ac86626c9400e3e4111eb1cf7d1b98b8b3dfd1

The separate research harness loads only these classes, injects a standard no-output logger, and explicitly configures the prior locally validated small Paraformer model. It does not run CapsWriter as an application, launch its WebSocket server or claim its release-model accuracy.

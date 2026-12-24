"""Optional Silero VAD provider for the shared SpeechSession.

The caller explicitly supplies a verified model. No downloads, microphone,
endpoint policy or ASR reset. Each session receives its own provider state;
the resident detector can be reused sequentially after close().
"""
from session import VoiceObservation


class SileroVad:
    def __init__(self, detector, numpy):
        self.detector, self.np = detector, numpy
        self.buffer = bytearray()
        self.accepted = 0
        self.previous = False
        self.active = False

    @classmethod
    def from_model(cls, model):
        import numpy
        import sherpa_onnx
        cfg = sherpa_onnx.VadModelConfig()
        cfg.silero_vad.model = str(model)
        cfg.sample_rate = 16000
        cfg.num_threads = 1
        cfg.provider = "cpu"
        cfg.debug = False
        return cls(sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=45), numpy)

    def start(self):
        self.close()
        self.active = True

    def _drain(self):
        events = []
        now = bool(self.detector.is_speech_detected())
        if now != self.previous:
            events.append(VoiceObservation("activity", self.accepted, active=now))
            self.previous = now
        while not self.detector.empty():
            segment = self.detector.front
            start = int(segment.start)
            events.append(VoiceObservation("segment", self.accepted, start, start+len(segment.samples)))
            self.detector.pop()
        return events

    def _accept(self, pcm):
        self.detector.accept_waveform(self.np.frombuffer(pcm, dtype="<i2").astype(self.np.float32)/32768)
        self.accepted += len(pcm)//2
        return self._drain()

    def chunk(self, pcm):
        if not self.active:
            raise RuntimeError("inactive VAD")
        self.buffer.extend(pcm)
        result = []
        while len(self.buffer) >= 1024:
            block = bytes(self.buffer[:1024])
            del self.buffer[:1024]
            result.extend(self._accept(block))
        return result

    def finish(self):
        if not self.active:
            raise RuntimeError("inactive VAD")
        result = []
        if self.buffer:
            block = bytes(self.buffer)
            self.buffer.clear()
            result.extend(self._accept(block))
        self.detector.flush()
        result.extend(self._drain())
        return result

    def close(self):
        self.buffer.clear()
        self.accepted = 0
        self.previous = False
        self.active = False
        self.detector.reset()

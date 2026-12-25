"""Local speech event contract; model selection is external to this module."""
from dataclasses import dataclass
import re
import threading

REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
MAX_BYTES = 16000 * 2 * 45
MAX_CHUNK = 640  # 20 ms mono PCM16 at 16 kHz


@dataclass(frozen=True)
class Event:
    request_id: str
    sequence: int
    phase: str
    source: str
    text: str = ""
    replaces: int | None = None
    observation: "VoiceObservation | None" = None

    @property
    def committable(self):
        return self.phase == "final" and bool(self.text)


@dataclass(frozen=True)
class VoiceObservation:
    """Sample-clock metadata only. No text or speech recognition decisions."""
    phase: str
    at_sample: int
    start_sample: int | None = None
    end_sample: int | None = None
    active: bool | None = None


def checked_text(value):
    if not isinstance(value, str) or "\ufffd" in value or "\x00" in value:
        raise ValueError("invalid recognition response")
    value = value.strip()
    if len(value.encode("utf-8")) > 64000:
        raise ValueError("recognition response too large")
    return value


class SpeechSession:
    """Adapter: start(), chunk(pcm), finish(), close(); optional refiner(id, PCM).

    Stream-only is default. No silent fallback, command execution, model loading,
    microphone or network. Optional VAD is an explicitly selected side channel.
    It never resets the stream or substitutes recognition text. Failure is terminal.
    Only final is committable. When publish is supplied,
    the draft is delivered to it once, before refinement; only terminal events
    are returned. The caller must stop timed-out/cancelled adapters.
    """
    def __init__(self, request_id, stream, refiner=None, *, vad=None, fallback_on_refiner_error=False):
        if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
            raise ValueError("invalid request ID")
        self.request_id, self.stream, self.refiner = request_id, stream, refiner
        self.fallback_on_refiner_error = fallback_on_refiner_error
        self.vad = vad
        self.vad_at = self.vad_end = 0
        self.state, self.seq, self.size = "new", 0, 0
        self.last, self.last_seq = "", None
        self.buffer = bytearray() if refiner is not None else None
        self.lock = threading.RLock()

    def _event(self, phase, source, text="", replaces=None, observation=None):
        self.seq += 1
        return Event(self.request_id, self.seq, phase, source, text, replaces, observation)

    def _terminal(self, phase, source, text="", replaces=None):
        # Called under the session lock. No late competing terminal is emitted.
        if self.state in ("final", "error", "cancelled"):
            return []
        self.state = phase
        if self.buffer is not None:
            self.buffer.clear()
        return [self._event(phase, source, text, replaces)]

    def _observe(self, observations):
        observations = tuple(observations)
        if len(observations) > 128:
            raise ValueError("too many VAD events")
        at, end = self.vad_at, self.vad_end
        for item in observations:
            if not isinstance(item, VoiceObservation) or type(item.at_sample) is not int or not at <= item.at_sample <= self.size // 2:
                raise ValueError("invalid VAD clock")
            at = item.at_sample
            if item.phase == "activity":
                if type(item.active) is not bool or item.start_sample is not None or item.end_sample is not None:
                    raise ValueError("invalid VAD activity")
            elif item.phase == "segment":
                if type(item.start_sample) is not int or type(item.end_sample) is not int or item.active is not None or not end <= item.start_sample < item.end_sample <= at:
                    raise ValueError("invalid VAD span")
                end = item.end_sample
            else:
                raise ValueError("invalid VAD phase")
        self.vad_at, self.vad_end = at, end
        return [self._event(item.phase, "vad", observation=item) for item in observations]

    def _close_vad(self):
        if self.vad is not None:
            vad, self.vad = self.vad, None
            vad.close()

    def _failure(self):
        try:
            self._close_vad()
        except Exception:
            pass
        try:
            self.stream.close()
        except Exception:
            pass
        with self.lock:
            return self._terminal("error", "engine")

    def start(self):
        with self.lock:
            if self.state != "new":
                raise RuntimeError("session already started")
            try:
                self.stream.start()
                if self.vad is not None:
                    self.vad.start()
            except Exception:
                return self._failure()
            self.state = "active"
            return []

    def feed(self, pcm):
        with self.lock:
            if self.state != "active":
                raise RuntimeError("inactive session")
            if not isinstance(pcm, bytes) or not 0 < len(pcm) <= MAX_CHUNK or len(pcm) % 2:
                raise ValueError("expected <=20 ms PCM16")
            if self.size + len(pcm) > MAX_BYTES:
                return self._failure()
            self.size += len(pcm)
            if self.buffer is not None:
                self.buffer.extend(pcm)
            try:
                text = checked_text(self.stream.chunk(pcm))
                observed = self._observe(self.vad.chunk(pcm)) if self.vad is not None else []
            except Exception:
                return self._failure()
            if not text or text == self.last:
                return observed
            e = self._event("partial", "stream", text, self.last_seq)
            self.last, self.last_seq = text, e.sequence
            return observed + [e]

    def finish(self, publish=None):
        with self.lock:
            if self.state != "active":
                raise RuntimeError("inactive session")
            if self.size == 0:
                return self._failure()
            self.state = "finishing"
            pcm = bytes(self.buffer) if self.buffer is not None else None
            prefix = []
            try:
                if self.vad is not None:
                    prefix = self._observe(self.vad.finish())
                    self._close_vad()
                    if publish is not None:
                        pending, prefix = prefix, []
                        for event in pending:
                            if self.state != "finishing":
                                return []
                            publish(event)
                        if self.state != "finishing":
                            return []
            except Exception:
                return prefix + self._failure()
        try:
            draft = checked_text(self.stream.finish())
            with self.lock:
                if self.state != "finishing":
                    return []
                if not draft:
                    return prefix + self._failure()
                if self.refiner is None:
                    return prefix + self._terminal("final", "stream", draft, self.last_seq)
                e = self._event("draft", "stream", draft, self.last_seq)
                if publish is None:
                    prefix.append(e)
                else:
                    publish(e)
            try:
                final = checked_text(self.refiner(self.request_id, pcm))
                if not final:
                    raise ValueError("empty refinement")
            except Exception:
                with self.lock:
                    if self.state != "finishing":
                        return []
                    if self.fallback_on_refiner_error:
                        return prefix + self._terminal("final", "stream-fallback", draft, e.sequence)
                    return prefix + self._failure()
            with self.lock:
                if self.state != "finishing":
                    return []
                if not final:
                    return prefix + self._failure()
                return prefix + self._terminal("final", "refiner", final, e.sequence)
        except Exception:
            with self.lock:
                if self.state != "finishing":
                    return []
                return prefix + self._failure()

    def cancel(self):
        with self.lock:
            if self.state not in ("new", "active", "finishing"):
                raise RuntimeError("inactive session")
            event = self._terminal("cancelled", "engine")
            try:
                self._close_vad()
            except Exception:
                pass
        try:
            self.stream.close()
        except Exception:
            pass
        return event

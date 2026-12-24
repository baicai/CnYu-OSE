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

    @property
    def committable(self):
        return self.phase == "final" and bool(self.text)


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
    microphone or network. Only final is committable. When publish is supplied,
    the draft is delivered to it once, before refinement; only terminal events
    are returned. The caller must stop timed-out/cancelled adapters.
    """
    def __init__(self, request_id, stream, refiner=None):
        if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
            raise ValueError("invalid request ID")
        self.request_id, self.stream, self.refiner = request_id, stream, refiner
        self.state, self.seq, self.size = "new", 0, 0
        self.last, self.last_seq = "", None
        self.buffer = bytearray() if refiner is not None else None
        self.lock = threading.RLock()

    def _event(self, phase, source, text="", replaces=None):
        self.seq += 1
        return Event(self.request_id, self.seq, phase, source, text, replaces)

    def _terminal(self, phase, source, text="", replaces=None):
        # Called under the session lock. No late competing terminal is emitted.
        if self.state in ("final", "error", "cancelled"):
            return []
        self.state = phase
        if self.buffer is not None:
            self.buffer.clear()
        return [self._event(phase, source, text, replaces)]

    def _failure(self):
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
            except Exception:
                return self._failure()
            if not text or text == self.last:
                return []
            e = self._event("partial", "stream", text, self.last_seq)
            self.last, self.last_seq = text, e.sequence
            return [e]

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
            draft = checked_text(self.stream.finish())
            with self.lock:
                if self.state != "finishing":
                    return []
                if not draft:
                    return self._failure()
                if self.refiner is None:
                    return self._terminal("final", "stream", draft, self.last_seq)
                e = self._event("draft", "stream", draft, self.last_seq)
                if publish is None:
                    prefix = [e]
                else:
                    publish(e)
            final = checked_text(self.refiner(self.request_id, pcm))
            with self.lock:
                if self.state != "finishing":
                    return prefix
                if not final:
                    return prefix + self._failure()
                return prefix + self._terminal("final", "refiner", final, e.sequence)
        except Exception:
            return prefix + self._failure()

    def cancel(self):
        with self.lock:
            if self.state not in ("new", "active", "finishing"):
                raise RuntimeError("inactive session")
            event = self._terminal("cancelled", "engine")
        try:
            self.stream.close()
        except Exception:
            pass
        return event

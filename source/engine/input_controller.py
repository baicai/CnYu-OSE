"""Bounded callback-driven speech input controller; no system mic, keys or clipboard.

Capture callbacks supply immutable PCM16 frames tagged with a request ID. A single
worker owns the session; GUI threads never call recognition directly.
"""
from dataclasses import dataclass
import queue
import math
import struct
import time
import threading
import uuid
from session import MAX_CHUNK, MAX_BYTES
from runtime_memory import RuntimeMemoryError

@dataclass(frozen=True)
class View:
    state: str = "idle"
    request_id: str = ""
    text: str = ""
    partials: int = 0
    drafts: int = 0
    finals: int = 0
    error: str = ""
    final_source: str = ""

@dataclass(frozen=True)
class InputLevel:
    percent: int = 0
    state: str = "inactive"


class StartupCancelled(Exception):
    """An explicitly cancelled startup, before capture is permitted."""


class InputController:
    def __init__(self, factory, source, queue_size=64, *, live=False, cancel_aware=False, prepare_guard=None, prepare_seconds=60, start_during_prepare=False, idle_close=None):
        self.factory, self.source = factory, source
        self.queue_size = queue_size
        self.live = live
        self.cancel_aware = cancel_aware
        self.prepare_guard = prepare_guard
        self.prepare_seconds = prepare_seconds
        self.start_during_prepare = start_during_prepare
        self.idle_close = idle_close
        self.lock = threading.RLock()
        self.view = View()
        self.job = None
        self.closed = False

    def resource_failure(self, rid, message):
        """A trusted local memory guard can terminate only its own active job."""
        with self.lock:
            if self.job and rid==self.job["id"] and self.view.state not in ("final","error","cancelled"):
                self.job["fault"] = message
                self.job["cancel"].set()

    def snapshot(self):
        with self.lock:
            return self.view

    def input_level(self):
        """Transient aggregate from accepted PCM only; no audio retention or VAD."""
        with self.lock:
            job=self.job
            if not self.live or not job or self.view.state!="recording" or job["cancel"].is_set():
                return InputLevel()
            last=job["level_at"]
            if last is None:
                return InputLevel(state="no-frames" if time.monotonic()-job["recording_at"]>1 else "waiting")
            if time.monotonic()-last>1:
                return InputLevel(state="no-frames")
            return InputLevel(job["level_percent"],"quiet" if job["quiet_bytes"]>=16000 else "signal" if job["level_percent"] else "waiting")

    def _view(self, **changes):
        self.view = View(**{**vars(self.view), **changes})

    def prepare(self):
        # One explicitly requested, bounded, single-use session; no capture.
        if not self.live or self.prepare_guard is None:
            return False
        return self._start(prepare=True)

    def start(self):
        with self.lock:
            if not self.closed and self.job and (self.view.state=="prepared" or self.start_during_prepare and self.view.state=="preparing"):
                self._view(state="starting")
                self.job["capture"].set()
                return True
            return self._start(prepare=False)

    def release_hold(self, rid):
        """Atomically end this F8 intent; never start capture after release.

        A product prewarm may continue without the mic. Ordinary Cancel still
        cancels the whole worker, and research controllers retain old semantics.
        """
        with self.lock:
            if self.closed or not self.job or self.job["id"]!=rid:
                return None
            if self.view.state in ("recording", "ready-to-stop"):
                return "finish" if self.stop() else None
            if self.view.state!="starting":
                return None
            if self.start_during_prepare and self.prepare_guard is not None:
                self.job["capture"].clear()
                self.job["prepared"]=True
                self._view(state="prepared" if self.job["prepared_ready"] else "preparing")
                return "withdrawn"
            return "cancelled" if self.cancel() else None

    def _start(self, *, prepare):
        with self.lock:
            if self.closed or (self.job and self.job["worker"].is_alive()):
                return False
            rid = uuid.uuid4().hex
            job = {"id": rid, "q": queue.Queue(self.queue_size),
                   "cancel": threading.Event(), "end": threading.Event(),
                   "stop": threading.Event(), "source_done": threading.Event(), "stop_at": None,
                   "prepared": prepare, "prepared_ready": False, "capture": threading.Event(),
                   "bytes": 0, "fault": "", "level_at": None, "level_percent": 0,
                   "quiet_bytes": 0, "recording_at": 0.0}
            if not prepare:job["capture"].set()
            self.job = job
            self.view = View("preparing" if prepare else "starting", rid)
            job["worker"] = threading.Thread(target=self._run, args=(job,), daemon=True)
            job["worker"].start()
            return True

    def callback(self, rid, pcm):
        """Non-blocking input; a dropped frame is terminal, not silent truncation."""
        with self.lock:
            job = self.job
            if (not job or rid != job["id"] or self.view.state != "recording"
                or job["cancel"].is_set() or job["end"].is_set()):
                return False
            if (not isinstance(pcm, bytes) or not 0 < len(pcm) <= MAX_CHUNK
                or len(pcm) % 2 or job["bytes"] + len(pcm) > MAX_BYTES):
                job["fault"] = "invalid or oversized PCM"
                job["cancel"].set()
                return False
            try:
                job["q"].put_nowait(pcm)
                job["bytes"] += len(pcm)
                if self.live:
                    # PCM16 little-endian RMS; bounded 320 samples/frame.
                    rms=math.sqrt(sum(sample*sample for (sample,) in struct.iter_unpack("<h",pcm))/(len(pcm)//2))
                    db=20*math.log10(max(1.0,rms)/32768)
                    job["level_percent"]=max(0,min(100,round((db+50)*2)))
                    job["quiet_bytes"]=job["quiet_bytes"]+len(pcm) if db < -50 else 0
                    job["level_at"]=time.monotonic()
                return True
            except queue.Full:
                job["fault"] = "capture queue overflow"
                job["cancel"].set()
                return False

    def _source(self, job):
        try:
            if job["cancel"].is_set() or job["stop"].is_set():return
            if self.live:
                self.source(job["id"], self.callback, job["cancel"], job["stop"])
            else:
                self.source(job["id"], self.callback, job["cancel"])
            with self.lock:
                if job is self.job and not job["cancel"].is_set():
                    job["end"].set()
                    if self.view.state == "recording":
                        self._view(state="ready-to-stop")
        except Exception:
            with self.lock:
                job["fault"] = "capture failed"
                job["cancel"].set()
        finally:
            job["source_done"].set()

    def stop(self):
        with self.lock:
            job = self.job
            if not job or (self.view.state != "ready-to-stop" and not (self.live and self.view.state=="recording")):
                return False
            job["stop_at"]=time.monotonic()
            job["stop"].set()
            self._view(state="finishing")
            return True

    def cancel(self):
        with self.lock:
            if not self.job or self.view.state not in (
                    "preparing", "prepared", "starting", "recording", "ready-to-stop", "finishing"):
                return False
            self.job["cancel"].set()
            self._view(state="cancelling", text="")
            return True

    def _event(self, job, event):
        with self.lock:
            if job is not self.job or job["cancel"].is_set():
                return
            if event.request_id != job["id"]:
                raise RuntimeError("wrong request")
            if event.phase == "partial":
                self._view(text=event.text, partials=self.view.partials+1)
            elif event.phase == "draft":
                self._view(text=event.text, drafts=self.view.drafts+1)
            elif event.committable:
                if self.view.finals or not job["stop"].is_set():
                    raise RuntimeError("unexpected final")
                self._view(text=event.text, finals=1, state="final", final_source=event.source, error="")
            elif event.phase == "error":
                raise RuntimeError("recognition failed")

    def _run(self, job):
        session = cleanup = producer = None
        try:
            if job["cancel"].is_set():
                return
            session, cleanup = (self.factory(job["id"],job["cancel"]) if self.cancel_aware else self.factory(job["id"]))
            if job["cancel"].is_set():
                return
            for e in session.start():
                self._event(job, e)
            # Product cold Start and explicitly prepared Start use the same
            # capture-intent gate, so a short F8 gesture can withdraw even if
            # model construction is still in progress. Read intent and commit
            # recording under one lock; a wake from Event.wait isn't authority.
            if job["prepared"] or self.start_during_prepare and self.prepare_guard is not None:
                deadline=time.monotonic()+self.prepare_seconds
                with self.lock:
                    if job["cancel"].is_set():return
                    job["prepared_ready"]=True
                    if not job["capture"].is_set():self._view(state="prepared")
                while True:
                    self.prepare_guard()
                    with self.lock:
                        if job["cancel"].is_set():return
                        if time.monotonic()>=deadline:return
                        if job["capture"].is_set():
                            job["recording_at"]=time.monotonic()
                            self._view(state="recording")
                            break
                    job["capture"].wait(.05)
            else:
                with self.lock:
                    if job["cancel"].is_set():return
                    job["recording_at"]=time.monotonic()
                    self._view(state="recording")
            producer = threading.Thread(target=self._source, args=(job,), daemon=True)
            producer.start()
            while not job["cancel"].is_set():
                try:
                    pcm = job["q"].get(timeout=.05)
                except queue.Empty:
                    if job["stop"].is_set() and job["source_done"].is_set():
                        with self.lock:
                            if job["cancel"].is_set():break
                            if self.live and not job["bytes"]:
                                job["fault"]="capture no audio"
                                break
                            if self.view.error=="capture release pending":self._view(error="")
                        for e in session.finish(lambda e: self._event(job,e)):
                            self._event(job,e)
                        break
                    if job["stop"].is_set() and job["stop_at"] is not None and time.monotonic()-job["stop_at"]>=2:
                        with self.lock:
                            if self.view.state=="finishing":self._view(error="capture release pending")
                    continue
                for e in session.feed(pcm):
                    self._event(job,e)
        except StartupCancelled:
            with self.lock:
                if not job["cancel"].is_set():
                    job["fault"] = "recognition failed"
                    job["cancel"].set()
        except RuntimeMemoryError as exc:
            self.resource_failure(job["id"],str(exc))
        except Exception:
            with self.lock:
                job["fault"] = job["fault"] or "recognition failed"
                job["cancel"].set()
        finally:
            job["cancel"].set()
            if producer:
                producer.join(2)
            if session and session.state in ("new","active","finishing"):
                try: session.cancel()
                except Exception: pass
            if cleanup:
                try: cleanup()
                except Exception:
                    job["fault"] = "worker cleanup failed"
            while True:
                try: job["q"].get_nowait()
                except queue.Empty: break
            # A driver may block in stream open/close beyond the normal two
            # second grace period. Keep this job's ownership until its capture
            # producer really exits, even though model resources are released.
            # The GUI continues polling and rejects Start, Prepare and Copy;
            # close() may return False, never claim that hardware was released.
            if producer and producer.is_alive():
                with self.lock:
                    if job is self.job:
                        self._view(state="cancelling", text="", finals=0,
                                   error="capture release pending")
                producer.join()
            with self.lock:
                if job is self.job:
                    if job["fault"]:
                        self._view(state="error", text="", finals=0, error=job["fault"])
                    elif self.view.state != "final":
                        self._view(state="cancelled", text="", error="")

    def close(self, timeout=0):
        with self.lock:
            self.closed = True
            self.cancel()
            job = self.job
        idle_done=self.idle_close() if self.idle_close else True
        if job:
            job["worker"].join(timeout)
            return not job["worker"].is_alive() and idle_done
        return idle_done

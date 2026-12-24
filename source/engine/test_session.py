"""Unit tests for state/event semantics only, using opaque non-audio bytes."""
import unittest, threading
from session import SpeechSession, VoiceObservation

class Stream:
    def __init__(self):
        self.calls=[];self.closed=False
    def start(self):self.calls.append("start")
    def chunk(self,pcm):self.calls.append("chunk");return "provisional"
    def finish(self):self.calls.append("finish");return "draft"
    def close(self):self.closed=True

class EngineTests(unittest.TestCase):
    def test_two_pass(self):
        worker=Stream();published=[]
        def refine(rid,pcm):
            self.assertEqual(rid,"sample");self.assertEqual(pcm,b"abcd")
            self.assertEqual(published[0].phase,"draft")
            return "corrected"
        s=SpeechSession("sample",worker,refine)
        self.assertEqual(s.start(),[])
        p=s.feed(b"ab")[0];self.assertEqual(s.feed(b"cd"),[])
        f,=s.finish(published.append);d,=published
        self.assertEqual([p.sequence,d.sequence,f.sequence],[1,2,3])
        self.assertEqual([p.replaces,d.replaces,f.replaces],[None,1,2])
        self.assertFalse(p.committable);self.assertFalse(d.committable)
        self.assertTrue(f.committable);self.assertEqual(f.text,"corrected")
        self.assertEqual(s.buffer,b"")
        with self.assertRaises(RuntimeError):s.finish()
        self.assertEqual(worker.calls.count("finish"),1)
    def test_stream_only_and_bounds(self):
        s=SpeechSession("one",Stream());s.start()
        with self.assertRaises(ValueError):s.feed(b"odd")
        s.feed(b"ab");f=s.finish()[0]
        self.assertEqual(f.source,"stream");self.assertTrue(f.committable)
    def test_refiner_failure(self):
        def fail(*a):raise TimeoutError()
        w=Stream();s=SpeechSession("timeout",w,fail);s.start();s.feed(b"aa")
        events=s.finish();self.assertEqual([e.phase for e in events],["draft","error"])
        self.assertTrue(w.closed);self.assertTrue(all(not e.committable for e in events))
    def test_failed_second_pass_draft_delivered_once(self):
        seen=[]
        def invalid(*a):return ""
        s=SpeechSession("empty-refine",Stream(),invalid)
        s.start();s.feed(b"ab")
        terminal=s.finish(seen.append)
        self.assertEqual([e.phase for e in seen],["draft"])
        self.assertEqual([e.phase for e in terminal],["error"])
        self.assertFalse(any(e.committable for e in seen+terminal))
    def test_cancel_during_refinement_discards_late_final(self):
        entered=threading.Event();release=threading.Event();result=[];seen=[]
        def refine(*a):
            entered.set();release.wait(2);return "late"
        w=Stream();s=SpeechSession("late",w,refine);s.start();s.feed(b"ab")
        t=threading.Thread(target=lambda:result.extend(s.finish(seen.append)))
        t.start();self.assertTrue(entered.wait(2));cancel=s.cancel();release.set();t.join(2)
        self.assertEqual([x.phase for x in seen+cancel],["draft","cancelled"])
        self.assertEqual(result,[]);self.assertTrue(w.closed)
    def test_cancel_and_empty(self):
        called=[];w=Stream();s=SpeechSession("cancel",w,lambda *a:called.append(a))
        s.start();s.feed(b"ab");self.assertEqual(s.cancel()[0].phase,"cancelled")
        self.assertEqual(called,[]);self.assertTrue(w.closed);self.assertEqual(s.buffer,b"")
        with self.assertRaises(RuntimeError):s.finish()
        s=SpeechSession("empty",Stream());s.start();self.assertEqual(s.finish()[0].phase,"error")

    def test_vad_observations_do_not_commit_or_replace_text(self):
        class VAD:
            def __init__(self): self.calls = []
            def start(self): self.calls.append("start")
            def chunk(self, pcm):
                self.calls.append(pcm)
                if len(self.calls)==2: return [VoiceObservation("activity",1,active=True)]
                return [VoiceObservation("segment",2,0,1)]
            def finish(self): return [VoiceObservation("segment",2,1,2)]
            def close(self): self.calls.append("close")
        w=Stream();v=VAD();s=SpeechSession("vad",w,vad=v)
        s.start();a=s.feed(b"ab");b=s.feed(b"cd");c=s.finish()
        self.assertEqual([e.phase for e in a+b+c],["activity","partial","segment","segment","final"])
        self.assertEqual([e.sequence for e in a+b+c],list(range(1,6)))
        self.assertEqual(c[-1].replaces,2)
        self.assertEqual(sum(e.committable for e in a+b+c),1)
        self.assertEqual(v.calls,["start",b"ab",b"cd","close"])
        self.assertEqual(w.calls,["start","chunk","chunk","finish"])

    def test_vad_cancel_and_failure(self):
        class VAD:
            def start(self): self.closed=False
            def chunk(self,pcm): return [VoiceObservation("segment",9,0,9)]
            def finish(self): raise AssertionError("must not finish cancelled provider")
            def close(self): self.closed=True
        w=Stream();v=VAD();s=SpeechSession("invalid",w,vad=v);s.start()
        self.assertEqual([e.phase for e in s.feed(b"ab")],["error"])
        self.assertTrue(v.closed and w.closed)
        w=Stream();v=VAD();s=SpeechSession("cancelvad",w,vad=v);s.start()
        self.assertEqual(s.cancel()[0].phase,"cancelled")
        self.assertTrue(v.closed and w.closed)

    def test_vad_flush_before_draft_and_refinement(self):
        class VAD:
            def start(self): pass
            def chunk(self,pcm):return []
            def finish(self):return [VoiceObservation("segment",1,0,1)]
            def close(self):pass
        seen=[]
        def refine(rid,pcm):
            self.assertEqual(pcm,b"ab")
            self.assertEqual([e.phase for e in seen],["segment","draft"])
            return "corrected"
        s=SpeechSession("vadrefine",Stream(),refine,vad=VAD())
        s.start();partial=s.feed(b"ab");final=s.finish(seen.append)
        self.assertEqual([e.phase for e in final],["final"])
        self.assertEqual([e.sequence for e in partial+seen+final],[1,2,3,4])
        self.assertEqual(seen[1].replaces,1)
        self.assertEqual(final[0].replaces,3)
        self.assertEqual(sum(e.committable for e in partial+seen+final),1)

if __name__=="__main__":
    unittest.main()

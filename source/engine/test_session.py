"""Unit tests for state/event semantics only, using opaque non-audio bytes."""
import unittest, threading
from session import SpeechSession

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

if __name__=="__main__":
    unittest.main()

"""State and actual Tk button regression with one real public recording replay."""
import json, os, threading, time, tkinter as tk, unittest
from pathlib import Path
from input_controller import InputController
from input_window import Window, real_controller, SAMPLES, ROOT
from verify_natural_endpoint import verified_inputs
import verify_local_engine as h
from session import SpeechSession

def wait(predicate,root=None,timeout=90):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if root:root.update()
        if predicate():return
        time.sleep(.02)
    raise AssertionError("timeout")

class Dummy:
    def start(self):pass
    def chunk(self,pcm):return "partial"
    def finish(self):return "draft"
    def close(self):pass

class Tests(unittest.TestCase):
    def test_lifecycle(self):
        calls=[]
        def factory(rid):
            return SpeechSession(rid,Dummy(),lambda *x:"final"),lambda:calls.append(rid)
        c=InputController(factory,lambda rid,cb,cancel:cb(rid,b"ab"))
        self.assertTrue(c.start());self.assertFalse(c.start())
        wait(lambda:c.snapshot().state=="ready-to-stop")
        old=c.snapshot().request_id
        self.assertFalse(c.callback(old,b"ab"));self.assertTrue(c.stop());self.assertFalse(c.stop())
        wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((c.snapshot().state,c.snapshot().text,c.snapshot().finals),("final","final",1))
        self.assertTrue(c.start());self.assertFalse(c.callback(old,b"ab"))
        wait(lambda:c.snapshot().state=="ready-to-stop")
        self.assertTrue(c.cancel());wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((c.snapshot().state,c.snapshot().finals,c.snapshot().text),("cancelled",0,""))
        self.assertEqual(len(calls),2);self.assertTrue(c.close());self.assertFalse(c.start())
    def test_error_recovery_and_overflow(self):
        attempts=[0]
        def factory(rid):
            attempts[0]+=1
            if attempts[0]==1:raise ValueError()
            return SpeechSession(rid,Dummy()),lambda:None
        c=InputController(factory,lambda rid,cb,cancel:cb(rid,b"ab"))
        c.start();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual(c.snapshot().state,"error")
        c.start();wait(lambda:c.snapshot().state=="ready-to-stop");c.stop()
        wait(lambda:not c.job["worker"].is_alive());self.assertEqual(c.snapshot().finals,1)
        c.close()
        gate=threading.Event()
        class Slow(Dummy):
            def chunk(self,pcm):gate.wait(2);return "partial"
        def flood(rid,cb,cancel):
            for _ in range(100):
                if not cb(rid,b"ab"):break
            gate.set()
        c=InputController(lambda rid:(SpeechSession(rid,Slow()),lambda:None),flood,queue_size=1)
        c.start();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual(c.snapshot().error,"capture queue overflow");self.assertEqual(c.snapshot().finals,0);c.close()
    def test_cancel_during_refine(self):
        active=threading.Event();release=threading.Event()
        def refine(*a):
            active.set();release.wait(5);return "late"
        c=InputController(lambda rid:(SpeechSession(rid,Dummy(),refine),lambda:None),lambda rid,cb,cancel:cb(rid,b"ab"))
        c.start();wait(lambda:c.snapshot().state=="ready-to-stop");c.stop();wait(active.is_set)
        self.assertTrue(c.cancel());self.assertFalse(c.start());release.set()
        wait(lambda:not c.job["worker"].is_alive());self.assertEqual(c.snapshot().state,"cancelled")
        self.assertEqual(c.snapshot().finals,0);self.assertEqual(c.snapshot().text,"");c.close()

def actual(out):
    pre=[h.memory_floor(9)];time.sleep(5);pre.append(h.memory_floor(9))
    _,items=verified_inputs(SAMPLES,include_all=True)
    item=next(x for x in items if x[0]["cohort"]=="ascend" and x[0]["index"]==0)
    controller=real_controller(item,out.parent)
    root=tk.Tk();root.withdraw();window=Window(root,controller)
    try:
        window.start.invoke();assert not controller.start()
        wait(lambda:controller.snapshot().state=="ready-to-stop",root)
        old=controller.snapshot().request_id
        assert controller.snapshot().finals==0 and not controller.callback(old,b"ab")
        wait(lambda:str(window.stop.cget("state"))=="normal",root);window.stop.invoke();wait(lambda:not controller.job["worker"].is_alive(),root)
        wait(lambda:window.last==controller.snapshot(),root)
        v=controller.snapshot()
        assert v.state=="final" and v.finals==1 and v.drafts==1 and v.partials>0
        assert window.text.get("1.0","end-1c")==v.text and window.status.get()=="最终结果"
        units=h.normalize(item[3],True);edits=h.edit(units,h.normalize(v.text,True))
        result={"scope":"actual Tk controls and real Zipformer + FunASR public WAV replay; no physical microphone/key/clipboard, no new accuracy study","preflight_gib":pre,"fixture_sha256":item[0]["audio_sha256"],"partial_events":v.partials,"drafts":v.drafts,"finals":v.finals,"display_matches_final":True,"units":len(units),"edits":edits}
        # Repeat actual application start, then cancel before replay completes.
        wait(lambda:str(window.start.cget("state"))=="normal",root)
        window.start.invoke()
        wait(lambda:controller.snapshot().state in ("recording","ready-to-stop"),root)
        assert not controller.callback(old,b"ab")
        wait(lambda:str(window.cancel.cget("state"))=="normal",root)
        window.cancel.invoke();wait(lambda:not controller.job["worker"].is_alive(),root)
        wait(lambda:window.last==controller.snapshot(),root)
        assert controller.snapshot().state=="cancelled" and controller.snapshot().finals==0
        assert window.text.get("1.0","end-1c")==""
        result.update(repeat_actual_start_cancel=True,late_frame_rejected=True,closed=controller.close(),min_monitored_gib=controller.monitor_low[0])
        out.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
    finally:
        controller.close(60);root.destroy()
if __name__=="__main__":
    import sys
    if len(sys.argv)==2:actual(Path(sys.argv[1]))
    else:unittest.main()

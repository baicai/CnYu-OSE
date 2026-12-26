"""Input level acceptance using synthetic silence and hash-verified public PCM."""
import struct
import threading
import tkinter as tk
import unittest
from input_controller import InputController
from input_window import Window,SAMPLES
from session import SpeechSession
from test_input_window import Dummy,wait
from verify_natural_endpoint import verified_inputs


class Tests(unittest.TestCase):
    def test_real_tk_meter_and_pcm_identity(self):
        _,items=verified_inputs(SAMPLES,include_all=True)
        item=next(x for x in items if x[0]["cohort"]=="aishell" and x[0]["index"]==0)
        frames=[item[1][i:i+640] for i in range(0,len(item[1])-639,640)]
        speech=max(frames,key=lambda f:sum(x*x for (x,) in struct.iter_unpack("<h",f)))
        silence=b"\0"*640
        expected=[silence]*25+[speech]
        signal=threading.Event()
        received=[]
        class Stream(Dummy):
            def chunk(self,pcm):
                received.append(pcm)
                return "partial"
        def source(rid,callback,cancel,stop):
            for frame in expected[:-1]:
                if not callback(rid,frame):return
            while not (signal.is_set() or cancel.is_set() or stop.is_set()):cancel.wait(.01)
            if cancel.is_set() or stop.is_set():return
            callback(rid,speech)
            while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
        c=InputController(lambda rid:(SpeechSession(rid,Stream()),lambda:None),source,live=True)
        root=tk.Tk();root.withdraw();w=Window(root,c,live=True,copy_sink=lambda _t:None)
        try:
            self.assertIsNone(c.job)
            self.assertEqual(w.level.get(),0)
            w.press_to_record()
            wait(lambda:c.input_level().state=="quiet",root,timeout=5)
            wait(lambda:"很低" in w.level_notice.get(),root,timeout=5)
            self.assertEqual(w.level.get(),0)
            signal.set();wait(lambda:len(received)==26,root,timeout=5)
            wait(lambda:w.level.get()>0 and "有输入" in w.level_notice.get(),root,timeout=5)
            self.assertEqual(received,expected)
            self.assertEqual(c.snapshot().finals,0)
            wait(lambda:c.input_level().state=="no-frames",root,timeout=3)
            wait(lambda:"未收到" in w.level_notice.get(),root,timeout=5)
            self.assertEqual(w.level.get(),0)
            rid=c.snapshot().request_id
            w.cancel.invoke();wait(lambda:not c.job["worker"].is_alive(),root,timeout=5)
            wait(lambda:c.input_level().state=="inactive",root,timeout=5)
            self.assertFalse(c.callback(rid,speech));self.assertEqual(c.snapshot().finals,0)
            signal.clear();w.release_to_finish();wait(lambda:str(w.start.cget("state"))=="normal",root,timeout=3);w.start.invoke()
            wait(lambda:c.input_level().state=="quiet",root,timeout=3);wait(lambda:str(w.stop.cget("state"))=="normal",root,timeout=3);w.stop.invoke()
            wait(lambda:not c.job["worker"].is_alive(),root,timeout=5)
            self.assertEqual((c.snapshot().state,c.snapshot().finals),("final",1))
        finally:c.close(10);w.close()

    def test_capture_failure_visible_and_meter_resets(self):
        def fault(*args):raise RuntimeError("device failure")
        c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),fault,live=True)
        root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
        try:
            w.start.invoke();wait(lambda:c.snapshot().state=="error",root,timeout=5)
            wait(lambda:"设备异常" in w.level_notice.get(),root,timeout=5)
            self.assertEqual(w.level.get(),0);self.assertEqual(c.snapshot().finals,0)
        finally:c.close(10);w.close()

"""Product prewarm and bounded idle retention with real Tk and injected adapters."""
import threading,time,unittest,tkinter as tk
from unittest.mock import patch
from microphone_window import WarmRuntime,controller
from input_controller import InputController
from input_window import Window
from session import SpeechSession
from test_input_window import Dummy,wait
import microphone_window as mw

class Process:
    def __init__(self):self.dead=False
    def poll(self):return 0 if self.dead else None

class Tests(unittest.TestCase):
    def test_retention_expiry_and_memory_drop(self):
        for case in ('expiry','memory','close','take'):
            low=threading.Event();closed=[]
            def guard():
                if low.is_set():raise RuntimeError('pressure')
            class Stream:
                def close(self):closed.append(1)
            class Native:
                def close(self,force=False):self.force=force;closed.append(2)
            pool=WarmRuntime(guard,.1 if case=='expiry' else 180)
            pair=(Stream(),Native());self.assertTrue(pool.store(pair));self.assertTrue(pool.warm)
            if case=='take':
                self.assertIs(pool.take(),pair);self.assertFalse(pool.warm);self.assertEqual(closed,[]);pool.dispose(pair)
            if case=='memory':low.set()
            if case=='close':pool.close()
            wait(lambda:closed==[1,2],timeout=3)
            self.assertFalse(pool.warm);wait(pool.close,timeout=3)
            self.assertFalse(pool.store(pair));self.assertTrue(pair[1].force)
    def test_start_can_attach_to_preparing_and_release_before_ready_cancels(self):
        for release_early in (False,True):
            created=[];captured=[];closed=[];allow=threading.Event();entered=threading.Event()
            class Stream(Dummy):
                def __init__(self,*a):self.p=Process();created.append(self);entered.set();allow.wait(3)
                def close(self):self.p.dead=True;closed.append(self)
            def source(rid,cb,cancel,stop):
                captured.append(rid);cb(rid,b'ab'*320)
                while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
            with patch.object(mw.h,'Stream',Stream):
                c=controller(None,None,source=source,product_mode=True);root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
                try:
                    root.after_idle(c.prepare);wait(entered.is_set,root)
                    self.assertEqual(c.snapshot().state,'preparing');self.assertEqual(captured,[])
                    rid=c.snapshot().request_id;w.press_to_record();w.press_to_record()
                    self.assertEqual(c.snapshot().request_id,rid);self.assertEqual(c.snapshot().state,'starting')
                    if release_early:w.release_to_finish()
                    allow.set()
                    if not release_early:
                        wait(lambda:bool(captured),root);w.release_to_finish()
                    wait(lambda:not c.job['worker'].is_alive(),root)
                    self.assertEqual(len(created),1);self.assertEqual(len(captured),0 if release_early else 1)
                    self.assertEqual(c.snapshot().finals,0 if release_early else 1)
                    if release_early:self.assertFalse(c.warm_runtime.warm);self.assertTrue(closed)
                    else:
                        self.assertTrue(c.warm_runtime.warm);w.press_to_record();wait(lambda:len(captured)==2,root)
                        self.assertNotEqual(captured[0],captured[1]);self.assertEqual(len(created),1)
                        c.cancel();w.release_to_finish();wait(lambda:not c.job['worker'].is_alive(),root)
                        self.assertFalse(c.warm_runtime.warm);self.assertTrue(closed)
                finally:
                    allow.set();w.close();wait(lambda:c.close(.01),timeout=3)
                    try:root.destroy()
                    except tk.TclError:pass
if __name__=='__main__':unittest.main()

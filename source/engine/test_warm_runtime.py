"""Product prewarm and bounded idle retention with real Tk and injected adapters."""
import gc,threading,time,unittest,tkinter as tk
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

def close_window(root,w,c):
    c.close(3)
    try:w.close()
    except tk.TclError:pass
    try:
        if w._refresh_timer is not None:root.after_cancel(w._refresh_timer)
        root.destroy()
    except tk.TclError:pass

def close_window(root,w,c):
    c.close(3)
    try:w.close()
    except tk.TclError:pass
    try:
        if w._refresh_timer is not None:root.after_cancel(w._refresh_timer)
        root.destroy()
    except tk.TclError:pass

class Tests(unittest.TestCase):
    def setUp(self):gc.collect()
    def tearDown(self):gc.collect()
    def setUp(self):gc.collect()
    def tearDown(self):gc.collect()
    def test_retention_expiry_and_memory_drop(self):
        for case in ('expiry','memory','close','take'):
            low=threading.Event();closed=[]
            def guard():
                if low.is_set():raise RuntimeError('pressure')
            class Stream:
                def __init__(self):self.p=Process()
                def close(self):self.p.dead=True;closed.append(1)
            class Native:
                def __init__(self):self.p=Process()
                def close(self,force=False):self.p.dead=True;self.force=force;closed.append(2)
            pool=WarmRuntime(guard,.1 if case=='expiry' else 180)
            pair=(Stream(),Native());self.assertTrue(pool.store(pair));self.assertTrue(pool.warm)
            if case=='take':
                self.assertIs(pool.take(),pair);self.assertFalse(pool.warm);self.assertEqual(closed,[]);pool.dispose(pair)
            if case=='memory':low.set()
            if case=='close':pool.close()
            wait(lambda:closed==[1,2],timeout=3)
            self.assertFalse(pool.warm);wait(pool.close,timeout=3)
            self.assertFalse(pool.store(pair));self.assertTrue(pair[1].force)
    def test_start_can_attach_to_preparing_and_early_release_withdraws_intent(self):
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
                    if release_early:
                        w.release_to_finish()
                        self.assertEqual(c.snapshot().state,'preparing')
                    allow.set()
                    if release_early:
                        wait(lambda:c.snapshot().state=='prepared',root)
                        self.assertEqual(captured,[]);self.assertEqual(c.snapshot().finals,0)
                        self.assertTrue(c.job['worker'].is_alive());self.assertEqual(closed,[])
                        self.assertEqual(c.snapshot().request_id,rid)
                        w.press_to_record()
                    wait(lambda:bool(captured),root);w.release_to_finish()
                    wait(lambda:not c.job['worker'].is_alive(),root)
                    self.assertEqual(len(created),1);self.assertEqual(len(captured),1)
                    self.assertEqual(c.snapshot().finals,1)
                    self.assertTrue(c.warm_runtime.warm);w.press_to_record();wait(lambda:len(captured)==2,root)
                    self.assertNotEqual(captured[0],captured[1]);self.assertEqual(len(created),1)
                    c.cancel();w.release_to_finish();wait(lambda:not c.job['worker'].is_alive(),root)
                    self.assertFalse(c.warm_runtime.warm);self.assertTrue(closed)
                finally:
                    allow.set();close_window(root,w,c)
                del w,c,root
                gc.collect()
    def test_cold_hold_withdraws_and_focus_or_cancel_releases(self):
        for action in ('focus','cancel','close','memory'):
            created=[];captured=[];closed=[];allow=threading.Event();entered=threading.Event();low=threading.Event()
            class Stream(Dummy):
                def __init__(self,*a):self.p=Process();created.append(self);entered.set();allow.wait(3)
                def close(self):self.p.dead=True;closed.append(self)
            def source(*args):captured.append(args[0])
            def guard():
                if low.is_set():raise mw.RuntimeMemoryError('fixture pressure')
                return 9
            with patch.object(mw.h,'Stream',Stream),patch.object(mw.RuntimeMemoryGuard,'running',lambda self:guard()):
                c=controller(None,None,source=source,product_mode=True);root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
                try:
                    # No initial background prepare: direct cold F8 is the same
                    # reversible intent, but explicit cancellation remains terminal.
                    w.press_to_record();wait(entered.is_set,root);rid=c.snapshot().request_id
                    w.release_to_finish();assert c.snapshot().state=='preparing'
                    allow.set();wait(lambda:c.snapshot().state=='prepared',root)
                    self.assertEqual(c.snapshot().request_id,rid);self.assertEqual(captured,[])
                    if action=='focus':
                        with patch.object(root,'focus_get',return_value=None):w._hold_focus_out();root.update_idletasks()
                    elif action=='cancel':c.cancel()
                    elif action=='memory':low.set()
                    else:w.close()
                    wait(lambda:not c.job['worker'].is_alive(),root if action!='close' else None)
                    self.assertEqual(captured,[]);self.assertEqual(len(created),1);self.assertTrue(closed)
                    self.assertEqual(c.snapshot().finals,0);self.assertFalse(c.warm_runtime.warm)
                finally:
                    allow.set();close_window(root,w,c)
                del w,c,root
                gc.collect()
    def test_ready_release_race_does_not_start_source(self):
        ready=threading.Event();allow=threading.Event();calls=[];closed=[]
        def guard():ready.set();allow.wait(3)
        def factory(rid,cancel):return SpeechSession(rid,Dummy()),lambda:closed.append(rid)
        def source(rid,cb,cancel,stop):calls.append(rid)
        c=InputController(factory,source,live=True,cancel_aware=True,prepare_guard=guard,start_during_prepare=True)
        root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
        try:
            c.prepare();wait(ready.is_set,root);self.assertEqual(c.snapshot().state,'prepared')
            rid=c.snapshot().request_id
            w.press_to_record();self.assertEqual(c.snapshot().state,'starting')
            w.release_to_finish();self.assertEqual(c.snapshot().state,'prepared')
            allow.set();time.sleep(.15);root.update()
            self.assertEqual(calls,[]);self.assertTrue(c.job['worker'].is_alive())
            self.assertEqual(c.snapshot().request_id,rid);self.assertEqual(c.snapshot().finals,0)
            c.cancel();wait(lambda:not c.job['worker'].is_alive(),root)
            self.assertEqual(closed,[rid])
        finally:allow.set();close_window(root,w,c)
if __name__=='__main__':unittest.main()

"""Prepared session uses one worker, one explicit capture gesture, then disposes."""
import gc,threading,time,tkinter as tk,unittest
from input_controller import InputController
from input_window import Window
from session import SpeechSession
from test_input_window import Dummy,wait

class Tests(unittest.TestCase):
    def setUp(self):gc.collect()
    def tearDown(self):gc.collect()
    def make(self,seconds=60,guard=lambda:None):
        self.factories=[];self.calls=[];self.closed=[];self.allow=threading.Event()
        def factory(rid,cancel):
            self.factories.append(rid);self.allow.wait(3)
            return SpeechSession(rid,Dummy()),lambda:self.closed.append(rid)
        def source(rid,cb,cancel,stop):
            self.calls.append(rid);cb(rid,b"ab"*320)
            while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
        return InputController(factory,source,live=True,cancel_aware=True,prepare_guard=guard,prepare_seconds=seconds)

    def test_prepare_hold_and_button_same_worker(self):
        for gesture in ("f8","button"):
            c=self.make();root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
            try:
                self.assertTrue(c.prepare());self.assertFalse(c.prepare());self.assertFalse(c.start())
                w.press_to_record();w.release_to_finish()
                self.assertEqual(c.snapshot().state,"preparing")
                self.allow.set();wait(lambda:c.snapshot().state=="prepared",root)
                rid=c.snapshot().request_id;worker=c.job["worker"]
                self.assertEqual(self.calls,[]);self.assertEqual(c.input_level().state,"inactive")
                wait(lambda:str(w.start.cget("state"))=="normal",root)
                if gesture=="f8":w.press_to_record();w.press_to_record()
                else:w.start.invoke()
                wait(lambda:bool(self.calls),root)
                self.assertFalse(c.start());self.assertIs(c.job["worker"],worker)
                self.assertEqual(self.factories,[rid]);self.assertEqual(self.calls,[rid])
                if gesture=="f8":w.release_to_finish()
                else:c.stop()
                wait(lambda:not worker.is_alive(),root)
                self.assertEqual(c.snapshot().finals,1);self.assertEqual(self.closed,[rid])
            finally:self.allow.set();c.close(5);w.close()
            del w,root,c
            gc.collect()
    def test_cancel_timeout_close_guard(self):
        for case in ("cancel-loading","cancel-ready","timeout","close","guard"):
            failure=threading.Event()
            def guard():
                if failure.is_set():raise RuntimeError("RAM protection")
            c=self.make(.15 if case=="timeout" else 60,guard)
            self.assertTrue(c.prepare())
            if case=="cancel-loading":c.cancel();self.allow.set()
            else:
                self.allow.set();wait(lambda:c.snapshot().state=="prepared")
                if case=="cancel-ready":self.assertTrue(c.cancel())
                if case=="close":self.assertTrue(c.close(3))
                if case=="guard":failure.set()
            wait(lambda:not c.job["worker"].is_alive(),timeout=3)
            self.assertEqual(self.calls,[]);self.assertEqual(c.snapshot().finals,0)
            self.assertEqual(c.snapshot().state,"error" if case=="guard" else "cancelled")
            self.assertEqual(self.closed,self.factories)
            c.close()
    def test_early_release_prepared_before_capture(self):
        # A guard checkpoint can hold the worker before capture thread launch.
        entered=threading.Event();release=threading.Event()
        def guard():entered.set();release.wait(3)
        c=self.make(guard=guard);root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
        try:
            c.prepare();self.allow.set();wait(entered.is_set,root)
            w.press_to_record();w.release_to_finish();release.set()
            wait(lambda:not c.job["worker"].is_alive(),root)
            self.assertEqual(self.calls,[]);self.assertEqual(c.snapshot().state,"cancelled")
        finally:release.set();c.close(5);w.close()


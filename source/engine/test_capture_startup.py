"""Startup readiness/cancellation with injected adapters and real Tk, no microphone."""
import threading,time,tkinter as tk,unittest
from unittest.mock import patch
import microphone_window as mw
from input_window import Window
from test_input_window import Dummy,wait


class Tests(unittest.TestCase):
    def test_no_artificial_wait_and_readiness_before_capture(self):
        started=threading.Event();captured=threading.Event();closed=[]
        class Stream(Dummy):
            def __init__(self,*a):self.p=None
            def start(self):started.set()
            def close(self):closed.append(True)
        def source(rid,cb,cancel,stop):
            assert started.is_set()
            cb(rid,b"ab"*320);captured.set()
            while not (stop.is_set() or cancel.is_set()):cancel.wait(.01)
        with patch.object(mw.h,"memory_floor",return_value=12),patch.object(mw.h,"Stream",Stream):
            c=mw.controller(None,None,source=source)
            root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
            try:
                self.assertIsNone(c.job);self.assertFalse(captured.is_set())
                t=time.monotonic();w.press_to_record();wait(captured.is_set,root,timeout=3)
                self.assertLess(time.monotonic()-t,3)
                w.release_to_finish()
                wait(lambda:not c.job["worker"].is_alive(),root,timeout=3)
                self.assertEqual(c.snapshot().finals,1);self.assertTrue(closed)
            finally:c.close(5);w.close()

    def test_release_while_adapter_initializes_closes_without_capture(self):
        initializing=threading.Event();allow=threading.Event();captured=[];closed=[]
        class Stream(Dummy):
            def __init__(self,*a):self.p=None;initializing.set();allow.wait(3)
            def close(self):closed.append(True)
        def source(*a):captured.append(True)
        with patch.object(mw.h,"memory_floor",return_value=12),patch.object(mw.h,"Stream",Stream):
            c=mw.controller(None,None,source=source)
            root=tk.Tk();root.withdraw();w=Window(root,c,live=True)
            try:
                w.press_to_record();wait(initializing.is_set,root,timeout=3)
                self.assertEqual(c.snapshot().state,"starting")
                w.release_to_finish();allow.set()
                wait(lambda:not c.job["worker"].is_alive(),root,timeout=3)
                self.assertEqual((c.snapshot().state,c.snapshot().finals),("cancelled",0))
                self.assertEqual(captured,[]);self.assertTrue(closed)
            finally:allow.set();c.close(5);w.close()

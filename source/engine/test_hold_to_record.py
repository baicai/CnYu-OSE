"""Local window-only hold gesture acceptance; no real mic/key/clipboard."""
import threading
import tkinter as tk
import unittest
from unittest.mock import patch

from input_controller import InputController
from input_window import Window, SAMPLES
from session import SpeechSession
from test_input_window import Dummy, wait
from verify_natural_endpoint import verified_inputs


class Tests(unittest.TestCase):
    def make_window(self, *, gate=None):
        # Real permitted public PCM, not microphone or OS keyboard input.
        _,items=verified_inputs(SAMPLES,include_all=True)
        item=next(x for x in items if x[0]["cohort"]=="aishell" and x[0]["index"]==0)
        frames=item[1][:640*4]
        self.assertEqual(len(frames),640*4)
        received=[];interactions=[];sent=threading.Event()
        class Stream(Dummy):
            def chunk(self,pcm):
                received.append(pcm)
                return "partial"
        def factory(rid,cancel):
            interactions.append(rid)
            if gate is not None:gate.wait(5)
            return SpeechSession(rid,Stream()),lambda:None
        def source(rid,callback,cancel,stop):
            for offset in range(0,len(frames),640):
                if not callback(rid,frames[offset:offset+640]):return
            sent.set()
            while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
        c=InputController(factory,source,live=True,cancel_aware=True)
        root=tk.Tk();root.withdraw()
        copied=[]
        w=Window(root,c,live=True,copy_sink=copied.append)
        self.assertTrue(root.bind("<KeyPress-F8>"))
        self.assertTrue(root.bind("<KeyRelease-F8>"))
        self.assertTrue(root.bind("<FocusOut>"))
        return root,c,w,sent,received,interactions,copied,frames

    def test_hold_repeat_release_exactly_once_and_manual_control(self):
        root,c,w,sent,received,interactions,copied,frames=self.make_window()
        try:
            self.assertIsNone(c.job)
            self.assertEqual(w.press_to_record(),"break")
            rid=c.snapshot().request_id
            for _ in range(5):w.press_to_record()
            wait(sent.is_set,root)
            wait(lambda:len(received)==4,root)
            self.assertEqual(c.snapshot().request_id,rid)
            self.assertEqual(len(interactions),1)
            self.assertEqual(b"".join(received),frames)
            self.assertEqual(c.snapshot().finals,0)
            self.assertFalse(w.copy_result())
            self.assertEqual(w.release_to_finish(),"break")
            w.release_to_finish()
            wait(lambda:not c.job["worker"].is_alive(),root)
            wait(lambda:str(w.copy.cget("state"))=="normal",root)
            self.assertEqual((c.snapshot().state,c.snapshot().finals),("final",1))
            self.assertEqual(copied,[])
            w.copy.invoke();self.assertEqual(copied,[c.snapshot().text])
            # Manual Start owns its request independently from an F8 gesture.
            sent.clear()
            wait(lambda:str(w.start.cget("state"))=="normal",root)
            w.start.invoke()
            wait(sent.is_set,root)
            w.press_to_record();w.release_to_finish()
            self.assertEqual(c.snapshot().state,"recording")
            c.stop()
            wait(lambda:not c.job["worker"].is_alive(),root)
            self.assertEqual(c.snapshot().finals,1)
        finally:c.close(10);w.close()

    def test_early_release_does_not_open_capture_or_produce_final(self):
        gate=threading.Event()
        root,c,w,sent,received,interactions,copied,frames=self.make_window(gate=gate)
        try:
            w.press_to_record()
            wait(lambda:bool(interactions),root)
            self.assertEqual(c.snapshot().state,"starting")
            w.release_to_finish()
            self.assertIn("取消",w.hold_notice.get())
            gate.set()
            wait(lambda:not c.job["worker"].is_alive(),root)
            self.assertFalse(sent.is_set());self.assertEqual(received,[])
            self.assertEqual((c.snapshot().state,c.snapshot().finals),("cancelled",0))
            self.assertFalse(w.copy_result());self.assertEqual(copied,[])
        finally:gate.set();c.close(10);w.close()

    def test_focus_loss_cancels_owned_recording_and_latches_repeat(self):
        root,c,w,sent,received,interactions,copied,frames=self.make_window()
        try:
            w.press_to_record();wait(sent.is_set,root)
            # Moving between own controls is not a window loss.
            with patch.object(root,"focus_get",return_value=w.stop):
                w._hold_focus_out();root.update_idletasks()
                self.assertEqual(c.snapshot().state,"recording")
            # Actual Tk after-idle callback, injected focus rather than
            # stealing the user's desktop focus during automated acceptance.
            with patch.object(root,"focus_get",return_value=None):
                w._hold_focus_out();root.update_idletasks()
            wait(lambda:not c.job["worker"].is_alive(),root)
            self.assertEqual((c.snapshot().state,c.snapshot().finals),("cancelled",0))
            self.assertIn("已取消",w.hold_notice.get())
            old=c.snapshot().request_id
            w.press_to_record()  # returning with key still held cannot restart
            self.assertEqual(c.snapshot().request_id,old)
            w.release_to_finish() # explicit release re-arms
            sent.clear();w.press_to_record();wait(sent.is_set,root)
            self.assertNotEqual(c.snapshot().request_id,old)
            w.release_to_finish();wait(lambda:not c.job["worker"].is_alive(),root)
            self.assertEqual(c.snapshot().finals,1)
        finally:c.close(10);w.close()

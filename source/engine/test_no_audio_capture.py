"""Real Tk no-input feedback; no physical microphone or model."""
import gc, threading, tkinter as tk, unittest
from input_controller import InputController
from input_window import Window
from session import SpeechSession
from test_input_window import Dummy, wait

class Tests(unittest.TestCase):
    def test_stop_without_pcm_and_retry(self):
        for gesture in ("button", "f8"):
            with self.subTest(gesture=gesture):
                captured=[]; closed=[]; finished=[]; copied=[]
                class Stream(Dummy):
                    def finish(self):
                        finished.append(True)
                        return super().finish()
                def factory(rid):
                    return SpeechSession(rid,Stream()), lambda:closed.append(rid)
                def source(rid,cb,cancel,stop):
                    captured.append(rid)
                    if len(captured)==2:cb(rid,b"ab"*320)
                    while not (cancel.is_set() or stop.is_set()):cancel.wait(.01)
                c=InputController(factory,source,live=True)
                root=tk.Tk();root.withdraw();w=Window(root,c,live=True,copy_sink=copied.append)
                try:
                    if gesture=="f8":w.press_to_record()
                    else:w.start.invoke()
                    wait(lambda:len(captured)==1,root)
                    wait(lambda:c.input_level().state=="no-frames",root,timeout=4)
                    if gesture=="f8":w.release_to_finish()
                    else:w.stop.invoke()
                    wait(lambda:not c.job["worker"].is_alive(),root,timeout=5)
                    self.assertEqual(c.snapshot().error,"capture no audio")
                    self.assertEqual((c.snapshot().state,c.snapshot().finals,c.snapshot().text),("error",0,""))
                    wait(lambda:"\u672a\u6536\u5230\u97f3\u9891" in w.status.get(),root,timeout=3)
                    self.assertIn("\u672a\u6536\u5230",w.level_notice.get())
                    self.assertEqual(w.level.get(),0)
                    self.assertFalse(w.copy_result())
                    self.assertEqual(finished,[])
                    self.assertEqual(copied,[])
                    self.assertEqual(len(closed),1)
                    wait(lambda:str(w.start.cget("state"))=="normal",root)
                    w.start.invoke();wait(lambda:len(captured)==2 and c.job["bytes"]>0,root)
                    wait(lambda:str(w.stop.cget("state"))=="normal",root)
                    w.stop.invoke();wait(lambda:not c.job["worker"].is_alive(),root)
                    self.assertEqual((c.snapshot().state,c.snapshot().finals),("final",1))
                    self.assertEqual(finished,[True])
                    self.assertEqual(len(closed),2)
                    self.assertNotEqual(captured[0],captured[1])
                    self.assertEqual(copied,[])
                finally:
                    c.close(5);w.close()
                del w,c,root
                gc.collect()

if __name__=="__main__":unittest.main()

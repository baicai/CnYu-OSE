"""Actual Tk idle readiness with controlled worker process lifecycle."""
import gc,tkinter as tk,unittest
from input_controller import InputController
from input_window import Window
from microphone_window import WarmRuntime
from test_input_window import wait

class Process:
    def __init__(self):self.dead=False
    def poll(self):return 1 if self.dead else None
class Adapter:
    def __init__(self):self.p=Process();self.closed=0
    def close(self,force=False):self.p.dead=True;self.closed+=1

class Tests(unittest.TestCase):
    def test_idle_worker_death_and_partial_dual(self):
        for mode in ("single","dual-ready","dual-stream-only"):
            with self.subTest(mode=mode):
                dual=mode!="single"
                pool=WarmRuntime(lambda:None);stream=Adapter();native=Adapter() if mode=="dual-ready" else None
                c=InputController(lambda *a:None,lambda *a:None,live=True,prepare_guard=lambda:None,idle_close=pool.close)
                c.warm_runtime=pool
                root=tk.Tk();root.withdraw();w=Window(root,c,live=True,dual=dual)
                try:
                    self.assertTrue(pool.store((stream,native)))
                    if mode!="dual-stream-only":
                        wait(lambda:"\u6a21\u578b\u5df2\u9a7b\u7559" in w.warm_notice.get(),root,timeout=2)
                    self.assertTrue(pool.warm)
                    if dual:
                        if native:native.p.dead=True
                        wait(lambda:"\u6821\u6b63\u6a21\u578b\u9700\u91cd\u65b0\u51c6\u5907" in w.warm_notice.get(),root,timeout=2)
                        self.assertTrue(pool.warm)
                        self.assertEqual(stream.closed,0)
                        self.assertIsNone(c.job)
                    stream.p.dead=True
                    wait(lambda:not pool.warm,root,timeout=2)
                    wait(lambda:stream.closed==1,root,timeout=2)
                    self.assertNotIn("\u6a21\u578b\u5df2\u9a7b\u7559",w.warm_notice.get())
                    self.assertIsNone(c.job)
                    if native:self.assertEqual(native.closed,1)
                    self.assertFalse(pool.disposing)
                    self.assertIsNone(pool.slot)
                finally:
                    c.close(5);w.close()
                del w,c,root
                gc.collect()

if __name__=="__main__":unittest.main()

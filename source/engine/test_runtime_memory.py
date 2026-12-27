"""Product RAM/commit gate and error routing; no model or microphone access."""
import tkinter as tk,unittest
from unittest.mock import patch
from runtime_memory import MemoryReading, RuntimeMemoryError, RuntimeMemoryGuard, read_windows_memory
from input_controller import InputController
from input_window import Window
import microphone_window as mw

class Tests(unittest.TestCase):
    def test_single_and_dual_exact_thresholds(self):
        for dual,required in ((False,3.5),(True,4.25)):
            self.assertEqual(RuntimeMemoryGuard(dual,reader=lambda:MemoryReading(required,required)).start(),required)
            for reading in (MemoryReading(required-.01,12),MemoryReading(12,required-.01)):
                with self.assertRaisesRegex(RuntimeMemoryError,fr"{required:.2f} GiB"):
                    RuntimeMemoryGuard(dual,reader=lambda:reading).start()
    def test_running_reserve_and_refiner(self):
        self.assertEqual(RuntimeMemoryGuard(reader=lambda:MemoryReading(2,2)).running(),2)
        for x in (MemoryReading(1.99,4),MemoryReading(4,1.99)):
            with self.assertRaisesRegex(RuntimeMemoryError,"2.00 GiB"):RuntimeMemoryGuard(reader=lambda:x).running()
        self.assertEqual(RuntimeMemoryGuard(True,reader=lambda:MemoryReading(2.75,2.75)).start_refiner(),2.75)
        with self.assertRaises(RuntimeMemoryError):RuntimeMemoryGuard(True,reader=lambda:MemoryReading(4,2.74)).start_refiner()
    def test_query_error_not_generic_oom(self):
        def fail():raise OSError('private detail not shown')
        with self.assertRaisesRegex(RuntimeMemoryError,"无法读取系统内存状态") as err:RuntimeMemoryGuard(reader=fail).start()
        self.assertNotIn('private detail',str(err.exception))
    def test_current_guard_prevents_before_mic_constructor(self):
        with patch.object(mw,'RuntimeMemoryGuard',return_value=RuntimeMemoryGuard(reader=lambda:MemoryReading(4,2.7))), patch.object(mw,'Microphone') as mic:
            with self.assertRaisesRegex(RuntimeMemoryError,"2.70 GiB"):mw.controller(None,0)
            mic.assert_not_called()
    def test_resource_drop_is_explicit_and_no_capture(self):
        source=lambda *args:self.fail('capture must not start')
        guard=RuntimeMemoryGuard(reader=lambda:MemoryReading(3,1))
        c=InputController(lambda rid:guard.start(),source,live=True)
        self.assertTrue(c.start());c.job['worker'].join(1)
        self.assertEqual(c.snapshot().state,'error');self.assertIn('提交余量 1.00 GiB',c.snapshot().error)
    def test_visible_actual_tk_failure_and_retry(self):
        root=tk.Tk();root.withdraw()
        guard=RuntimeMemoryGuard(reader=lambda:MemoryReading(3,2.1))
        c=InputController(lambda rid:guard.start(),lambda *args:self.fail('capture opened'),live=True)
        try:
            window=Window(root,c,live=True)
            self.assertTrue(c.start());c.job['worker'].join(1);root.after_cancel(window._refresh_timer);window.refresh();root.update_idletasks()
            self.assertIn('可用物理 3.00 GiB',window.status.get());self.assertIn('提交余量 2.10 GiB',window.status.get());self.assertIn('3.50 GiB',window.status.get());self.assertIn('重试',window.status.get());self.assertEqual(str(window.start.cget('state')),'normal')
        finally:window.close()
    def test_old_resource_report_cannot_cancel_new_request(self):
        c=InputController(lambda rid:None,lambda *args:None)
        c.resource_failure('not-a-current-job','memory');self.assertEqual(c.snapshot().state,'idle')
    def test_actual_windows_read_only(self):
        x=read_windows_memory();self.assertGreater(x.physical_gib,0);self.assertGreaterEqual(x.commit_gib,0)
        print(f'actual memory snapshot: physical={x.physical_gib:.2f} GiB, commit={x.commit_gib:.2f} GiB')

if __name__=='__main__':unittest.main()

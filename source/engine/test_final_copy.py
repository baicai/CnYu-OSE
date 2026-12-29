"""Final-only explicit Copy control; never access system clipboard in tests."""
import json,threading,time,tkinter as tk,unittest
from pathlib import Path
from input_controller import InputController
from input_window import Window,real_controller,SAMPLES
from session import SpeechSession
from test_input_window import Dummy,wait
from verify_natural_endpoint import verified_inputs
import verify_local_engine as h

def prohibit_clipboard(root):
    calls=[]
    def fail(*a,**kw):
        calls.append(True)
        raise AssertionError("real clipboard must not be touched")
    root.clipboard_clear=fail;root.clipboard_append=fail;root.clipboard_get=fail
    return calls

class Tests(unittest.TestCase):
    def test_complete_result_visible_while_cleanup_is_pending(self):
        entered=threading.Event();release=threading.Event();copied=[]
        def cleanup():
            entered.set();release.wait(5)
        c=InputController(lambda rid:(SpeechSession(rid,Dummy(),lambda *a:"fixture result"),cleanup),
                          lambda rid,cb,cancel:cb(rid,b"ab"))
        root=tk.Tk();root.withdraw();calls=prohibit_clipboard(root)
        w=Window(root,c,copy_sink=copied.append)
        try:
            self.assertTrue(c.start());wait(lambda:c.snapshot().state=="ready-to-stop",root,timeout=2)
            self.assertTrue(c.stop());wait(entered.is_set,root,timeout=2)
            wait(lambda:w.last==c.snapshot(),root,timeout=2)
            self.assertEqual(w.text.get("1.0","end-1c"),"fixture result")
            self.assertIn("\u6b63\u5728\u91ca\u653e",w.status.get())
            self.assertEqual(str(w.start.cget("state")),"disabled")
            self.assertEqual(str(w.copy.cget("state")),"disabled")
            self.assertFalse(w.copy_result());self.assertFalse(c.start())
            release.set();wait(lambda:str(w.copy.cget("state"))=="normal",root,timeout=2)
            self.assertEqual(w.status.get(),"\u6700\u7ec8\u7ed3\u679c")
            self.assertTrue(w.copy_result());self.assertEqual(copied,["fixture result"])
            self.assertEqual(calls,[])
        finally:
            release.set();c.close(10);root.destroy()

    def test_final_only_copy_and_failure_recovery(self):
        seen=[];fails=[True]
        def sink(text):
            if fails[0]:raise RuntimeError()
            seen.append(text)
        active=threading.Event();release=threading.Event()
        def refine(*a):
            active.set();release.wait(5);return "最终文本"
        c=InputController(lambda rid:(SpeechSession(rid,Dummy(),refine),lambda:None),lambda rid,cb,cancel:cb(rid,b"ab"))
        root=tk.Tk();root.withdraw();calls=prohibit_clipboard(root)
        w=Window(root,c,copy_sink=sink)
        try:
            assert not w.copy_result() and str(w.copy.cget("state"))=="disabled"
            w.start.invoke();wait(lambda:c.snapshot().state=="ready-to-stop",root)
            assert not w.copy_result()
            wait(lambda:str(w.stop.cget("state"))=="normal",root);w.stop.invoke();wait(active.is_set,root)
            assert not w.copy_result() and not seen
            release.set();wait(lambda:not c.job["worker"].is_alive(),root)
            wait(lambda:str(w.copy.cget("state"))=="normal",root)
            w.copy.invoke();self.assertEqual(w.copy_status.get(),"复制失败，请重试")
            fails[0]=False;w.copy.invoke()
            self.assertEqual((seen,w.copy_status.get()),(["最终文本"],"已复制识别结果"))
            self.assertFalse(calls)
            wait(lambda:str(w.start.cget("state"))=="normal",root)
            w.start.invoke()
            self.assertFalse(w.copy_result()) # stale button cannot export old result
            wait(lambda:c.snapshot().state=="ready-to-stop",root);c.cancel()
            wait(lambda:not c.job["worker"].is_alive(),root)
            wait(lambda:w.last==c.snapshot(),root)
            self.assertEqual(w.copy_status.get(),"");self.assertFalse(w.copy_result())
            self.assertEqual(seen,["最终文本"]);self.assertFalse(calls)
        finally:
            release.set();c.close(10);root.destroy()

def actual(out):
    pre=[h.memory_floor(9)];time.sleep(5);pre.append(h.memory_floor(9))
    _,items=verified_inputs(SAMPLES,include_all=True)
    item=next(x for x in items if x[0]["cohort"]=="aishell" and x[0]["index"]==0)
    # Original approved clip: test UI behavior only, not another accuracy study.
    c=real_controller(item,out.parent)
    root=tk.Tk();root.withdraw();clipboard_calls=prohibit_clipboard(root);copied=[]
    w=Window(root,c,copy_sink=copied.append)
    try:
        assert not w.copy_result();w.start.invoke()
        wait(lambda:c.snapshot().state=="ready-to-stop",root)
        assert not w.copy_result() and not copied
        wait(lambda:str(w.stop.cget("state"))=="normal",root);w.stop.invoke()
        wait(lambda:not c.job["worker"].is_alive(),root)
        wait(lambda:str(w.copy.cget("state"))=="normal",root)
        v=c.snapshot();assert v.state=="final" and v.finals==1
        assert w.text.get("1.0","end-1c")==v.text and not copied
        # Standard Text selection, with exportselection disabled and no copy
        # event. The exact final is exported only to the injected in-memory sink.
        w.text.tag_add("sel","1.0","end-1c")
        assert w.text.get("sel.first","sel.last")==v.text
        w.copy.invoke();assert copied==[v.text] and w.copy_status.get()=="已复制识别结果"
        assert not clipboard_calls
        result={"scope":"actual controlled public replay and Tk final selection/copy control; sink injected; no clipboard/mic or new accuracy study",
                "fixture_sha256":item[0]["audio_sha256"],"preflight_gib":pre,
                "min_monitored_gib":c.monitor_low[0],"partials":v.partials,"drafts":v.drafts,
                "finals":v.finals,"selected_matches_final":True,"sink_writes":len(copied),
                "sink_matches_final":True,"clipboard_calls":len(clipboard_calls),"closed":c.close()}
        out.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
    finally:c.close(60);root.destroy()

if __name__=="__main__":
    import sys
    if len(sys.argv)==2:actual(Path(sys.argv[1]))
    else:unittest.main()

class FinalEditTests(unittest.TestCase):
    def test_explicit_edit_restore_and_new_session_isolation(self):
        copied=[]
        results=iter(["PCB draft", "new result"])
        c=InputController(lambda rid:(SpeechSession(rid,Dummy(),lambda *a:next(results)),lambda:None),
                          lambda rid,cb,cancel:cb(rid,b"ab"))
        root=tk.Tk();root.withdraw();calls=prohibit_clipboard(root)
        w=Window(root,c,copy_sink=copied.append)
        try:
            assert not w.edit_result() and not w.restore_result()
            c.start();wait(lambda:c.snapshot().state=="ready-to-stop",root)
            assert not w.edit_result()
            assert c.stop();wait(lambda:str(w.copy.cget("state"))=="normal",root)
            original=c.snapshot()
            wait(lambda:str(w.edit.cget("state"))=="normal",root)
            w.edit.invoke();assert str(w.text.cget("state"))=="normal"
            w.text.delete("1.0","end");w.text.insert("1.0","PCB corrected")
            wait(lambda:w.text.get("1.0","end-1c")=="PCB corrected",root)
            assert c.snapshot()==original and original.finals==1
            wait(lambda:w.copy.cget("text")=="复制修订文本",root)
            w.copy.invoke();assert copied==["PCB corrected"] and w.copy_status.get()=="已复制修订文本"
            w.text.delete("1.0","end");assert not w.copy_result()
            wait(lambda:str(w.restore.cget("state"))=="normal",root)
            w.restore.invoke();assert str(w.text.cget("state"))=="disabled"
            assert w.copy_result() and copied==["PCB corrected","PCB draft"]
            assert w.edit_result();w.text.delete("1.0","end");w.text.insert("1.0","discard me")
            assert c.start();assert not w.copy_result() and not w.edit_result()
            wait(lambda:c.snapshot().state=="ready-to-stop",root);assert c.stop()
            wait(lambda:str(w.copy.cget("state"))=="normal" and c.snapshot().text=="new result",root)
            assert str(w.text.cget("state"))=="disabled" and w.text.get("1.0","end-1c")=="new result"
            assert w.copy_result() and copied[-1]=="new result"
            assert w.edit_result();w.text.delete("1.0","end");w.text.insert("1.0","cancel me")
            assert c.start();wait(lambda:c.snapshot().state=="ready-to-stop",root);assert c.cancel()
            wait(lambda:w.last==c.snapshot() and c.snapshot().state=="cancelled",root)
            assert not w.copy_result() and not w.restore_result() and not calls
            assert copied==["PCB corrected","PCB draft","new result"]
        finally:c.close(10);root.destroy()

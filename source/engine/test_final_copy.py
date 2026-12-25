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

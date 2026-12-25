"""Session-PCM refinement contract and actual alternate public replay via mic factory."""
import base64,importlib.util,json,threading,time,tkinter as tk,unittest
from pathlib import Path
from input_controller import InputController
from input_window import Replay,Window,ROOT,SAMPLES
from microphone_window import controller
from session import SpeechSession
from test_input_window import Dummy,wait
from verify_natural_endpoint import verified_inputs
import verify_local_engine as h

spec=importlib.util.spec_from_file_location("native",ROOT/"source/adapters/native_funasr_ipc.py")
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)

class Tests(unittest.TestCase):
    def test_strict_pcm(self):
        payload={"requestId":"test","pcmBase64":base64.b64encode(b"ab"*1600).decode()}
        self.assertEqual(native.parse_session_pcm(json.dumps(payload).encode()),("test",b"ab"*1600))
        for invalid in ({**payload,"path":"anything"},{**payload,"requestId":"../invalid"},
                        {**payload,"pcmBase64":"a"}, {**payload,"pcmBase64":base64.b64encode(b"ab").decode()}):
            with self.assertRaises(ValueError):native.parse_session_pcm(json.dumps(invalid).encode())
        with self.assertRaises(ValueError):native.parse_request(json.dumps(payload).encode(),set())
    def test_fallback(self):
        def failure(*a):raise TimeoutError()
        s=SpeechSession("test",Dummy(),failure,fallback_on_refiner_error=True)
        s.start();s.feed(b"ab");draft,final=s.finish()
        self.assertEqual((draft.phase,final.phase,final.source,final.text),("draft","final","stream-fallback","draft"))
        self.assertTrue(final.committable)
        self.assertEqual(s.buffer,b"")
    def test_error_empty_and_default(self):
        for fn in (lambda *a:"",lambda *a:(_ for _ in ()).throw(ValueError())):
            s=SpeechSession("test",Dummy(),fn,fallback_on_refiner_error=True)
            s.start();s.feed(b"ab")
            self.assertEqual(s.finish()[-1].source,"stream-fallback")
        s=SpeechSession("default",Dummy(),lambda *a:"")
        s.start();s.feed(b"ab");self.assertEqual(s.finish()[-1].phase,"error")
    def test_cancel_late_fallback(self):
        go=threading.Event();release=threading.Event()
        def factory(rid,cancel):
            def slow(*a):
                go.set();release.wait(5);raise TimeoutError()
            return SpeechSession(rid,Dummy(),slow,fallback_on_refiner_error=True),lambda:None
        c=InputController(factory,lambda rid,cb,cancel:cb(rid,b"ab"),cancel_aware=True)
        c.start();wait(lambda:c.snapshot().state=="ready-to-stop");c.stop();wait(go.is_set)
        c.cancel();release.set();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((c.snapshot().state,c.snapshot().finals,c.snapshot().text),("cancelled",0,""));c.close()

def actual(out):
    pre=[h.memory_floor(9)];time.sleep(5);pre.append(h.memory_floor(9))
    _,items=verified_inputs(SAMPLES,include_all=True)
    item=next(x for x in items if x[0]["cohort"]=="aishell" and x[0]["index"]==2)
    replay=Replay(item[1])
    def inject(rid,callback,cancel,stop):
        # Real original public PCM; no microphone or private audio.
        replay(rid,callback,cancel)
    c=controller(None,None,enable_refiner=True,source=inject)
    root=tk.Tk();root.withdraw();w=Window(root,c,live=True,dual=True)
    try:
        w.start.invoke()
        wait(lambda:c.snapshot().state=="ready-to-stop",root)
        assert c.snapshot().finals==0
        wait(lambda:str(w.stop.cget("state"))=="normal",root);w.stop.invoke()
        wait(lambda:not c.job["worker"].is_alive(),root)
        wait(lambda:w.last==c.snapshot(),root)
        v=c.snapshot()
        assert v.state=="final" and v.final_source=="refiner" and v.finals==1 and v.drafts==1
        assert w.text.get("1.0","end-1c")==v.text
        units=h.normalize(item[3],False);edits=h.edit(units,h.normalize(v.text,False))
        evidence={"scope":"real alternate frozen public WAV through exact mic factory, session PCM pipe; no actual microphone, private audio, files or new accuracy claim","fixture_sha256":item[0]["audio_sha256"],"preflight_gib":pre,"min_monitored_gib":c.monitor_low[0],"partials":v.partials,"drafts":v.drafts,"finals":v.finals,"final_source":v.final_source,"display_matches":True,"units":len(units),"edits":edits,"closed":c.close()}
        out.write_text(json.dumps(evidence,indent=2),encoding="utf8");print(json.dumps(evidence))
    finally:
        c.close(60);root.destroy()

if __name__=="__main__":
    import sys
    if len(sys.argv)==2:actual(Path(sys.argv[1]))
    else:unittest.main()

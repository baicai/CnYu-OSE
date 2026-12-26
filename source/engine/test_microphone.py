"""No microphone opening: actual device capability enumeration, injected lifecycle."""
import json,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
import microphone
from session import MAX_BYTES
from microphone import Microphone,devices
from input_controller import InputController
from session import SpeechSession
from test_input_window import Dummy,wait

class FakeSDK:
    class PortAudioError(Exception):pass
    class CallbackAbort(Exception):pass
    class CallbackStop(Exception):pass
    def __init__(self,deny=False):
        self.opened=0;self.closed=0;self.entered=threading.Event()
        self.deny=deny
    def check_input_settings(self,**kw):
        if self.deny:raise self.PortAudioError("denied")
    def RawInputStream(self,**kw):
        self.opened+=1
        sdk=self
        class Fake:
            active=True
            def __enter__(self):
                kw["callback"](b"ab"*320,320,None,None)
                sdk.entered.set()
                return self
            def __exit__(self,*a):
                self.active=False;sdk.closed+=1
        return Fake()

class LimitSDK(FakeSDK):
    def RawInputStream(self,**kw):
        self.opened+=1
        sdk=self
        class Fake:
            active=True
            def __enter__(self):
                try:
                    for _ in range(MAX_BYTES//640+1):
                        kw["callback"](b"ab"*320,320,None,None)
                except sdk.CallbackStop:
                    self.active=False
                sdk.entered.set()
                return self
            def __exit__(self,*a):
                self.active=False;sdk.closed+=1
        return Fake()

class Tests(unittest.TestCase):
    def test_start_stop_release(self):
        sdk=FakeSDK()
        c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),Microphone(sdk,2),live=True)
        self.assertEqual(sdk.opened,0);c.start();wait(sdk.entered.is_set)
        self.assertTrue(c.stop());wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((sdk.opened,sdk.closed,c.snapshot().finals),(1,1,1));self.assertTrue(c.close())
    def test_exact_45_second_sample_limit(self):
        sdk=LimitSDK();seen=[]
        Microphone(sdk,2)("request",lambda r,pcm:seen.append(len(pcm)) or True,
                          threading.Event(),threading.Event())
        self.assertEqual((sdk.opened,sdk.closed,len(seen),sum(seen)),(1,1,2250,MAX_BYTES))

    def test_sample_limit_waits_for_explicit_confirmation_or_cancel(self):
        for confirm in (True,False):
            sdk=LimitSDK()
            c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),Microphone(sdk,2),live=True)
            with patch.object(microphone,"MAX_BYTES",1280):
                c.start();wait(lambda:c.snapshot().state=="ready-to-stop")
                self.assertEqual((sdk.opened,sdk.closed,c.snapshot().finals),(1,1,0))
                self.assertTrue(c.stop() if confirm else c.cancel())
                wait(lambda:not c.job["worker"].is_alive())
                self.assertEqual(c.snapshot().finals,int(confirm))
                self.assertEqual(c.snapshot().state,"final" if confirm else "cancelled")
                c.close()

    def test_limit_in_actual_tk_controls(self):
        import tkinter as tk
        from input_window import Window
        sdk=LimitSDK();copied=[]
        c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),Microphone(sdk,2),live=True)
        root=tk.Tk();root.withdraw()
        w=Window(root,c,live=True,copy_sink=copied.append)
        try:
            with patch.object(microphone,"MAX_BYTES",1280):
                w.start.invoke()
                wait(lambda:c.snapshot().state=="ready-to-stop",root)
                wait(lambda:str(w.stop.cget("state"))=="normal",root)
                self.assertIn("45",w.status.get())
                self.assertFalse(w.copy_result())
                self.assertEqual((sdk.opened,sdk.closed,c.snapshot().finals),(1,1,0))
                w.stop.invoke()
                wait(lambda:str(w.copy.cget("state"))=="normal",root)
                self.assertEqual(c.snapshot().finals,1)
                w.copy.invoke()
                self.assertEqual(copied,[c.snapshot().text])
        finally:c.close(10);root.destroy()

    def test_cancel_release(self):
        sdk=FakeSDK()
        c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),Microphone(sdk,2),live=True)
        c.start();wait(sdk.entered.is_set);c.cancel();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((sdk.opened,sdk.closed,c.snapshot().finals),(1,1,0));c.close()
    def test_permission_failure_recovery_and_no_early_stream(self):
        sdk=FakeSDK(deny=True)
        source=Microphone(sdk,2)
        already=threading.Event();already.set()
        source("old",lambda *a:False,already,threading.Event());self.assertEqual(sdk.opened,0)
        c=InputController(lambda rid:(SpeechSession(rid,Dummy()),lambda:None),source,live=True)
        c.start();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((sdk.opened,c.snapshot().state,c.snapshot().finals),(0,"error",0))
        sdk.deny=False;c.start();wait(sdk.entered.is_set);c.stop();wait(lambda:not c.job["worker"].is_alive())
        self.assertEqual((sdk.opened,sdk.closed,c.snapshot().finals),(1,1,1));c.close()

def actual(out):
    import sounddevice as sd
    count=0
    original=sd.RawInputStream
    def forbidden(*a,**kw):
        nonlocal count
        count+=1
        raise AssertionError("enumeration must never open a microphone")
    sd.RawInputStream=forbidden
    try:
        total=sum(d["max_input_channels"]>0 for d in sd.query_devices())
        supported=devices(sd)
        assert count==0 and len(supported)<=total
        idle_window=False
        if supported:
            import tkinter as tk
            from input_window import Window
            from microphone_window import controller
            root=tk.Tk();root.withdraw()
            c=controller(sd,supported[0][0]);w=Window(root,c,live=True)
            root.update()
            assert c.job is None and count==0 and str(w.stop.cget("state"))=="disabled"
            assert c.close()
            root.destroy();idle_window=True
    finally:sd.RawInputStream=original
    result={"sounddevice":sd.__version__,"portaudio":sd.get_portaudio_version()[1],"input_devices":total,"compatible_16khz_mono_pcm16":len(supported),"streams_opened":count,"real_idle_tk_no_worker":idle_window,"scope":"actual device capability enumeration only; names, audio and IDs not recorded; no mic stream"}
    out.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
if __name__=="__main__":
    import sys
    if len(sys.argv)==2:actual(Path(sys.argv[1]))
    else:unittest.main()

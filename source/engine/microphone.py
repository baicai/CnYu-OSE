"""Optional local mic source, using mature PortAudio via sounddevice.

Import/enumeration does not open a stream. Only explicit GUI Start invokes
the source. Stop or cancel releases RawInputStream. No recording on disk.
"""
import threading
import time
from session import MAX_BYTES

def devices(sd):
    result=[]
    for index,device in enumerate(sd.query_devices()):
        if device["max_input_channels"]<1:
            continue
        try:
            sd.check_input_settings(device=index,channels=1,dtype="int16",samplerate=16000)
        except sd.PortAudioError:
            continue
        result.append((index,device["name"]))
    return result

class Microphone:
    def __init__(self,sd,device):
        self.sd,self.device=sd,device
    def __call__(self,rid,callback,cancel,stop):
        if cancel.is_set() or stop.is_set():
            return
        sd=self.sd
        sd.check_input_settings(device=self.device,channels=1,dtype="int16",samplerate=16000)
        if cancel.is_set() or stop.is_set():
            return
        fault=threading.Event()
        def capture(data,frames,timing,status):
            if stop.is_set() or cancel.is_set():
                raise sd.CallbackAbort
            if status or frames!=320:
                fault.set()
                raise sd.CallbackAbort
            if not callback(rid,bytes(data)):
                if not (cancel.is_set() or stop.is_set()):
                    fault.set()
                raise sd.CallbackAbort
        try:
            # Raw callback is the mature library capture path, not a custom
            # device implementation. 320 samples PCM16 = 20ms.
            with sd.RawInputStream(device=self.device,samplerate=16000,
                                   channels=1,dtype="int16",blocksize=320,
                                   callback=capture) as stream:
                began=time.monotonic()
                while not (cancel.is_set() or stop.is_set()):
                    if fault.is_set() or not stream.active:
                        raise RuntimeError("capture ended unexpectedly")
                    if time.monotonic()-began > MAX_BYTES/32000:
                        raise RuntimeError("capture limit reached")
                    cancel.wait(.02)
                if fault.is_set():
                    raise RuntimeError("capture failed")
        finally:
            # The context manager stops/closes even on callback abort.
            pass

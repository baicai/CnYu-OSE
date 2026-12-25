"""Optional mic window; explicitly selected device, stream-only recognition."""
import threading, time, tkinter as tk
from tkinter import ttk
from input_controller import InputController
from input_window import Window, ROOT, SAMPLES
from microphone import devices, Microphone
from session import SpeechSession
import verify_local_engine as h

def controller(sd,device):
    def factory(rid):
        h.memory_floor(8);time.sleep(5);h.memory_floor(8)
        parent=ROOT/"data/workspace/_tmp"
        handles=[];done=threading.Event()
        def supervise():
            while not done.wait(.2):
                try:h.memory_floor(6.01);continue
                except Exception:pass
                for stream in list(handles):
                    p=getattr(stream,"p",None)
                    if p and p.poll() is None:p.terminate()
                return
        class Guarded(h.Stream):
            def __init__(self):
                handles.append(self);super().__init__(SAMPLES/"zipformer-98590b7",parent)
        watch=threading.Thread(target=supervise,daemon=True);watch.start()
        try:stream=Guarded();h.memory_floor(6.01)
        except BaseException:
            done.set();watch.join(1)
            for s in handles:s.close()
            raise
        def cleanup():
            done.set();watch.join(1);stream.close()
        # Existing native refiner is intentionally not used with arbitrary audio.
        return SpeechSession(rid,stream),cleanup
    return InputController(factory,Microphone(sd,device),live=True)

def main():
    import sounddevice as sd
    root=tk.Tk();root.title("CnYu OSE · 选择录音设备");root.geometry("580x180")
    frame=ttk.Frame(root,padding=20);frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="选择录音设备（不会自动开启麦克风）").pack(anchor="w")
    options=devices(sd)
    choice=ttk.Combobox(frame,state="readonly",values=[f"{i}: {name}" for i,name in options])
    choice.pack(fill="x",pady=12)
    info=tk.StringVar(value="选择设备后进入录入窗口，再点击开始。" if options else "未找到支持 16kHz 单声道的录音设备。")
    ttk.Label(frame,textvariable=info).pack(anchor="w")
    def enter():
        selected=choice.current()
        if selected<0:return
        try:h.memory_floor(8)
        except Exception:info.set("当前内存不足，未打开麦克风。");return
        frame.destroy()
        Window(root,controller(sd,options[selected][0]),live=True)
    ttk.Button(frame,text="进入录入窗口",command=enter,state="normal" if options else "disabled").pack(anchor="w",pady=8)
    root.mainloop()
if __name__=="__main__":main()

"""Optional mic window; explicit device and local refinement choice."""
import threading, time, tkinter as tk
from tkinter import ttk
from input_controller import InputController, StartupCancelled
from input_window import Window, ROOT, SAMPLES
from microphone import devices, Microphone
from session import SpeechSession
import verify_local_engine as h
from runtime_memory import RuntimeMemoryGuard, RuntimeMemoryError

def controller(sd,device,*,enable_refiner=False,source=None):
    """Both live mic and public replay use this exact session factory."""
    import base64,json,queue
    from session import checked_text
    # Explicit public replay/research keeps its original high resource limits.
    # Only a real, user-selected microphone uses the bounded product policy.
    guard=RuntimeMemoryGuard(enable_refiner) if source is None else None
    start_guard=guard.start if guard else lambda:h.memory_floor(9 if enable_refiner else 8)
    run_guard=guard.running if guard else lambda:h.memory_floor(6.01)
    refiner_guard=guard.start_refiner if guard else lambda:h.memory_floor(9)
    refiner_ready_guard=guard.running if guard else lambda:h.memory_floor(9)
    low=[start_guard()]
    def factory(rid,cancel):
        if cancel.is_set():
            raise StartupCancelled()
        # The mature adapters explicitly acknowledge readiness. Resource checks
        # are enforced before starting them, while loading, and after readiness,
        # rather than an unconditional five-second sleep on each user gesture.
        start_guard()
        parent=ROOT/"data/workspace/_tmp"
        handles=[];done=threading.Event();halted=threading.Event();ready=threading.Event()
        native=stream=None
        def supervise():
            while not done.wait(.2):
                abort_startup=cancel.is_set() and not ready.is_set()
                try:
                    available=run_guard() if guard else h.memory_floor(0);low[0]=min(low[0],available)
                    if (guard or available>=6.01) and not abort_startup:continue
                    if not guard and available<6.01:halted.set();cancel.set()
                except RuntimeMemoryError as exc:
                    halted.set();c.resource_failure(rid,str(exc));cancel.set()
                except Exception:halted.set();cancel.set()
                for obj in list(handles):
                    try:
                        handle=getattr(obj,"h",None)
                        if handle and h.resident.K.WaitForSingleObject(handle,0)==258:
                            h.resident.K.TerminateProcess(handle,1)
                        p=getattr(obj,"p",None)
                        if p and p.poll() is None:p.terminate()
                    except OSError:pass
                if halted.is_set():return
        class Guarded(h.Stream):
            def __init__(self):
                handles.append(self);super().__init__(SAMPLES/"zipformer-98590b7",parent)
            def chunk(self,pcm):
                try:run_guard()
                except RuntimeMemoryError as exc:
                    c.resource_failure(rid,str(exc));raise
                return super().chunk(pcm)
        watch=threading.Thread(target=supervise,daemon=True);watch.start()
        def cleanup():
            done.set();watch.join(1)
            try:
                if stream:stream.close()
            finally:
                if native:native.close(force=True)
        try:
            if cancel.is_set():raise StartupCancelled()
            stream=Guarded();run_guard()
            if cancel.is_set():raise StartupCancelled()
            if enable_refiner and not cancel.is_set():
                try:
                    refiner_guard()
                    native=h.resident.Session(ROOT/"data/workspace/funasr-native-20261224",session_pcm=True)
                    handles.append(native);native.start();refiner_ready_guard()
                except Exception:
                    if native:native.close(force=True)
                    native=None
            if halted.is_set():raise RuntimeError("RAM protection")
            if cancel.is_set():raise StartupCancelled()
            ready.set()
            def refine(request,pcm):
                if not native or halted.is_set() or cancel.is_set():
                    raise RuntimeError("refiner unavailable")
                if not 3200<=len(pcm)<=16000*2*45 or len(pcm)%2:
                    raise ValueError("invalid session PCM")
                deadline=time.monotonic()+5
                sent=threading.Event();write_failed=threading.Event()
                def send():
                    try:
                        native.p.stdin.write(json.dumps({"requestId":request,"pcmBase64":base64.b64encode(pcm).decode("ascii")})+"\n")
                        native.p.stdin.flush()
                    except Exception:write_failed.set()
                    finally:sent.set()
                writer=threading.Thread(target=send,daemon=True);writer.start()
                try:
                    while not (cancel.is_set() or halted.is_set()):
                        if sent.wait(.05):
                            if write_failed.is_set():raise RuntimeError("refiner transport")
                            break
                        if time.monotonic()>=deadline:raise TimeoutError("refiner transport deadline")
                    while not (cancel.is_set() or halted.is_set()):
                        left=deadline-time.monotonic()
                        if left<=0:raise TimeoutError("refiner deadline")
                        try:response=native.read(min(.1,left))
                        except queue.Empty:continue
                        if cancel.is_set() or response.get("requestId")!=request or "error" in response:
                            raise RuntimeError("invalid refinement")
                        return checked_text(response["text"])
                    raise RuntimeError("refiner cancelled")
                except Exception:
                    native.close(force=True)
                    raise
                finally:
                    writer.join(1)
            return SpeechSession(rid,stream,refine if enable_refiner else None,
                                 fallback_on_refiner_error=enable_refiner),cleanup
        except BaseException as exc:
            cleanup()
            for obj in handles:
                if isinstance(obj,h.Stream):obj.close()
            if cancel.is_set() and not halted.is_set():
                raise StartupCancelled() from exc
            raise
    c=InputController(factory,source if source is not None else Microphone(sd,device),
                      live=True,cancel_aware=True,prepare_guard=run_guard)
    c.monitor_low=low
    return c

def main():
    import sounddevice as sd
    root=tk.Tk();root.title("CnYu OSE · 选择录音设备");root.geometry("580x240")
    frame=ttk.Frame(root,padding=20);frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="选择录音设备（不会自动开启麦克风）").pack(anchor="w")
    options=devices(sd)
    choice=ttk.Combobox(frame,state="readonly",values=[f"{i}: {name}" for i,name in options])
    choice.pack(fill="x",pady=12)
    use_refiner=tk.BooleanVar(value=False)
    ttk.Checkbutton(frame,text="启用整句校正（需要更多内存）",variable=use_refiner).pack(anchor="w")
    info=tk.StringVar(value="选择设备后进入录入窗口，再点击开始。" if options else "未找到支持 16kHz 单声道的录音设备。")
    ttk.Label(frame,textvariable=info,wraplength=520).pack(anchor="w")
    def enter():
        selected=choice.current()
        if selected<0:return
        enabled=use_refiner.get()
        try:
            selected_controller=controller(sd,options[selected][0],enable_refiner=enabled)
        except RuntimeMemoryError as exc:
            info.set(str(exc));return
        except Exception:
            info.set("无法初始化录音组件，请检查设备后重试。");return
        frame.destroy()
        Window(root,selected_controller,live=True,dual=enabled)
    ttk.Button(frame,text="进入录入窗口",command=enter,state="normal" if options else "disabled").pack(anchor="w",pady=8)
    root.mainloop()
if __name__=="__main__":main()

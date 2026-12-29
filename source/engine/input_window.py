"""Local Windows public-audio replay window. No microphone or OS input hooks."""
import base64,json,os,threading,time,tkinter as tk
from pathlib import Path
from tkinter import ttk
from input_controller import InputController
from session import SpeechSession
import verify_local_engine as h
from verify_natural_endpoint import verified_inputs

ROOT=Path(__file__).resolve().parents[2]
SAMPLES=Path(os.environ.get("CNYU_OSE_EXISTING_SAMPLES",r"D:\code\.webcodex-worktrees\tasks-candidate-resume-8d63f92c\Task\.local-test-tmp\asr-baseline-20261224"))
NATIVE=ROOT/"data/workspace/funasr-native-20261224"

class Replay:
    def __init__(self, pcm):
        self.pcm=pcm
    def __call__(self,rid,callback,cancel):
        start=time.monotonic()
        for pos in range(0,len(self.pcm),640):
            frame=self.pcm[pos:pos+640]
            if cancel.wait(max(0,start+(pos+len(frame))/32000-time.monotonic())):
                return
            if not callback(rid,frame):
                return

def real_controller(item,temp, dual=True):
    row,pcm,_,_=item
    if dual:
        payload=next(x for x in h.resident.fixture_payloads(SAMPLES) if x["sha256"]==row["audio_sha256"])
    low=[h.memory_floor(9 if dual else 8)]
    def factory(rid):
        h.memory_floor(9 if dual else 8)
        handles=[]; halted=threading.Event(); done=threading.Event()
        def supervise():
            while not done.wait(.2):
                try:
                    available=h.memory_floor(0);low[0]=min(low[0],available)
                    if available>=6.01: continue
                except Exception: pass
                halted.set()
                for obj in list(handles):
                    try:
                        handle=getattr(obj,"h",None)
                        if handle and h.resident.K.WaitForSingleObject(handle,0)==258:
                            h.resident.K.TerminateProcess(handle,1)
                        child=getattr(obj,"p",None)
                        if child is not None and child.poll() is None:child.terminate()
                    except OSError:pass
                return
        class Guarded(h.Stream):
            def __init__(self):
                handles.append(self)
                super().__init__(SAMPLES/"zipformer-98590b7",temp)
            def chunk(self,pcm):
                if halted.is_set():raise RuntimeError("RAM protection")
                h.memory_floor(6.01)
                return super().chunk(pcm)
        def close():
            done.set();watchdog.join(1)
            try:
                if stream:stream.close()
            finally:
                if native:native.close(force=True)
        stream=native=None
        watchdog=threading.Thread(target=supervise,daemon=True);watchdog.start()
        try:
            stream=Guarded()
            if dual:
                h.memory_floor(9)
                native=h.resident.Session(NATIVE)
                handles.append(native)
                native.start()
                h.memory_floor(9)
            def refine(request, received):
                # Research worker enforces exact frozen original WAV. No arbitrary
                # microphone or partially replayed data can reach this worker.
                if halted.is_set():raise RuntimeError("RAM protection")
                h.memory_floor(6.01)
                if received!=pcm: raise ValueError("incomplete public fixture")
                response,_=native.request({"requestId":request,"wavBase64":payload["wavBase64"]},deadline=30)
                if response.get("requestId")!=request or "error" in response: raise RuntimeError("refiner failed")
                return response["text"]
            return SpeechSession(rid,stream,refine if dual else None),close
        except BaseException:
            close()
            raise
    controller=InputController(factory,Replay(pcm))
    controller.monitor_low=low
    return controller

class Window:
    def __init__(self,root,controller,*,live=False,dual=False,copy_sink=None):
        self.root,self.controller=root,controller
        self.live=live
        self.dual=dual
        self.copy_sink=copy_sink if copy_sink is not None else self._clipboard_write
        root.title("CnYu OSE · 离线语音录入研究")
        root.geometry("640x490" if live else "580x385")
        body=ttk.Frame(root,padding=20);body.pack(fill="both",expand=True)
        ttk.Label(body,text="离线语音录入",font=("Microsoft YaHei UI",16)).pack(anchor="w")
        ttk.Label(body,text=("仅本机麦克风 · 流式+整句校正 · 不保存录音" if dual else "仅本机麦克风 · 流式识别单遍 · 不保存录音") if live else "公开样本回放 · 不使用麦克风或快捷键 · 仅手动复制结果").pack(anchor="w",pady=(4,14))
        self.status=tk.StringVar(value="等待开始")
        ttk.Label(body,textvariable=self.status,wraplength=590).pack(anchor="w")
        if live:
            self.level=tk.IntVar(value=0)
            self.level_notice=tk.StringVar(value="录音电平：未开始")
            ttk.Label(body,textvariable=self.level_notice).pack(anchor="w",pady=(6,0))
            ttk.Progressbar(body,variable=self.level,maximum=100,mode="determinate").pack(fill="x")
        self.text=tk.Text(body,height=6,wrap="word",state="disabled",exportselection=False)
        # Explicit button is the sole output action. Selection stays local.
        self.text.bind("<<Copy>>",lambda event:"break")
        self.text.bind("<<Cut>>",lambda event:"break")
        self.text.pack(fill="both",expand=True,pady=10)
        if live:
            ttk.Label(body,text="单次最多45秒；达到上限暂停录音，仍可确认或取消。").pack(anchor="w")
            self.hold_notice=tk.StringVar(value="本窗口内按住 F8 录音，松开确认；加载未完成松开取消。")
            ttk.Label(body,textvariable=self.hold_notice).pack(anchor="w")
        buttons=ttk.Frame(body);buttons.pack(fill="x")
        self.prepare=None
        self.warm_notice=None
        if live and controller.prepare_guard is not None:
            self.prepare=ttk.Button(buttons,text="准备识别",command=controller.prepare)
            self.prepare.pack(side="left",padx=(0,8))
            self.warm_notice=tk.StringVar(value="加载模型不采集麦克风。")
            ttk.Label(body,textvariable=self.warm_notice).pack(anchor="w",pady=(6,0))
        self.start=ttk.Button(buttons,text="开始",command=controller.start)
        self.stop=ttk.Button(buttons,text="停止并确认结果",command=controller.stop)
        self.cancel=ttk.Button(buttons,text="取消",command=controller.cancel)
        self.copy=ttk.Button(buttons,text="复制识别结果",command=self.copy_result,state="disabled")
        for b in (self.start,self.stop,self.cancel,self.copy):b.pack(side="left",padx=(0,8))
        self.editing=False
        correction=ttk.Frame(body);correction.pack(fill="x",pady=(6,0))
        self.edit=ttk.Button(correction,text="编辑结果",command=self.edit_result,state="disabled")
        self.restore=ttk.Button(correction,text="还原原文",command=self.restore_result,state="disabled")
        self.edit.pack(side="left",padx=(0,8));self.restore.pack(side="left")
        self.copy_status=tk.StringVar(value="")
        ttk.Label(body,textvariable=self.copy_status).pack(anchor="w",pady=(6,0))
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.last=None;self.closing=False
        self._hold_key_down=False;self._hold_request=None;self._withdrawn_request=None;self._refresh_timer=None
        if live:
            root.bind("<KeyPress-F8>",self.press_to_record,add="+")
            root.bind("<KeyRelease-F8>",self.release_to_finish,add="+")
            root.bind("<FocusOut>",self._hold_focus_out,add="+")
        self.refresh()
    def press_to_record(self,event=None):
        # Local toplevel binding only. Autorepeat must not create a new session,
        # and pressing while ordinary Start is active must never own that job.
        if not self.live:return "break"
        if self._hold_key_down:return "break"
        self._hold_key_down=True
        if not self.closing and self.controller.start():
            self._hold_request=self.controller.snapshot().request_id
            self._withdrawn_request=None
            self.hold_notice.set("请保持按住 F8，等待录音就绪后说话。")
        return "break"
    def release_to_finish(self,event=None):
        self._hold_key_down=False
        rid=self._hold_request;self._hold_request=None
        if not self.closing and rid:
            result=self.controller.release_hold(rid)
            if result=="finish":
                self.hold_notice.set("已松开 F8，正在确认本次结果。")
            elif result=="withdrawn":
                self._withdrawn_request=rid
                self.hold_notice.set("已取消本次录音，模型继续准备；准备好后重新按住 F8。")
            elif result=="cancelled":
                self.hold_notice.set("启动尚未完成，已取消；本次不会产生识别结果。")
        return "break"
    def _hold_focus_out(self,event=None):
        # Tk also emits FocusOut when focus moves between own child controls.
        # Check the settled focus on the next idle before cancelling.
        if self._hold_request or self._withdrawn_request:
            self.root.after_idle(self._cancel_if_focus_lost)
    def _cancel_if_focus_lost(self):
        if self.closing or not (self._hold_request or self._withdrawn_request):return
        focus=self.root.focus_get()
        if focus is not None and focus.winfo_toplevel()==self.root:return
        if self._withdrawn_request and not self._hold_request:
            rid=self._withdrawn_request;self._withdrawn_request=None
            view=self.controller.snapshot()
            if rid==view.request_id and view.state in ("preparing","prepared"):
                self.controller.cancel()
                self.hold_notice.set("已离开窗口，准备已取消。")
            return
        rid=self._hold_request;self._hold_request=None
        if rid==self.controller.snapshot().request_id:
            self.controller.cancel()
            self.hold_notice.set("离开录入窗口，已取消；重新按下并松开 F8 可复位。")
        # Keep the key-down latch until a release inside this window re-arms
        # it; returning focus during physical autorepeat cannot reopen a mic.

    def refresh(self):
        v=self.controller.snapshot()
        if self._withdrawn_request and (v.request_id!=self._withdrawn_request or v.state not in ("preparing","prepared")):
            self._withdrawn_request=None
        if v!=self.last:
            self.copy_status.set("")
            self.editing=False
            labels={"preparing":"正在准备本地模型（未录音）","prepared":"模型已准备，可开始录入（未录音）","idle":"等待开始","starting":"加载本地模型","recording":"识别中（回放）",
                    "ready-to-stop":"回放结束，点击停止生成最终结果","finishing":"整句校正中",
                    "cancelling":"正在取消","cancelled":"已取消","final":"最终结果","error":"识别失败，请重新开始"}
            if self.live:
                labels["ready-to-stop"]="已达45秒上限，请点击停止确认结果或取消"
                labels.update(recording="麦克风识别中",finishing="整句校正中" if self.dual else "正在生成最终结果")
            if v.final_source=="stream-fallback":
                labels["final"]="最终结果（校正未完成，保留流式结果）"
            if v.state in ("cancelling","finishing") and v.error=="capture release pending":
                labels[v.state]="录音设备仍在释放，请等待（不会重新录音）"
            if self.live and v.state=="error" and (v.error.startswith(("启动识别内存不足", "识别运行内存不足", "启动整句校正内存不足", "无法读取系统内存状态"))):
                labels["error"]=v.error+" 释放内存后重试。"
            if self.live and v.state=="error" and v.error=="capture no audio":
                labels["error"]="未收到音频，未生成识别结果；请检查麦克风或等待有输入后重试。"
            self.status.set(labels[v.state])
            self.text.configure(state="normal");self.text.delete("1.0","end")
            self.text.insert("1.0",v.text);self.text.configure(state="disabled")
            self.last=v
        if self.warm_notice is not None:
            pool=getattr(self.controller,"warm_runtime",None)
            if pool:
                readiness=pool.readiness(self.dual)
                if readiness=="ready":
                    notice="模型已驻留，可快速开始；空闲3分钟或内存不足自动释放。"
                elif readiness=="stream-only":
                    notice="流式模型仍在；校正模型需重新准备，下次开始时将尝试加载。"
                else:
                    notice="准备模型不采集麦克风；点击开始或按住 F8 才开始录音。"
                self.warm_notice.set(notice)
            else:self.warm_notice.set("手动准备模型，不采集麦克风；60秒内开始录入。")
        if self.live:
            meter=self.controller.input_level()
            self.level.set(meter.percent)
            messages={
                "inactive":"录音电平：未采集",
                "waiting":"录音电平：等待输入",
                "signal":"录音电平：有输入",
                "quiet":"录音电平：输入很低，请检查麦克风或靠近说话",
                "no-frames":"录音电平：未收到音频，请检查录音设备",
            }
            self.level_notice.set(messages["no-frames"] if v.state=="error" and v.error=="capture no audio" else
                                  "录音设备异常，请检查设备后重试" if v.state=="error" and v.error.startswith("capture") else messages[meter.state])
        busy=self.controller.job and self.controller.job["worker"].is_alive()
        # A final event is visible before the worker finishes closing or
        # retaining its resources. Explain why the controls are still disabled,
        # without resetting the rendered result or overriding the fallback.
        if v.state=="final":
            final_label=("最终结果（校正未完成，保留流式结果）"
                         if v.final_source=="stream-fallback" else "最终结果")
            label=final_label+"，正在释放本次录入资源，请稍候。" if busy else final_label
            if self.status.get()!=label:self.status.set(label)
        self.start.configure(state="disabled" if (busy and v.state!="prepared" and not (v.state=="preparing" and self.controller.start_during_prepare)) or self.closing else "normal")
        if self.prepare is not None:self.prepare.configure(state="disabled" if busy or self.closing else "normal")
        self.stop.configure(state="normal" if (v.state=="ready-to-stop" or self.live and v.state=="recording") and not self.closing else "disabled")
        self.cancel.configure(state="normal" if v.state in ("preparing","prepared","starting","recording","ready-to-stop","finishing") and not self.closing else "disabled")
        available=self._copy_available(v)
        result=self.text.get("1.0","end-1c")
        self.copy.configure(state="normal" if available and result.strip() else "disabled",
                            text="复制修订文本" if self.editing and result!=v.text else "复制识别结果")
        self.edit.configure(state="normal" if available and not self.editing else "disabled")
        self.restore.configure(state="normal" if available and self.editing else "disabled")
        if self.closing and self.controller.close():
            self.root.destroy();return
        self._refresh_timer=self.root.after(30,self.refresh)
    def _copy_available(self,v):
        job=self.controller.job
        return (not self.closing and v==self.last and v.state=="final"
                and v.finals==1 and bool(v.text)
                and (not job or not job["worker"].is_alive()))
    def edit_result(self):
        v=self.controller.snapshot()
        if not self._copy_available(v):return False
        self.editing=True
        self.text.configure(state="normal")
        self.text.focus_set()
        self.copy_status.set("编辑仅影响本次复制文本，不修改原识别结果")
        return True
    def restore_result(self):
        v=self.controller.snapshot()
        if not self._copy_available(v) or not self.editing:return False
        self.text.configure(state="normal");self.text.delete("1.0","end")
        self.text.insert("1.0",v.text);self.text.configure(state="disabled")
        self.editing=False;self.copy_status.set("")
        return True
    def _clipboard_write(self,text):
        # No read, automatic copy, global hotkey or external app activation.
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
    def copy_result(self):
        v=self.controller.snapshot()
        if not self._copy_available(v):return False
        result=self.text.get("1.0","end-1c")
        if not result.strip() or (not self.editing and result!=v.text):return False
        try:
            self.copy_sink(result)
        except Exception:
            self.copy_status.set("复制失败，请重试")
            return False
        self.copy_status.set("已复制修订文本" if self.editing and result!=v.text else "已复制识别结果")
        return True
    def close(self):
        self.closing=True
        self._hold_request=None;self._withdrawn_request=None;self._withdrawn_request=None
        if self._refresh_timer is not None:
            self.root.after_cancel(self._refresh_timer)
            self._refresh_timer=None
        self.controller.close()
        self.refresh()

def main():
    pre=[h.memory_floor(9)];time.sleep(5);pre.append(h.memory_floor(9))
    _,items=verified_inputs(SAMPLES,include_all=True)
    temp=ROOT/"data/workspace/_tmp"
    controller=real_controller(next(x for x in items if x[0]["cohort"]=="ascend" and x[0]["index"]==0),temp)
    win=tk.Tk();Window(win,controller);win.mainloop()

if __name__=="__main__":main()

"""Memory admission for the interactive microphone; not a benchmark policy."""
from dataclasses import dataclass
import ctypes

GIB = 1024 ** 3
# Exact prior base worker high-water commit about 757 MiB. Budget 1.5 GiB for
# startup/model/UI/transient load, plus independent 2 GiB OS reserve. The
# optional refiner is additional 0.75 GiB (prior isolated peak ~230 MB).
RESERVE_GIB = 2.0
STREAM_BUDGET_GIB = 1.5
REFINER_BUDGET_GIB = 0.75

@dataclass(frozen=True)
class MemoryReading:
    physical_gib: float
    commit_gib: float

class RuntimeMemoryError(RuntimeError):
    """Only fixed safe memory diagnostics, never raw device or worker details."""

def read_windows_memory():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in (
            "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile", "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]
    m = MS(); m.dwLength = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise RuntimeMemoryError("无法读取系统内存状态，请稍后重试。")
    return MemoryReading(m.ullAvailPhys / GIB, m.ullAvailPageFile / GIB)

class RuntimeMemoryGuard:
    def __init__(self, enable_refiner=False, *, reader=read_windows_memory):
        self.enable_refiner = enable_refiner
        self.reader = reader

    def _require(self, minimum, phase):
        try:
            reading = self.reader()
        except RuntimeMemoryError:
            raise
        except Exception as exc:
            raise RuntimeMemoryError("无法读取系统内存状态，请稍后重试。") from exc
        if not (reading.physical_gib >= minimum and reading.commit_gib >= minimum):
            raise RuntimeMemoryError(f"{phase}内存不足：可用物理 {reading.physical_gib:.2f} GiB、提交余量 {reading.commit_gib:.2f} GiB；两项均需 {minimum:.2f} GiB。")
        return reading.physical_gib

    def start(self):
        return self._require(RESERVE_GIB + STREAM_BUDGET_GIB + (REFINER_BUDGET_GIB if self.enable_refiner else 0), "启动识别")

    def start_refiner(self):
        return self._require(RESERVE_GIB + REFINER_BUDGET_GIB, "启动整句校正")

    def running(self):
        return self._require(RESERVE_GIB, "识别运行")

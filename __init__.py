"""
ComfyUI-TorchMonitor
Zero-config, fixed position, NVML, no console spam
"""
import ctypes, json, os, time, psutil, threading
from server import PromptServer   # 仅用于挂脚本

INTERVAL = 2
JSON_FILE = os.path.join(os.path.dirname(__file__), "web", "extensions", "torch_monitor.json")
os.makedirs(os.path.dirname(JSON_FILE), exist_ok=True)
_STOP = threading.Event()

class _Mem(ctypes.Structure):
    # Order verified against nvidia-smi on driver 621.47: total, free, used.
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong),
                ("used", ctypes.c_ulonglong)]


class _Util(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


def _open_nvml():
    try:
        lib = ctypes.WinDLL("nvml.dll")
    except OSError:
        return None
    if lib.nvmlInit_v2() != 0:
        return None
    dev = ctypes.c_void_p()
    if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev)) != 0:
        return None
    name = ctypes.create_string_buffer(96)
    if lib.nvmlDeviceGetName(dev, name, 96) != 0:
        return None
    return lib, dev, name.value.decode("utf-8", "replace")


_NVML = _open_nvml()


def _gpu():
    if _NVML is None:
        return {"gpu": "No GPU"}
    lib, dev, name = _NVML
    mem, util, temp = _Mem(), _Util(), ctypes.c_int(0)
    if lib.nvmlDeviceGetMemoryInfo(dev, ctypes.byref(mem)) != 0:
        return {"gpu": "GPU Error"}
    lib.nvmlDeviceGetUtilizationRates(dev, ctypes.byref(util))
    lib.nvmlDeviceGetTemperature(dev, 0, ctypes.byref(temp))
    return {"gpu": f"{name}  {mem.used >> 20}/{mem.total >> 20}MB  {util.gpu}%  {temp.value}°C"}

def _write():
    while not _STOP.is_set():
        data = {
            "cpu": f"{psutil.cpu_percent(interval=None):.1f}%",
            "ram": f"{psutil.virtual_memory().percent:.1f}%",
            **_gpu()
        }
        with open(JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
        time.sleep(INTERVAL)

# 注册前端脚本（官方 extensions 目录已自动映射）
PromptServer.instance.app.router.add_static("/extensions", path=os.path.join(os.path.dirname(__file__), "web", "extensions"))

# 启动后台线程
threading.Thread(target=_write, daemon=True).start()

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
WEB_DIRECTORY = "web"

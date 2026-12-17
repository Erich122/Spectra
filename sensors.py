"""Windows telemetry. All temperatures are in degrees Celsius."""
import ctypes as c
from pathlib import Path
import subprocess
import threading
import winreg

kernel = c.WinDLL("kernel32")
UInt = c.c_uint
U64 = c.c_ulonglong


class Memory(c.Structure):
    _fields_ = [("length", UInt), ("load", UInt), ("total", U64),
                ("free", U64), ("unused", U64 * 5)]


class Nvidia:
    def __init__(self):
        self.name = "NVIDIA unavailable"
        self.device = c.c_void_p()
        self.api = None
        try:
            api = c.WinDLL("nvml.dll", winmode=0x800)
            if api.nvmlInit_v2():
                return
            self.api = api
            if api.nvmlDeviceGetHandleByIndex_v2(0, c.byref(self.device)):
                self.close()
                return
            name = c.create_string_buffer(128)
            self.name = "NVIDIA GPU"
            if not api.nvmlDeviceGetName(self.device, name, len(name)):
                self.name = name.value.decode(errors="replace")
        except (OSError, AttributeError):
            self.close()

    def read(self):
        if not self.api:
            return None, None
        rates, temp = (UInt * 2)(), UInt()
        gpu = None if self.api.nvmlDeviceGetUtilizationRates(self.device, rates) else rates[0]
        error = self.api.nvmlDeviceGetTemperature(self.device, 0, c.byref(temp))
        return gpu, None if error else temp.value

    def close(self):
        if self.api:
            self.api.nvmlShutdown()
            self.api = None


def busy(previous, current):
    if previous is None:
        return None
    idle, total = (a - b for a, b in zip(current, previous))
    if total > 0 and 0 <= idle <= total:
        return 100 * (total - idle) / total


HELPER = Path(__file__).resolve().parent / "cpu" / "SpectraCpu.exe"
STATUS = {
    "NO_DRIVER": "PawnIO driver required",
    "NEED_ADMIN": "Run Start.cmd as admin",
    "NO_SENSOR": "CPU sensor unavailable",
    "ERROR": "CPU reader error",
}


def decode_cpu(line):
    if line in STATUS:
        return None, STATUS[line]
    try:
        value = float(line)
        if 0 < value <= 150:
            return value, ""
    except ValueError:
        pass
    return None, STATUS["ERROR"]


class Sensors:
    def __init__(self):
        self.gpu = Nvidia()
        self.previous = self.temperature = self.reader = None
        self.stop = threading.Event()
        self.cpu_hint = "Reading CPU sensor..."
        self.ram = "Physical memory"
        self.cpu = "Processor"
        try:
            path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                self.cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
        self.worker = threading.Thread(target=self.poll, daemon=True)
        if HELPER.is_file():
            self.worker.start()
        else:
            self.cpu_hint = "Optional sensor not built"

    def poll(self):
        # Closing stdin signals the helper to release the hardware cleanly.
        while not self.stop.is_set():
            try:
                with subprocess.Popen([str(HELPER)], cwd=HELPER.parent,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True,
                                      creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                    self.reader = proc
                    try:
                        while not self.stop.is_set():
                            proc.stdin.write("read\n")
                            proc.stdin.flush()
                            line = proc.stdout.readline().strip()
                            self.temperature, self.cpu_hint = decode_cpu(line)
                            if line in ("NO_DRIVER", "NEED_ADMIN", "ERROR") or not line:
                                break
                            self.stop.wait(2)
                    finally:
                        proc.stdin.close()
                        try:
                            proc.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            proc.terminate()
            except OSError:
                self.cpu_hint = "CPU reader unavailable"
            finally:
                self.reader = self.temperature = None
            self.stop.wait(15)

    def sample(self):
        i, k, u = U64(), U64(), U64()
        cpu = ram = None
        if kernel.GetSystemTimes(c.byref(i), c.byref(k), c.byref(u)):
            now = i.value, k.value + u.value
            cpu = busy(self.previous, now)
            self.previous = now
        mem = Memory(c.sizeof(Memory))
        if kernel.GlobalMemoryStatusEx(c.byref(mem)) and mem.total:
            used = mem.total - mem.free
            ram = used * 100 / mem.total
            self.ram = f"{used / 2**30:.1f} / {mem.total / 2**30:.1f} GiB"
        gpu, temperature = self.gpu.read()
        return cpu, gpu, ram, temperature, self.temperature

    def close(self):
        self.stop.set()
        if self.worker.is_alive():
            self.worker.join(timeout=1)
        proc = self.reader
        if proc and proc.poll() is None:
            proc.terminate()
        if self.worker.is_alive():
            self.worker.join(timeout=1)
        self.gpu.close()


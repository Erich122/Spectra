"""Read-only process CPU accounting for Windows."""
import ctypes as c
import os
import time
from collections import defaultdict


class Entry(c.Structure):
    _fields_ = [
        ("size", c.c_uint32), ("usage", c.c_uint32), ("pid", c.c_uint32),
        ("heap", c.c_size_t), ("module", c.c_uint32), ("threads", c.c_uint32),
        ("parent", c.c_uint32), ("priority", c.c_long), ("flags", c.c_uint32),
        ("name", c.c_wchar * 260),
    ]


win = c.WinDLL("kernel32", use_last_error=True)
handle = c.c_void_p
win.CreateToolhelp32Snapshot.restype = handle
win.OpenProcess.restype = handle
win.CloseHandle.argtypes = [handle]
win.GetProcessTimes.argtypes = [handle] + [c.POINTER(c.c_uint64)] * 4
for fn in (win.Process32FirstW, win.Process32NextW):
    fn.argtypes = [handle, c.POINTER(Entry)]


def snapshot():
    result = {}
    listing = win.CreateToolhelp32Snapshot(2, 0)
    if listing == handle(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        entry = Entry(c.sizeof(Entry))
        ok = win.Process32FirstW(listing, c.byref(entry))
        while ok:
            # PROCESS_QUERY_LIMITED_INFORMATION. Skip inaccessible processes.
            proc = win.OpenProcess(0x1000, False, entry.pid) if entry.pid else None
            if proc:
                try:
                    start, end, kernel, user = (c.c_uint64() for _ in range(4))
                    if win.GetProcessTimes(proc, start, end, kernel, user):
                        key = entry.pid, start.value, entry.name
                        result[key] = kernel.value + user.value
                finally:
                    win.CloseHandle(proc)
            ok = win.Process32NextW(listing, c.byref(entry))
    finally:
        win.CloseHandle(listing)
    return time.monotonic(), result


def rank(before, after, cores):
    elapsed = after[0] - before[0]
    totals = defaultdict(float)
    if elapsed <= 0:
        return []
    for key, ticks in after[1].items():
        if key in before[1]:
            delta = max(0, ticks - before[1][key])
            totals[key[2]] += delta / (100_000 * elapsed * cores)
    return sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))[:15]


class ProcessMeter:
    def __init__(self):
        self.previous = None
        self.rows = []
        self.message = "Measuring CPU usage..."

    def update(self):
        try:
            current = snapshot()
        except OSError:
            self.previous = None
            self.rows = []
            self.message = "Windows process list unavailable"
            return
        if self.previous is not None:
            self.rows = rank(self.previous, current, os.cpu_count() or 1)
            self.message = "No readable processes"
        self.previous = current

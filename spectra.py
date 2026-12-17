"""Spectra desktop monitor for Windows."""
import ctypes as c
from ctypes import wintypes
from collections import deque
from queue import SimpleQueue
import threading
import tkinter as tk

from sensors import Sensors
from processes import ProcessMeter

BG, PANEL, WHITE, MUTED = "#0e121b", "#191f2c", "#f6f8ff", "#a9b5cb"
COLORS = ("#72e6bf", "#b29bff", "#74beff", "#ffb579", "#f48fa8")
LABELS = ("CPU", "GPU", "RAM", "GPU TEMP", "CPU TEMP")
user = c.windll.user32


def hotkey(events):
    # A separate Windows message queue keeps Tk from consuming WM_HOTKEY.
    message = wintypes.MSG()
    user.PeekMessageW(c.byref(message), None, 0, 0, 0)
    for key, name in ((ord("S"), "S"), (0x77, "F8")):
        if user.RegisterHotKey(None, 1, 0x4003, key):
            break
    else:
        return
    events.put("Ctrl + Alt + " + name)
    try:
        while user.GetMessageW(c.byref(message), None, 0, 0) > 0:
            if message.message == 0x312:
                events.put("toggle")
    finally:
        user.UnregisterHotKey(None, 1)


class Monitor:
    def __init__(self, root):
        self.root = root
        root.title("Spectra")
        root.resizable(False, False)
        root.configure(bg=BG)
        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0, width=810, height=486)
        self.canvas.pack()
        self.compact = self.registered = False
        self.position = "+20+20"
        self.sensors = Sensors()
        self.meter = None
        self.history = deque(maxlen=60)
        self.events = SimpleQueue()
        self.thread = threading.Thread(target=hotkey, args=(self.events,), daemon=True)
        self.thread.start()
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        root.bind("<F8>", self.toggle)
        root.bind("<Escape>", lambda e: self.toggle() if self.compact else None)
        root.bind("<Alt-F4>", self.close)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()
        self.listen()

    def listen(self):
        while not self.events.empty():
            action = self.events.get()
            if action != "toggle":
                self.registered = action
                self.draw()
            else:
                self.toggle()
        self.root.after(80, self.listen)

    def close(self, event=None):
        if self.thread.is_alive():
            user.PostThreadMessageW(self.thread.native_id, 0x12, 0, 0)
            self.thread.join(timeout=0.3)
        self.sensors.close()
        self.root.destroy()

    def press(self, event):
        self.drag = None
        if self.compact:
            if event.x >= 510:
                self.close()
            elif event.x > 463:
                self.toggle()
            else:
                self.drag = event.x, event.y
        elif 449 <= event.x <= 610 and 16 <= event.y <= 56:
            self.meter = None if self.meter else ProcessMeter()
            if self.meter:
                self.meter.update()
            self.draw()
        elif 625 <= event.x <= 786 and 16 <= event.y <= 56:
            self.toggle()

    def move(self, event):
        if self.compact and self.drag:
            x, y = event.x_root - self.drag[0], event.y_root - self.drag[1]
            self.root.geometry(f"+{x}+{y}")

    def toggle(self, event=None):
        r = self.root
        r.deiconify()
        r.update_idletasks()
        if self.compact:
            self.position = f"+{r.winfo_x()}+{r.winfo_y()}"
        else:
            self.normal = r.geometry()
        self.compact = not self.compact
        if self.meter and not self.compact:
            self.meter = ProcessMeter()
            self.meter.update()
        r.overrideredirect(self.compact)
        r.attributes("-topmost", self.compact)
        self.canvas.config(width=540 if self.compact else 810, height=68 if self.compact else 486)
        r.geometry("540x68" + self.position if self.compact else self.normal)
        r.lift()
        self.draw()

    def tick(self):
        self.history.append(self.sensors.sample())
        if self.meter and not self.compact:
            self.meter.update()
        self.draw()
        self.root.after(1000, self.tick)

    def text(self, x, y, value, size=14, color=WHITE, weight="normal"):
        self.canvas.create_text(x, y, text=value, anchor="nw", fill=color,
                                font=("Segoe UI", -size, weight))

    def box(self, x, y, w, h, color=PANEL):
        a, b = x+w, y+h
        self.canvas.create_polygon(x+12,y, a-12,y, a,y, a,y+12, a,b-12, a,b,
                                   a-12,b, x+12,b, x,b, x,b-12, x,y+12, x,y,
                                   smooth=True, fill=color)

    def chart(self, i, x, y, w, h):
        canvas = self.canvas
        for n in range(5):
            level = y + n*h/4
            canvas.create_line(x, level, x+w, level, fill="#293448")
        previous = None
        for index, row in enumerate(self.history, 60-len(self.history)):
            if row[i] is None:
                previous = None
                continue
            px = x + w*index/59
            py = y + h*(1-min(1, row[i]/(100 if i < 3 else 120)))
            if previous:
                canvas.create_line(*previous, px, py, width=2, fill=COLORS[i])
            previous = px, py
        if previous:
            canvas.create_oval(px-3, py-3, px+3, py+3, fill=COLORS[i], outline="")

    def draw(self):
        c = self.canvas
        c.delete("all")
        values = ["—" if v is None else f"{v:.0f}" + ("%" if i < 3 else "°C")
                  for i, v in enumerate(self.history[-1])]
        if self.compact:
            for i, value in enumerate(values):
                self.text(15+i*92, 9, LABELS[i], 11, COLORS[i], "bold")
                self.text(14+i*92, 24, value, 23, WHITE, "bold")
            self.text(466, 24, "Open", 13, COLORS[0], "bold")
            self.text(515, 19, "×", 20, COLORS[4], "bold")
            return
        c.create_line(25,36,32,36,38,23,45,48,50,36,58,36,fill=COLORS[0],width=3)
        self.text(69, 15, "Spectra", 28, WHITE, "bold")
        self.text(196, 28, "LIVE   /   1 s", 12, COLORS[0], "bold")
        self.box(625, 16, 161, 40, COLORS[0])
        self.text(653, 25, "Overlay     F8", 16, BG, "bold")
        self.box(449, 16, 161, 40)
        self.text(474, 25, "Dashboard" if self.meter else "CPU Top 15", 16, COLORS[0], "bold")
        if self.meter:
            self.box(24, 76, 762, 386)
            self.text(43, 87, "APPLICATION", 12, MUTED, "bold")
            self.text(648, 87, "TOTAL CPU SHARE", 12, MUTED, "bold")
            if not self.meter.rows:
                self.text(44, 125, self.meter.message, 15, WHITE)
            for index, (name, percent) in enumerate(self.meter.rows):
                y = 114 + index * 22
                self.text(43, y, name if len(name) <= 30 else name[:27] + "...", 14)
                c.create_rectangle(462, y+7, 684, y+13, fill="#293448", outline="")
                if percent > 0:
                    c.create_rectangle(462, y+7, 462+2.22*min(percent,100), y+13,
                                       fill=COLORS[0], outline="")
                c.create_text(764, y, text=f"{percent:.1f}%", anchor="ne",
                              fill=COLORS[0], font=("Segoe UI", -14, "bold"))
            return
        for i, subtitle in enumerate(("System load", "Graphics load", self.sensors.ram)):
            x = 24 + i*258
            self.box(x, 76, 246, 214)
            self.text(x+16, 91, LABELS[i], 14, COLORS[i], "bold")
            self.text(x+14, 110, values[i], 39, WHITE, "bold")
            self.text(x+16, 164, subtitle, 14, MUTED)
            self.chart(i, x+17, 202, 212, 68)
        for i, name in enumerate((self.sensors.gpu.name, self.sensors.cpu), 3):
            x = 24 + (i-3)*387
            self.box(x, 305, 375, 116)
            self.text(x+16, 319, LABELS[i], 13, COLORS[i], "bold")
            self.text(x+14, 340, values[i], 31, WHITE, "bold")
            if self.history[-1][i] is None:
                hint = self.sensors.cpu_hint if i == 4 else "Sensor unavailable"
                self.text(x+133, 351, hint, 13, MUTED)
            else:
                self.chart(i, x+138, 325, 218, 49)
            self.text(x+16, 388, name[:47], 13, MUTED)
        self.text(24, 444, "Last 60 seconds", 14, MUTED)
        shortcut = self.registered or "F8"
        self.text(548, 444, shortcut + "     Toggle overlay", 14, MUTED)


if __name__ == "__main__":
    Monitor(tk.Tk()).root.mainloop()


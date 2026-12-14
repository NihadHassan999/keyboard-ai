"""Windows port of the makes-sense keyboard: ghost-text completion (Tab accepts) and typo fix on space.

Runs the 36 KB model locally; nothing is logged, saved or sent. Ctrl+Alt+Space toggles it (use that in password
fields: Windows gives us no way to tell). Ctrl+C in the console quits.
"""

import ctypes
import time
import queue
import threading
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

import sys
from pynput import keyboard, mouse

sys.path.insert(0, str(Path(__file__).parent / "halo"))  # fetched by setup.py
from makes_sense.student.predict import Student
from makes_sense.tasks import last_word

PAUSE = 0.15  # seconds of quiet before a suggestion, as on the keyboard
INJECTED = 0x10  # LLKHF_INJECTED: our own typed keys, ignored
TAB = 0x09

D = Path(__file__).parent / "data"
LOG = open(Path(__file__).parent / "log.txt", "a", buffering=1, encoding="utf8")  # debug: holds typed text


def log(*a):
    LOG.write(time.strftime("%H:%M:%S ") + " ".join(map(str, a)) + "\n")


log("--- start ---")
student = Student(D / "model-8bit", set((D / "words.txt").read_text().split()))
kb = keyboard.Controller()
ui: queue.Queue = queue.Queue()
lock = threading.Lock()  # one model call at a time
state = {"buf": "", "seq": 0, "on": True, "ghost": None, "mods": set()}
timer: threading.Timer | None = None


def reset():
    log("reset")
    state["buf"] = ""
    state["seq"] += 1
    state["ghost"] = None
    ui.put(None)


def suggest(seq):
    with lock:
        if seq != state["seq"] or not state["on"]:
            return
        text = student.complete_lm(state["buf"])
    log("suggest", repr(state["buf"]), "->", repr(text), "stale" if seq != state["seq"] else "")
    if seq == state["seq"] and text:
        state["ghost"] = text
        ui.put(text)


def fix(seq, buf):
    """buf ends with the space that was just typed."""
    typed = last_word(buf[:-1])
    with lock:
        fixed = student.fix_lm(buf[:-1])
    log("fix", repr(typed), "->", repr(fixed), "stale" if seq != state["seq"] else "")
    if fixed == typed or seq != state["seq"]:  # unchanged, or the user already typed on
        return
    for _ in range(len(typed) + 1):
        kb.tap(keyboard.Key.backspace)
    kb.type(fixed + " ")
    state["buf"] = buf[: -len(typed) - 1] + fixed + " "
    state["seq"] += 1


def schedule(seq):
    global timer
    if timer:
        timer.cancel()
    timer = threading.Timer(PAUSE, suggest, (seq,))
    timer.daemon = True
    timer.start()


def accept(text):
    log("accept", repr(text))
    state["ghost"] = None
    ui.put(None)
    kb.type(text)
    state["buf"] += text
    state["seq"] += 1


swallowed_tab = False


def on_filter(msg, data):
    """Swallow Tab only while a suggestion is showing; skip our own injected keys."""
    global swallowed_tab
    if data.flags & INJECTED:
        return False
    if data.vkCode == TAB and msg in (0x100, 0x101):
        if msg == 0x100:
            swallowed_tab = state["ghost"] is not None
            if swallowed_tab:  # type from another thread: injecting inside the hook would re-enter it
                threading.Thread(target=accept, args=(state["ghost"],), daemon=True).start()
        if swallowed_tab:
            listener.suppress_event()
    return True


def on_press(key):
    k = key
    log("key", k, "buf=", repr(state["buf"]), "on=", state["on"])
    if k in (keyboard.Key.ctrl_l, keyboard.Key.ctrl_r, keyboard.Key.alt_l, keyboard.Key.alt_r,
             keyboard.Key.alt_gr, keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r):
        state["mods"].add(k)
        return
    if k in (keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r, keyboard.Key.caps_lock):
        return
    ctrl = state["mods"] & {keyboard.Key.ctrl_l, keyboard.Key.ctrl_r}
    alt = state["mods"] & {keyboard.Key.alt_l, keyboard.Key.alt_r}
    if k == keyboard.Key.space and ctrl and alt:
        state["on"] = not state["on"]
        reset()
        ui.put("on" if state["on"] else "off")
        return
    if not state["on"]:
        return
    if state["mods"]:  # shortcuts: the text is no longer what we think it is
        return reset()
    state["ghost"] = None
    state["seq"] += 1
    if k == keyboard.Key.backspace:
        state["buf"] = state["buf"][:-1]
    elif k == keyboard.Key.space:
        state["buf"] += " "
        ui.put(None)
        threading.Thread(target=fix, args=(state["seq"], state["buf"]), daemon=True).start()
        return schedule(state["seq"])
    elif getattr(k, "char", None) and k.char.isprintable():
        state["buf"] += k.char
    else:  # Enter, Tab, arrows, Esc...: a new line of typing
        return reset()
    ui.put(None)
    if state["buf"]:
        schedule(state["seq"])


def on_release(key):
    state["mods"].discard(key)


# --- overlay: a click-through, never-focused tooltip beside the caret --------------------------------------------
u32 = ctypes.windll.user32


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("hwndActive", wintypes.HWND),
                ("hwndFocus", wintypes.HWND), ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND), ("rcCaret", wintypes.RECT)]


def anchor():
    """Screen point under the text caret; Chrome/Electron expose none, so fall back to the mouse pointer."""
    info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
    if u32.GetGUIThreadInfo(0, ctypes.byref(info)) and info.hwndCaret and info.rcCaret.bottom:
        pt = wintypes.POINT(info.rcCaret.left, info.rcCaret.bottom)
        u32.ClientToScreen(info.hwndCaret, ctypes.byref(pt))
        return pt.x, pt.y + 2
    pt = wintypes.POINT()
    u32.GetCursorPos(ctypes.byref(pt))
    return pt.x + 12, pt.y + 24


root = tk.Tk()
root.withdraw()
root.overrideredirect(True)
root.attributes("-topmost", True, "-alpha", 0.85)
label = tk.Label(root, font=("Consolas", 11), bg="#222", fg="#9cf", padx=6, pady=2)
label.pack()
root.update_idletasks()
hwnd = u32.GetParent(root.winfo_id()) or root.winfo_id()
# NOACTIVATE | TOOLWINDOW | TRANSPARENT: never steals focus, no taskbar button, clicks pass through
u32.SetWindowLongW(hwnd, -20, u32.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80 | 0x20)


def pump():
    try:
        while True:
            msg = ui.get_nowait()
            if msg is None:
                root.withdraw()
                continue
            label.config(text=f"{msg}  ⇥" if msg not in ("on", "off") else f"keyboard-ai {msg}")
            x, y = anchor()
            root.geometry(f"+{x}+{y}")
            root.deiconify()
            if msg in ("on", "off"):
                root.after(900, lambda: root.withdraw())
    except queue.Empty:
        pass
    root.after(30, pump)


listener = keyboard.Listener(on_press=on_press, on_release=on_release, win32_event_filter=on_filter)
listener.start()
mouse.Listener(on_click=lambda *a: reset()).start()
print("keyboard-ai running. Ctrl+Alt+Space toggles. Ctrl+C here to quit.")
pump()
try:
    root.mainloop()
except KeyboardInterrupt:
    pass

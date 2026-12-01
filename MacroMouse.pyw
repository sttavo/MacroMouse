"""Macro Mouse - gravador de macros de mouse simples (sem dependencias externas).

Atalhos globais (funcionam com a janela em segundo plano):
  F9  = Gravar          F10 = Reproduzir
  F11 = Pausar/Continuar F12 = Parar
"""
import ctypes
import json
import os
import queue
import struct
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes
from tkinter import filedialog, messagebox, ttk

# Coordenadas em pixels fisicos (necessario com escala de tela 125% etc.)
try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

user32 = ctypes.windll.user32
VERSION = "1.0.2"
if getattr(sys, "frozen", False):  # executando como .exe (PyInstaller)
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(APP_DIR, "MacroMouse.settings.json")

BUTTONS = {"left": (0x01, 0x0002, 0x0004),     # vk, flag down, flag up
           "right": (0x02, 0x0008, 0x0010),
           "middle": (0x04, 0x0020, 0x0040)}
HOTKEYS = {0x78: "record", 0x79: "play", 0x7A: "pause", 0x7B: "stop"}  # F9..F12


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        # KEYBDINPUT/HARDWAREINPUT nao sao usados; o padding garante o tamanho correto
        _fields_ = [("mi", MOUSEINPUT), ("_pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x0001, 0x8000, 0x4000
ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2


def send_mouse(flags, dx=0, dy=0):
    """Envia entrada real de mouse (SendInput): o Windows e o Teams contam como atividade."""
    inp = INPUT(type=0)
    inp.mi = MOUSEINPUT(dx, dy, 0, flags, 0, None)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def move_mouse(x, y):
    # SetCursorPos sozinho NAO reseta o tempo ocioso do Windows (Teams fica "Ausente").
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)   # area virtual (multi-monitor)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    nx = round((x - vx) * 65535 / max(vw - 1, 1))
    ny = round((y - vy) * 65535 / max(vh - 1, 1))
    send_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, nx, ny)
    user32.SetCursorPos(x, y)  # corrige eventual arredondamento de 1px


def keep_awake(on):
    """Impede tela de apagar / PC de suspender enquanto a macro roda."""
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if on else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flags)


def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


class Clock:
    """Relogio que desconta o tempo pausado."""

    def __init__(self):
        self.start = time.perf_counter()
        self.paused_at = None
        self.paused_total = 0.0

    def now(self):
        ref = self.paused_at if self.paused_at is not None else time.perf_counter()
        return ref - self.start - self.paused_total

    def pause(self):
        if self.paused_at is None:
            self.paused_at = time.perf_counter()

    def resume(self):
        if self.paused_at is not None:
            self.paused_total += time.perf_counter() - self.paused_at
            self.paused_at = None


def load_mrf(path):
    """Le arquivos .mrf do Macro Recorder (movimentos de mouse)."""
    data = open(path, "rb").read()
    header = struct.unpack_from("<i", data, 0x38)[0]
    if not 0 < header < len(data):
        header = 0x64
    count = (len(data) - header) // 80
    events, t, skipped = [], 0.0, 0
    for i in range(count):
        off = header + i * 80
        if off + 24 > len(data):
            break
        kind, delay, x1, y1, x2, y2 = struct.unpack_from("<6i", data, off)
        if i == 0:
            events.append([0.0, "move", x1, y1])
        t += delay / 1000.0
        if kind == 0:
            events.append([round(t, 4), "move", x2, y2])
        else:
            skipped += 1
    return events, skipped


class App:
    def __init__(self, root):
        self.root = root
        self.events = []
        self.state = "idle"          # idle | recording | playing
        self.paused = False
        self.stop_flag = threading.Event()
        self.clock = None
        self.ui_queue = queue.Queue()
        self.current_file = None

        root.title(f"Macro Mouse v{VERSION}")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        self._build_ui()
        self._load_settings()

        threading.Thread(target=self._hotkey_loop, daemon=True).start()
        self.root.after(50, self._process_ui_queue)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- interface ----------------
    def _build_ui(self):
        f = ttk.Frame(self.root, padding=12)
        f.grid()
        style = ttk.Style()
        style.configure("Big.TButton", font=("Segoe UI", 11), padding=6)

        self.btn_rec = ttk.Button(f, text="⏺ Gravar (F9)", style="Big.TButton", command=self.record)
        self.btn_play = ttk.Button(f, text="▶ Reproduzir (F10)", style="Big.TButton", command=self.play)
        self.btn_pause = ttk.Button(f, text="⏸ Pausar (F11)", style="Big.TButton", command=self.toggle_pause)
        self.btn_stop = ttk.Button(f, text="⏹ Parar (F12)", style="Big.TButton", command=self.stop)
        self.btn_rec.grid(row=0, column=0, sticky="ew", padx=3, pady=3)
        self.btn_play.grid(row=0, column=1, sticky="ew", padx=3, pady=3)
        self.btn_pause.grid(row=1, column=0, sticky="ew", padx=3, pady=3)
        self.btn_stop.grid(row=1, column=1, sticky="ew", padx=3, pady=3)

        rep = ttk.Frame(f)
        rep.grid(row=2, column=0, columnspan=2, pady=(8, 4))
        ttk.Label(rep, text="Repetir:").pack(side="left")
        self.repeat_var = tk.StringVar(value="1")
        ttk.Spinbox(rep, from_=0, to=999999, width=8, textvariable=self.repeat_var).pack(side="left", padx=6)
        ttk.Label(rep, text="vezes  (0 = infinito)").pack(side="left")

        files = ttk.Frame(f)
        files.grid(row=3, column=0, columnspan=2, pady=4)
        ttk.Button(files, text="Abrir...", command=self.open_file).pack(side="left", padx=3)
        ttk.Button(files, text="Salvar...", command=self.save_file).pack(side="left", padx=3)

        self.status = tk.StringVar(value="Pronto")
        ttk.Label(f, textvariable=self.status, font=("Segoe UI", 10, "bold")).grid(
            row=4, column=0, columnspan=2, pady=(8, 0))
        self.info = tk.StringVar(value="Nenhuma macro carregada")
        ttk.Label(f, textvariable=self.info, foreground="#666").grid(row=5, column=0, columnspan=2)
        self._refresh_buttons()

    def _refresh_buttons(self):
        idle = self.state == "idle"
        self.btn_rec.state(["!disabled"] if idle else ["disabled"])
        self.btn_play.state(["!disabled"] if idle and self.events else ["disabled"])
        self.btn_pause.state(["disabled"] if idle else ["!disabled"])
        self.btn_stop.state(["disabled"] if idle else ["!disabled"])
        self.btn_pause.config(text="⏯ Continuar (F11)" if self.paused else "⏸ Pausar (F11)")

    def _set_info(self):
        if not self.events:
            self.info.set("Nenhuma macro carregada")
            return
        name = os.path.basename(self.current_file) if self.current_file else "macro gravada (não salva)"
        self.info.set(f"{name} — {len(self.events)} eventos, {self.events[-1][0]:.1f}s")

    def _post(self, fn, *args):
        self.ui_queue.put((fn, args))

    def _process_ui_queue(self):
        try:
            while True:
                fn, args = self.ui_queue.get_nowait()
                fn(*args)
        except queue.Empty:
            pass
        self.root.after(50, self._process_ui_queue)

    # ---------------- atalhos globais ----------------
    def _hotkey_loop(self):
        prev = {vk: False for vk in HOTKEYS}
        actions = {"record": self.record, "play": self.play,
                   "pause": self.toggle_pause, "stop": self.stop}
        while True:
            for vk, name in HOTKEYS.items():
                down = key_down(vk)
                if down and not prev[vk]:
                    self._post(actions[name])
                prev[vk] = down
            time.sleep(0.02)

    def _inside_window(self, x, y):
        r = wintypes.RECT()
        hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left <= x < r.right and r.top <= y < r.bottom

    # ---------------- acoes ----------------
    def record(self):
        if self.state != "idle":
            return
        self.state, self.paused = "recording", False
        self.stop_flag.clear()
        self.events = []
        self.current_file = None
        self.status.set("● Gravando...  (F12 para parar)")
        self._refresh_buttons()
        threading.Thread(target=self._record_loop, daemon=True).start()

    def _record_loop(self):
        self.clock = Clock()
        events, inside_flags = [], []
        last_pos = None
        pressed = {b: key_down(v[0]) for b, v in BUTTONS.items()}
        while not self.stop_flag.is_set():
            if self.paused:
                time.sleep(0.01)
                continue
            t = round(self.clock.now(), 4)
            x, y = cursor_pos()
            inside = self._inside_window(x, y)
            if (x, y) != last_pos:
                events.append([t, "move", x, y])
                inside_flags.append(inside)
                last_pos = (x, y)
            for b, (vk, _, _) in BUTTONS.items():
                down = key_down(vk)
                if down != pressed[b]:
                    pressed[b] = down
                    if not inside:  # ignora cliques nos botoes do proprio app
                        events.append([t, "down" if down else "up", x, y, b])
                        inside_flags.append(inside)
            time.sleep(0.005)
        # remove o trecho final em que o mouse foi ate o botao Parar
        while inside_flags and inside_flags[-1]:
            inside_flags.pop()
            events.pop()
        self._post(self._finish_recording, events)

    def _finish_recording(self, events):
        if events:  # comeca a contar do primeiro evento
            t0 = events[0][0]
            for e in events:
                e[0] = round(e[0] - t0, 4)
        self.events = events
        self.state, self.paused = "idle", False
        self.status.set("Gravação concluída" if events else "Nada foi gravado")
        self._set_info()
        self._refresh_buttons()

    def play(self):
        if self.state != "idle" or not self.events:
            return
        try:
            reps = int(self.repeat_var.get())
            if reps < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Macro Mouse", "Quantidade de repetições inválida.")
            return
        self.state, self.paused = "playing", False
        self.stop_flag.clear()
        self._refresh_buttons()
        threading.Thread(target=self._play_loop, args=(reps,), daemon=True).start()

    def _play_loop(self, reps):
        held = set()
        n = 0
        total = "∞" if reps == 0 else str(reps)
        keep_awake(True)
        try:
            while (reps == 0 or n < reps) and not self.stop_flag.is_set():
                n += 1
                self._post(self.status.set, f"▶ Reproduzindo  {n}/{total}  (F12 para parar)")
                self.clock = Clock()
                for ev in self.events:
                    while not self.stop_flag.is_set():
                        wait = ev[0] - self.clock.now()
                        if wait <= 0 and not self.paused:
                            break
                        time.sleep(min(max(wait, 0.001), 0.02))
                    if self.stop_flag.is_set():
                        break
                    move_mouse(ev[2], ev[3])
                    if ev[1] in ("down", "up"):
                        _, fdown, fup = BUTTONS[ev[4]]
                        send_mouse(fdown if ev[1] == "down" else fup)
                        (held.add if ev[1] == "down" else held.discard)(ev[4])
        finally:
            for b in held:  # nunca deixa botao "preso"
                send_mouse(BUTTONS[b][2])
            keep_awake(False)
            self._post(self._finish_play, n, self.stop_flag.is_set())

    def _finish_play(self, n, stopped):
        self.state, self.paused = "idle", False
        self.status.set(f"Parado na repetição {n}" if stopped else f"Concluído ({n} repetições)")
        self._refresh_buttons()

    def toggle_pause(self):
        if self.state == "idle" or self.clock is None:
            return
        self.paused = not self.paused
        if self.paused:
            self.clock.pause()
            self.status.set("⏸ Pausado  (F11 para continuar)")
        else:
            self.clock.resume()
            self.status.set("● Gravando..." if self.state == "recording" else "▶ Reproduzindo...")
        self._refresh_buttons()

    def stop(self):
        if self.state == "idle":
            return
        if self.paused and self.clock:
            self.clock.resume()
        self.paused = False
        self.stop_flag.set()

    # ---------------- arquivos ----------------
    def open_file(self, path=None):
        if self.state != "idle":
            return
        if path is None:
            path = filedialog.askopenfilename(
                initialdir=APP_DIR, title="Abrir macro",
                filetypes=[("Macros", "*.json *.mrf"), ("Macro Mouse", "*.json"),
                           ("Macro Recorder", "*.mrf"), ("Todos", "*.*")])
            if not path:
                return
        try:
            if path.lower().endswith(".mrf"):
                events, skipped = load_mrf(path)
                if skipped:
                    messagebox.showwarning("Macro Mouse",
                                           f"{skipped} eventos não suportados do .mrf foram ignorados "
                                           "(apenas movimentos são importados).")
            else:
                with open(path, encoding="utf-8") as fh:
                    events = json.load(fh)["events"]
        except Exception as e:
            messagebox.showerror("Macro Mouse", f"Não foi possível abrir o arquivo:\n{e}")
            return
        self.events, self.current_file = events, path
        self.status.set("Macro carregada")
        self._set_info()
        self._refresh_buttons()
        self._save_settings()

    def save_file(self):
        if self.state != "idle" or not self.events:
            return
        path = filedialog.asksaveasfilename(
            initialdir=APP_DIR, title="Salvar macro", defaultextension=".json",
            initialfile=time.strftime("Macro_%d_%m_%Y %H-%M-%S.json"),
            filetypes=[("Macro Mouse", "*.json")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "events": self.events}, fh)
        self.current_file = path
        self.status.set("Macro salva")
        self._set_info()
        self._save_settings()

    def _load_settings(self):
        try:
            with open(SETTINGS, encoding="utf-8") as fh:
                s = json.load(fh)
            self.repeat_var.set(str(s.get("repeat", 1)))
            if s.get("last_file") and os.path.exists(s["last_file"]):
                self.open_file(s["last_file"])
        except Exception:
            pass

    def _save_settings(self):
        try:
            with open(SETTINGS, "w", encoding="utf-8") as fh:
                json.dump({"last_file": self.current_file, "repeat": self.repeat_var.get()}, fh)
        except Exception:
            pass

    def _on_close(self):
        self.stop_flag.set()
        self._save_settings()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()

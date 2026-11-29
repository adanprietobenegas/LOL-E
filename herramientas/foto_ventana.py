"""Foto pasiva de las ventanas visibles de LOL-E.exe (PrintWindow): no mueve, no activa ni envía nada.
Uso: python herramientas/foto_ventana.py [nombre]. Las fotos van a la carpeta temporal (lole-vigia), nunca al repositorio: llevan datos del jugador."""
import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes

from PIL import Image

ctypes.windll.shcore.SetProcessDpiAwareness(2)
u, g, k = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
for f in (u.GetWindowDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
    f.restype = ctypes.c_void_p
u.GetWindowDC.argtypes = [wintypes.HWND]
g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
g.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
g.DeleteObject.argtypes = [ctypes.c_void_p]
g.DeleteDC.argtypes = [ctypes.c_void_p]
g.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
u.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_uint]
u.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]


def exe_of(hwnd):
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    buf, n = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
    ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
    k.CloseHandle(h)
    return os.path.basename(buf.value) if ok else ""


class BIH(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planes", wintypes.WORD), ("bits", wintypes.WORD),
                ("comp", wintypes.DWORD), ("img", wintypes.DWORD), ("xp", wintypes.LONG), ("yp", wintypes.LONG), ("used", wintypes.DWORD), ("imp", wintypes.DWORD)]


def grab(hwnd, w, h):
    wdc = u.GetWindowDC(hwnd)
    mdc = g.CreateCompatibleDC(wdc)
    bmp = g.CreateCompatibleBitmap(wdc, w, h)
    old = g.SelectObject(mdc, bmp)
    ok = u.PrintWindow(hwnd, mdc, 2)
    bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.SelectObject(mdc, old)
    got = g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g.DeleteObject(bmp)
    g.DeleteDC(mdc)
    u.ReleaseDC(hwnd, wdc)
    return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1) if ok and got else None


found = []


@ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
def each(hwnd, _):
    if u.IsWindowVisible(hwnd) and exe_of(hwnd).lower() == "lol-e.exe":
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if (w > 150 and h > 80) or u.IsIconic(hwnd):
            title = ctypes.create_unicode_buffer(200)
            u.GetWindowTextW(hwnd, title, 200)
            found.append((hwnd, title.value, w, h, r.left, r.top, bool(u.IsIconic(hwnd))))
    return True


u.EnumWindows(each, 0)
out = os.path.join(tempfile.gettempdir(), "lole-vigia")
os.makedirs(out, exist_ok=True)
name = sys.argv[1] if len(sys.argv) > 1 else time.strftime("%H%M%S")
if not found:
    print("sin ventanas visibles de LOL-E")
for i, (hwnd, title, w, h, x, y, iconic) in enumerate(found):
    if iconic:
        print("minimizada:", title)
        continue
    im = grab(hwnd, w, h)
    if im is None:
        print("no se pudo capturar:", title)
        continue
    p = os.path.join(out, f"{name}_{i}.png")
    im.save(p)
    print(p, repr(title), f"{w}x{h} en {x},{y}")

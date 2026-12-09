"""Atajo para las pruebas: las pruebas viven en `tests/` (un archivo por área, `tests/base.py` lo común). Se ejecutan con:

    python herramientas/tests_unitarios.py                  # todas
    python herramientas/tests_unitarios.py Sonidos          # una clase (o Clase.metodo)
    python herramientas/tests_unitarios.py flujo            # un archivo: tests/test_flujo.py
    python herramientas/tests_unitarios.py -k nombre        # el resto de opciones son las de `python -m unittest`
    python herramientas/tests_unitarios.py --sin-ventanas   # mientras el usuario juega: ni ventanas ni sonidos, y con prioridad baja

También valen `python -m unittest discover -s tests -t tests` o pytest, si está instalado."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")


def _nombre(arg):
    """«Clase», «Clase.metodo» o «area» -> el nombre completo que entiende unittest («test_area.Clase.metodo»)."""
    archivos = sorted(f[:-3] for f in os.listdir(TESTS) if f.startswith("test_") and f.endswith(".py"))
    if f"test_{arg}" in archivos:
        return f"test_{arg}"
    clase, _, resto = arg.partition(".")
    for f in archivos:
        with open(os.path.join(TESTS, f + ".py"), encoding="utf-8") as fh:
            if re.search(rf"^class {re.escape(clase)}\(", fh.read(), re.M):
                return f"{f}.{clase}" + (f".{resto}" if resto else "")
    return arg


def sin_ventanas():
    """Para trabajar con una partida en curso: prioridad baja, sonidos mudos y Tk sin poder abrir ventanas (las pruebas que la necesitan se saltan)."""
    import ctypes
    import tkinter
    import winsound
    os.environ["LOLE_SIN_VENTANAS"] = "1"
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)   # por debajo de lo normal: el PC es del juego
    winsound.PlaySound = winsound.Beep = winsound.MessageBeep = lambda *a, **k: None

    def no(*a, **k):
        raise tkinter.TclError("sin ventanas mientras se juega")
    tkinter.Tk.__init__ = no


def main():
    if "--sin-ventanas" in sys.argv:
        sys.argv.remove("--sin-ventanas")
        sin_ventanas()
    sys.path.insert(0, TESTS)
    sys.path.insert(0, ROOT)
    args = sys.argv[1:]
    nombres, opciones, saltar = [], [], False
    for i, a in enumerate(args):
        if saltar:
            opciones.append(a)
            saltar = False
        elif a.startswith("-"):
            opciones.append(a)
            saltar = a in ("-k", "-p", "--pattern")
        else:
            nombres.append(_nombre(a))
    if nombres:
        argv = [sys.argv[0], *nombres, *(["-v"] if "-v" not in opciones else []), *opciones]
    else:
        argv = [sys.argv[0], "discover", "-s", TESTS, "-t", TESTS, "-v", *opciones]
    unittest.main(module=None, argv=argv)


if __name__ == "__main__":
    main()

"""Lo que comparten las herramientas: la raíz del proyecto y la regla «con una partida en curso, ni construir ni abrir nada en pantalla»."""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def partida_en_curso():
    """True si el juego (no solo el cliente) está en marcha: hay una partida."""
    try:
        r = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace", timeout=30)
        return "League of Legends.exe" in r.stdout
    except Exception:
        return False   # sin poder mirar, no se bloquea nada (estado.py ya avisa de lo que ve)


def exigir_sin_partida(que="esto"):
    """Al empezar una herramienta que abre ventanas o construye: se niega si hay una partida en curso (código de salida 3)."""
    if partida_en_curso():
        print(f"Hay una partida en curso: no se lanza {que}. Espera a que acabe.")
        sys.exit(3)

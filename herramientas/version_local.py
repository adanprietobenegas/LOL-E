"""Monta una versión de prueba con lo que hay en local, comprueba que el ejecutable arranca y, si se pide, la instala en este PC.

    python herramientas/version_local.py              # montar y autoprobar, en herramientas/salida/prueba_local/
    python herramientas/version_local.py --instalar   # además, instalarla sin ventanas (LOL-E se cierra y vuelve a abrirse)

No toca `release/`, no cambia la versión y no publica nada. Se niega con una partida en curso. Instalar, solo si el usuario lo ha pedido.
La instalación se lanza con `explorer.exe` para que ocurra fuera del contenedor de la aplicación de Claude (dentro, AppData está virtualizado).
"""
import os
import subprocess
import sys
import time

import _comun

SALIDA = os.path.join(_comun.RAIZ, "herramientas", "salida", "prueba_local")


def montar():
    sys.path.insert(0, _comun.RAIZ)
    import build_release as br
    br.REL = SALIDA   # los archivos publicados de release/ no se tocan
    br.main()
    return os.path.join(br.TMP, "dist", "LOL-E", "LOL-E.exe"), os.path.join(SALIDA, f"Instalar-LOL-E-{br.VER}.exe")


def autoprobar(exe):
    informe = os.path.join(os.environ["TEMP"], "lole_autotest.txt")
    if os.path.exists(informe):
        os.remove(informe)
    r = subprocess.run([exe, "--autotest"], timeout=120, capture_output=True)
    texto = open(informe, encoding="utf-8").read().strip() if os.path.exists(informe) else "sin informe"
    print("autoprueba:", texto[:300])
    return r.returncode == 0


def instalada_como(exe):
    """True si el ejecutable instalado es el recién montado (el instalador conserva la fecha y el tamaño)."""
    destino = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "LOL-E", "LOL-E.exe")
    try:
        a, b = os.stat(exe), os.stat(destino)
    except OSError:
        return False
    return a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 3


def instalar(exe, instalador):
    _comun.exigir_sin_partida("la instalación")
    orden = os.path.join(SALIDA, "instalar.cmd")
    with open(orden, "w", encoding="mbcs", newline="\r\n") as f:
        f.write(f'@echo off\nstart "" /wait "{instalador}" /VERYSILENT /SUPPRESSMSGBOXES /UPDATE=1 /NORESTART\n')
    subprocess.Popen(["explorer.exe", orden])
    limite = time.time() + 90
    while time.time() < limite:
        time.sleep(3)
        if instalada_como(exe):
            print("instalada")
            return True
    print("no se ha podido confirmar la instalación en 90 s")
    return False


def main():
    _comun.exigir_sin_partida("la construcción de la versión de prueba")
    exe, instalador = montar()
    if not autoprobar(exe):
        return 1
    if "--instalar" in sys.argv[1:] and not instalar(exe, instalador):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

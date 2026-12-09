"""Sube la versión de LOL-E en un paso: `version.py` y el esqueleto de la entrada en `novedades.py` (lo que ve el usuario) y en `docs/NOTAS_DE_VERSION.txt` (técnico).

    python herramientas/subir_version.py 1.38.0 "Título corto de la versión"

Deja «PENDIENTE» donde hay que escribir qué cambia: una prueba (`Versiones`) falla mientras quede alguno, así no se publica una versión sin notas.
No hace commit, ni construye, ni publica (eso es `herramientas/publicar.py`, y solo cuando el usuario lo pida)."""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def fecha_larga(t=None):
    d = time.localtime(t)
    return f"{d.tm_mday} de {MESES[d.tm_mon - 1]} de {d.tm_year}"


def _leer(ruta):
    with open(ruta, "rb") as f:
        raw = f.read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), nl


def _escribir(ruta, texto, nl):
    with open(ruta, "wb") as f:
        f.write(texto.replace("\n", nl).encode("utf-8"))


def subir(version, titulo, raiz=ROOT, fecha=None):
    """Aplica el cambio de versión en `raiz`. Lanza ValueError si la versión no vale; no deja nada a medias."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"«{version}» no tiene el formato X.Y.Z (solo números): el actualizador la rechazaría")
    fecha = fecha or fecha_larga()
    pv, pn, pt = (os.path.join(raiz, *p) for p in (("version.py",), ("novedades.py",), ("docs", "NOTAS_DE_VERSION.txt")))
    v, nlv = _leer(pv)
    n, nln = _leer(pn)
    t, nlt = _leer(pt)
    m = re.search(r'APP_NAME, APP_VERSION = "LOL-E", "([\d.]+)"', v)
    if not m:
        raise ValueError("no encuentro APP_VERSION en version.py")
    actual = tuple(int(x) for x in m.group(1).split("."))
    if tuple(int(x) for x in version.split(".")) <= actual:
        raise ValueError(f"la versión nueva ({version}) debe ser mayor que la actual ({m.group(1)})")
    if "NOTES = [\n" not in n or "\nVERSIÓN " not in t:
        raise ValueError("no encuentro dónde poner la entrada en novedades.py o en NOTAS_DE_VERSION.txt")
    v = v[:m.start(1)] + version + v[m.end(1):]
    entrada = f'    {{"v": "{version}", "fecha": "{fecha}", "titulo": {titulo!r}, "items": [\n        ("mejora", "PENDIENTE"),\n    ]}},\n'
    n = n.replace("NOTES = [\n", "NOTES = [\n" + entrada, 1)
    bloque = f"VERSIÓN {version}   ({fecha})\n---------------------------------------------------------------------\n\n  · PENDIENTE\n\n"
    i = t.index("\nVERSIÓN ") + 1
    t = t[:i] + bloque + t[i:]
    _escribir(pv, v, nlv)
    _escribir(pn, n, nln)
    _escribir(pt, t, nlt)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    try:
        subir(sys.argv[1], sys.argv[2])
    except ValueError as e:
        print(f"No se ha cambiado nada: {e}")
        sys.exit(1)
    print(f"Versión {sys.argv[1]} puesta. Escribe lo que cambia donde pone PENDIENTE (novedades.py y docs/NOTAS_DE_VERSION.txt) y actualiza docs/CONTINUAR.md.")

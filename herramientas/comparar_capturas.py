"""Compara dos recorridos de `capturas.py`: qué textos y qué píxeles han cambiado. Para cambios que NO deberían notarse (refactorizar, pintar más rápido).

    python herramientas/capturas.py 1000 730 antes        # antes de tocar nada
    python herramientas/capturas.py 1000 730 despues      # después
    python herramientas/comparar_capturas.py antes despues

Por escena: los textos que aparecen o desaparecen (`textos.json`) y, si hay imágenes, el porcentaje de píxeles distintos; las que difieren quedan juntas
(antes | después | cambios en rosa) en `<despues>/diferencias/`. Sale con 1 si hay diferencias. No abre ninguna ventana.
Relojes y «hace N minutos» se ignoran; datos nuevos en `cache/` entre un recorrido y otro sí salen como cambios."""
import difflib
import json
import os
import re
import sys

SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "salida")
_VARIA = (
    (re.compile(r"\b\d{1,2}:\d{2}\b"), "#:##"),
    (re.compile(r"\bhace \d+ (s|min|h|días?|meses|mes)\b"), "hace #"),
)


def normalizar(texto):
    for patron, por in _VARIA:
        texto = patron.sub(por, texto)
    return texto


def diferencias_de_texto(antes, despues):
    """{escena: [«-quitado», «+añadido»]} solo de las escenas que cambian."""
    out = {}
    for escena in sorted(set(antes) | set(despues)):
        a, b = [normalizar(t) for t in antes.get(escena, [])], [normalizar(t) for t in despues.get(escena, [])]
        if a != b:
            cambios = [l for l in difflib.unified_diff(a, b, lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
            out[escena] = cambios
    return out


def diferencia_de_imagen(a, b, tolerancia=24):
    """(fracción de píxeles distintos, imagen «antes | después | cambios») o (0.0, None)."""
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        ancho, alto = max(ia.width, ib.width), max(ia.height, ib.height)
        ia, ib = (_rellenar(i, ancho, alto) for i in (ia, ib))
    d = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > tolerancia else 0)
    fraccion = d.histogram()[255] / (d.width * d.height)
    if not fraccion:
        return 0.0, None
    marca = ib.copy()
    marca.paste((255, 0, 160), mask=d)
    junta = Image.new("RGB", (ia.width * 3 + 16, ia.height), (128, 128, 128))
    for i, im in enumerate((ia, ib, marca)):
        junta.paste(im, (i * (ia.width + 8), 0))
    return fraccion, junta


def _rellenar(im, ancho, alto):
    from PIL import Image
    base = Image.new("RGB", (ancho, alto), (255, 0, 160))
    base.paste(im, (0, 0))
    return base


def _carpeta(nombre):
    return nombre if os.path.isdir(nombre) else os.path.join(SALIDA, nombre)


def main(args):
    if len(args) < 2:
        print(__doc__)
        return 2
    antes, despues = _carpeta(args[0]), _carpeta(args[1])
    minimo = float(args[args.index("--pixeles") + 1]) / 100 if "--pixeles" in args else 0.001
    for c in (antes, despues):
        if not os.path.isdir(c):
            print("No existe la carpeta de capturas:", c)
            return 2
    cambios = 0
    textos = []
    for c in (antes, despues):
        try:
            with open(os.path.join(c, "textos.json"), encoding="utf-8") as f:
                textos.append(json.load(f))
        except (OSError, ValueError):
            textos.append(None)
    if None in textos:
        print("Sin textos.json en alguno de los dos recorridos: solo se comparan las imágenes.")
    else:
        for escena, lineas in diferencias_de_texto(*textos).items():
            cambios += 1
            print(f"TEXTO  {escena}")
            for l in lineas[:12]:
                print("         " + l[:160])
            if len(lineas) > 12:
                print(f"         … y {len(lineas) - 12} más")
    a = {f for f in os.listdir(antes) if f.endswith(".png")}
    b = {f for f in os.listdir(despues) if f.endswith(".png")}
    for f in sorted(a ^ b):
        cambios += 1
        print(f"IMAGEN {f}: solo está en «{'antes' if f in a else 'después'}»")
    destino = os.path.join(despues, "diferencias")
    for f in sorted(a & b):
        fraccion, junta = diferencia_de_imagen(os.path.join(antes, f), os.path.join(despues, f))
        if fraccion >= minimo:
            cambios += 1
            os.makedirs(destino, exist_ok=True)
            junta.save(os.path.join(destino, f))
            print(f"IMAGEN {f}: {fraccion:.1%} de píxeles distintos")
    print(f"diferencias: {cambios}" + (f" (imágenes en {destino})" if os.path.isdir(destino) else ""))
    return 1 if cambios else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))

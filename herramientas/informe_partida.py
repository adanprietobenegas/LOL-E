"""Informe de la ÚLTIMA partida real, leído de diag.log y error.log (solo lectura, no abre nada).

    python herramientas/informe_partida.py [--todo] [--version X.Y.Z]

Corta el diagnóstico desde el último «-> ChampSelect» (o desde el último arranque) y dice, punto por punto, qué salió bien, qué merece mirarse y qué no se vio:
tiempos de la ventana, avisos sonoros, cruces, análisis, PL y errores. Lo que solo se ve a ojo está en docs/REVISION_PARTIDA_REAL.md.
`--todo`: todo el diagnóstico desde el último arranque. Sin datos personales: solo cuenta y copia líneas del propio diagnóstico."""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BIEN, OJO, NADA = "BIEN ", "OJO  ", "----"
CACHE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "LOL-E", "cache")
SONIDOS = ("Barón", "Dragón", "Larvas", "Heraldo", "Objeto completado", "Puedes comprar")


def cortar(lineas, todo=False):
    """La parte del diagnóstico que toca: desde el último arranque (todo) o desde el último paso a la selección de campeón."""
    ini = max((i for i, l in enumerate(lineas) if " arranca ---" in l), default=0)
    lineas = lineas[ini:]
    if todo:
        return lineas
    sel = max((i for i, l in enumerate(lineas) if "-> ChampSelect" in l), default=None)
    return lineas[sel:] if sel is not None else lineas


def analizar(lineas, version=None, errores=(), completo=None):
    """[(estado, texto)] con lo comprobable en el diagnóstico de una partida. `errores`: líneas nuevas de error.log. `completo`: el diagnóstico sin cortar
    (de ahí sale la versión en marcha; el recorte empieza en la selección y ya no incluye el arranque)."""
    out = []
    txt = [re.sub(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  ", "", l) for l in lineas]
    buscar = lambda pat: [t for t in txt if re.search(pat, t)]
    if version:
        v = [re.search(r"LOL-E (\S+) arranca", l) for l in (completo if completo is not None else lineas) if " arranca ---" in l]
        v = [m.group(1) for m in v if m]
        out.append((BIEN if v and v[-1] == version else OJO, f"Versión en marcha: {v[-1] if v else 'no consta'} (se esperaba {version})"))
    if not buscar(r"-> ChampSelect"):
        out.append((NADA, "No hay selección de campeón en este diagnóstico: ¿se ha jugado ya? (--todo muestra desde el arranque)"))
    for t in buscar(r"Selección pintada"):
        m = re.search(r"entera a los ([\d.]+) s", t)
        s = float(m.group(1)) if m else 0
        out.append((BIEN if s <= 2.5 else OJO, t + ("" if s <= 2.5 else "  <- más de 2,5 s: lenta")))
    if not buscar(r"Selección pintada"):
        out.append((NADA, "Sin línea «Selección pintada»: no hubo selección o no se pintó"))
    cr = buscar(r"Cruces del rival de línea")
    out.append((OJO if cr else BIEN, f"Cruces del rival: {len(cr)} fallos de descarga" + (f" ({cr[0][:120]})" if cr else " (o ninguno que apuntar)")))
    avisos = buscar(r"Aviso sonoro:")
    vistos = {n for n in SONIDOS if any(n.lower() in a.lower() for a in avisos)}
    out.append((BIEN if avisos else NADA, f"Avisos sonoros: {len(avisos)} (" + ", ".join(sorted(vistos)) + ")" if avisos else "Sin avisos sonoros apuntados (¿partida corta o sonidos apagados?)"))
    for a in avisos:
        out.append((NADA, "   " + a))
    lentos = buscar(r"Evento «.*» tardó")
    out.append((OJO if lentos else BIEN, "Eventos lentos de la ventana (>0,4 s): " + (str(len(lentos)) if lentos else "ninguno")))
    for t in lentos:
        out.append((NADA, "   " + t))
    res = buscar(r"Resumen de la partida pintado")
    out.append((OJO if res else BIEN, ("Resumen tarda más de 0,5 s: " + res[-1]) if res else "Resumen de fin de partida: menos de 0,5 s (no hay línea)"))
    if buscar(r"Partida terminada: "):
        out.append((BIEN, buscar(r"Partida terminada: ")[-1]))
        sa = buscar(r"Sin análisis de la partida")
        out.append((OJO if sa else BIEN, "Análisis a la primera" if not sa else "El análisis falló a la primera y se reintentó: " + sa[-1]))
        pl = buscar(r"Variación de PL")
        out.append(((OJO if any("no se pudo" in p or "no se ha movido" in p for p in pl) else BIEN) if pl else NADA, (pl[-1] if pl else "Sin línea de variación de PL (cola sin rango o remake)")))
    else:
        out.append((NADA, "La partida aún no ha terminado (no hay «Partida terminada»)"))
    fb = buscar(r"Fallo en el bucle")
    out.append((OJO if fb else BIEN, "Fallos del bucle: " + (fb[-1] if fb else "ninguno")))
    if buscar(r"no se cerró normalmente"):
        out.append((OJO, "La vez anterior LOL-E no se cerró normalmente"))
    out.append((OJO if errores else BIEN, "error.log: " + (f"{len(errores)} líneas nuevas; última: {errores[-1][:200]}" if errores else "sin errores nuevos")))
    return out


def leer(nombre):
    p = os.path.join(CACHE, nombre)
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return []


def main(argv):
    todo = "--todo" in argv
    version = argv[argv.index("--version") + 1] if "--version" in argv else None
    if not os.path.isdir(CACHE):
        print(f"No encuentro la carpeta de datos de LOL-E ({CACHE}).")
        return 2
    diag = cortar(leer("diag.log"), todo)
    marca = re.match(r"\d{4}-\d\d-\d\d", diag[0]).group(0) if diag and re.match(r"\d{4}-\d\d-\d\d", diag[0]) else ""
    errores = [l for l in leer("error.log") if marca and l[:10] >= marca and re.match(r"\d{4}-", l)]
    print(f"Informe de la última partida ({len(diag)} líneas de diagnóstico desde {diag[0][:19] if diag else '?'})")
    for estado, texto in analizar(diag, version, errores, leer("diag.log")):
        print(f"  {estado} {texto}")
    print("\nLo que solo se ve a ojo: docs/REVISION_PARTIDA_REAL.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

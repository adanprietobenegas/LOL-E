"""Busca builds «poco comunes» en op.gg: de otro tipo (AP, AD, Tanque) que la principal y con uso suficiente, o que suben.

    python herramientas/builds_raras.py ezreal:middle yorick:top           # campeón:línea (top, jungle, middle, bottom, support)
    python herramientas/builds_raras.py --todos-los-tops                    # no hace falta: solo lo que le pases

Solo lee (op.gg, Data Dragon), sin abrir ninguna ventana: se puede usar con una partida en curso. Cada campeón/línea es una descarga de unos
700 KB, guardada un día en la caché normal de la app; no pases listas enormes.
"""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import items as itemsmod
import lol_advisor as core
import nucleo
import opgg_builds
import shopping

MIN_USE = 3.0   # % de uso mínimo para que una build cuente


def main(args):
    champs = core.load_champions()
    items = itemsmod.load(nucleo.CACHE, nucleo.DD_VERSION)
    by_name = {c["name"].lower().replace(" ", "").replace("'", ""): cid for cid, c in champs.items()}
    by_name.update({c["icon"].lower(): cid for cid, c in champs.items()})
    for a in args:
        name, _, lane = a.partition(":")
        cid = by_name.get(name.lower().replace(" ", "").replace("'", ""))
        if not cid or lane not in opgg_builds.LANE:
            print(f"{a}: campeón o línea no reconocidos")
            continue
        try:
            d = opgg_builds.load(nucleo.CACHE, champs[cid], lane)
        except Exception as e:
            print(f"{champs[cid]['name']} {lane}: {e}")
            continue
        rows = d["core"]
        usual = shopping.build_kind(items, rows[0]["items"])
        print(f"\n{champs[cid]['name']} · {lane}  (la más usada es {usual or '?'})")
        for r in rows:
            kind = shopping.build_kind(items, r["items"])
            gain = opgg_builds.rising(d, r["items"])
            tag = ("  <-- DISTINTA" if kind and usual and kind != usual and r["pr"] >= MIN_USE else "") + (f"  sube {gain:.1f} puntos" if gain else "")
            names = " + ".join((items.get(i) or {}).get("n", str(i)) for i in r["items"])
            print(f"  {kind or '?':7} {r['pr']:5.1f} %  {r['wr']:5.1f} % victorias  {r['games']:>6} partidas  {names}{tag}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
    else:
        main(sys.argv[1:])

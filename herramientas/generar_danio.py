"""Genera assets/danio.json: el daño medio (físico, mágico, verdadero) de cada campeón en su línea principal, de las páginas públicas de Lolalytics.

Conviene repetirlo de vez en cuando (cambio de temporada, reworks o campeones nuevos). Pide las páginas de una en una, con pausa, para no molestar a la
fuente ni a la conexión (unos 20 MB y siete minutos). Uso: python herramientas/generar_danio.py [pausa en segundos]"""
import gzip
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

import builds
import danio
import lol_advisor as core


def pagina(champ):
    pide = urllib.request.Request(builds.url(champ, "").split("?")[0], headers={**builds.UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(pide, timeout=30) as r:
        d = r.read()
        return (gzip.decompress(d) if r.headers.get("Content-Encoding") == "gzip" else d).decode("utf8")


def main():
    pausa = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
    core.install_certs()
    champs = core.load_champions()
    anterior = danio.load().get("champs") or {}
    out, fallan, parche = {}, [], ""
    for n, (cid, c) in enumerate(sorted(champs.items(), key=lambda x: x[1]["name"]), 1):
        try:
            h = pagina(c)
            v = danio.parse(h)
            parche = parche or builds.patch_of(h)
        except Exception as e:
            v = None
            print(f"  {c['name']}: {type(e).__name__}")
        if v:
            out[str(cid)] = v
        else:
            fallan.append(c["name"])
            if str(cid) in anterior:
                out[str(cid)] = anterior[str(cid)]   # mejor la medida de antes que ninguna
        if n % 25 == 0:
            print(f"{n} de {len(champs)}…", flush=True)
        time.sleep(pausa)
    if len(out) < 0.9 * len(champs):
        print(f"Solo {len(out)} de {len(champs)} campeones: no se guarda (¿ha cambiado la página?).")
        return 1
    path = os.path.join(ROOT, "assets", "danio.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"patch": parche, "verificado": time.strftime("%Y-%m-%d"), "champs": dict(sorted(out.items(), key=lambda x: int(x[0])))}, f, separators=(",", ":"))
        f.write("\n")
    print(f"{len(out)} campeones guardados (parche {parche or 'sin indicar'}). Sin cifra: {', '.join(fallan) or 'ninguno'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

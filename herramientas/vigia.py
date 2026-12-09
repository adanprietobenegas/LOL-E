"""Vigila una partida sin tocar nada: lee diag.log / error.log y guarda fotos de la ventana de LOL-E cuando cambia.
Escribe una línea solo por lo que merece mirarse (fase, selección, errores, páginas de runas) y, en selección, una foto cada 25 s como mucho.
Uso: python -u herramientas/vigia.py [fase actual: None, Lobby, ChampSelect, InProgress...]. Solo lee; no abre ventanas. En Claude Code, lanzarlo con
la herramienta Monitor (caduca a los 30 minutos: volver a lanzarlo con la fase en curso). Pararlo cuando el usuario deje de jugar."""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "LOL-E", "cache")
SHOTS = os.path.join(tempfile.gettempdir(), "lole-vigia")
sys.stdout.reconfigure(encoding="utf-8")


def size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


pos = {n: size(os.path.join(CACHE, n)) for n in ("diag.log", "error.log")}
phase, last_hash, last_shot, last_told, minimised = (sys.argv[1] if len(sys.argv) > 1 else "None"), "", 0.0, time.time(), False
sys.path.insert(0, os.path.dirname(HERE))
import lol_advisor as core
import cliente_lcu
import nucleo

lcu, pages_seen = None, None


def client_pages():
    """Solo lee: página de runas seleccionada y páginas propias."""
    global lcu
    try:
        lcu = lcu or cliente_lcu.LCU(*cliente_lcu.find_client(nucleo.load_conf()))
        pages = [p for p in lcu.get("/lol-perks/v1/pages") if p.get("isEditable")]
        current = next((p["name"] for p in pages if p.get("current")), "(una de serie)")
        return f"seleccionada «{current}»; propias: {[p['name'] for p in pages]}"
    except Exception:
        lcu = None
        return None


print("vigía en marcha", flush=True)
while True:
    for name in pos:
        p = os.path.join(CACHE, name)
        n = size(p)
        if n < pos[name]:
            pos[name] = 0
        if n > pos[name]:
            with open(p, "rb") as f:
                f.seek(pos[name])
                text = f.read(n - pos[name]).decode("utf-8", "replace")
            pos[name] = n
            if name == "error.log":
                print("ERROR NUEVO: " + " | ".join(text.strip().splitlines()[-6:])[:900], flush=True)
                continue
            for line in text.splitlines():
                if "Historial: el cliente entregó" in line or not line.strip():
                    continue
                if "Fase:" in line:
                    phase = line.rsplit("->", 1)[-1].strip()
                    last_told = 0.0
                print("diag " + line[11:300], flush=True)
    every = {"ChampSelect": 6, "InProgress": 60}.get(phase, 20)
    if time.time() - last_shot >= every:
        last_shot = time.time()
        stamp = time.strftime("%H%M%S")
        r = subprocess.run([sys.executable, os.path.join(HERE, "foto_ventana.py"), stamp], capture_output=True, text=True, errors="replace",
                           creationflags=0x08000000)
        mini = "minimizada" in r.stdout
        if mini != minimised:
            minimised = mini
            print("ventana " + ("MINIMIZADA (no se puede ver)" if mini else "visible"), flush=True)
        shots = [os.path.join(SHOTS, f) for f in os.listdir(SHOTS) if f.startswith(stamp + "_")] if os.path.isdir(SHOTS) else []
        if shots:
            with open(shots[0], "rb") as f:
                h = hashlib.md5(f.read()).hexdigest()
            if h == last_hash:
                for s in shots:
                    os.remove(s)
            else:
                last_hash = h
                wait = {"ChampSelect": 25, "InProgress": 420}.get(phase, 90)
                if time.time() - last_told >= wait:
                    last_told = time.time()
                    print(f"foto [{phase}] {shots[0]}", flush=True)
    if phase in ("ChampSelect", "GameStart", "InProgress"):
        now_pages = client_pages()
        if now_pages and now_pages != pages_seen:
            pages_seen = now_pages
            print(f"runas en el cliente [{phase}]: {now_pages}", flush=True)
    time.sleep(2)

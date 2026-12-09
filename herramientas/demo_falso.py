"""La app entera (ventana real + bucle real) contra el cliente falso: cola -> selección -> partida -> fin, con capturas.

    python herramientas/demo_falso.py [segundos_por_paso] [carpeta]

Usa una carpeta de datos temporal (no toca cache/ del proyecto, salvo para copiar campeones e imágenes ya descargadas) y
abre la ventana en el monitor secundario. Sirve para ver que la pestaña «Asesor» se pinta de verdad cuando el bucle
recibe una selección, no solo con datos inyectados (herramientas/capturas.py).
"""
import os, shutil, sys, tempfile, threading, time
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D); sys.path.insert(0, HERE)
import _comun
_comun.exigir_sin_partida("una ventana de LOL-E en tu pantalla")
PASO = float(sys.argv[1]) if len(sys.argv) > 1 else 7
OUT = os.path.join(HERE, "salida", sys.argv[2] if len(sys.argv) > 2 else "demo_falso")
os.makedirs(OUT, exist_ok=True)
os.environ["LOLE_GEOMETRY"] = "560x730+-1360+212"

from PIL import ImageGrab
import lol_advisor as core, history, players, analysis, meta
import asesor
import cliente_lcu
import motor
import nucleo
from cliente_falso import ClienteFalso, GUION

REAL = nucleo.CACHE
TMP = os.path.join(tempfile.mkdtemp(), "cache")
shutil.copytree(REAL, TMP, ignore=shutil.ignore_patterns("history*", "games*", "account.json", "analysis", "last_*", "*.log", "live_samples"))
champs = core.load_champions()
nucleo.CACHE = TMP
import gui as g
g.CACHE = TMP
g.save_conf = nucleo.save_conf = lambda c: None
history.ACCOUNT = ""
conf = nucleo.load_conf()
conf.update(auto_update=False, auto_install=False, beep=False, animations=False, topmost_mode="nunca")
try:
    asesor.META["data"] = meta.load(TMP, nucleo.DD_VERSION or "16.21.1", "gold_plus")
except Exception as e:
    print("sin meta:", e, flush=True)

RIVAL = bool(os.environ.get("LOLE_RIVAL"))   # prueba del rival elegido a mano: Tryndamere (23) en la jungla rival y 3 victorias tuyas con Malphite contra él
if RIVAL:
    import cliente_falso, json
    cliente_falso.SELECCION["theirTeam"][1]["championId"] = 23
    json.dump({str(900 + i): {"c": 54, "w": True, "r": "TOP", "o": 23, "q": 420, "t": 1000 + i, "a": [], "p": [], "rv": history.ROLE_V} for i in range(3)},
              open(os.path.join(TMP, "games_yo-puuid-0001.json"), "w"))
fake = ClienteFalso(modo=os.environ.get("LOLE_MODO", "sr"))   # LOLE_MODO=aram | arena
import augments, cliente_falso as _cf
augments.fetch_live = lambda: _cf.live_sample() if fake.fase == "InProgress" else None   # la API en vivo del juego solo existe en partida
t0 = time.time()
guion = ["None"] + GUION   # un paso de reposo al principio para ver el inicio
fake.guion = guion
fake.dormir = lambda _s=0: time.sleep(0.25)                       # el bucle va a su ritmo real…
type(fake).paso = property(lambda self: int((time.time() - t0) / PASO), lambda self, v: None)   # …y el guion avanza por reloj
cliente_lcu.find_client, cliente_lcu.LCU = (lambda conf: ("x",)), (lambda *a: fake)
core.start_meta = core.play_phase = core.detect_account = lambda *a, **k: None
core.maybe_update_opgg = lambda *a, **k: None
players.fetch_team = lambda lcu, session, emit, party=(): emit({})
players.fetch_roster = lambda *a, **k: None
players.lobby_party = lambda *a, **k: None
analysis.load = lambda *a, **k: None

ui = g.GUI(conf, champs)
errs = []
ui.root.report_callback_exception = lambda *a: (errs.append(a[1]), print("ERROR en callback:", repr(a[1]), flush=True))
_st = ui.status
ui.status = lambda text: (print("pie:", text, flush=True), _st(text))


def grab(name):
    ui.root.update_idletasks()
    x, y, w, h = ui.root.winfo_rootx(), ui.root.winfo_rooty(), ui.root.winfo_width(), ui.root.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).save(os.path.join(OUT, name + ".png"))
    print("capturada", name, "| vista:", ui.view, "| página:", ui.page, flush=True)


def malphite():
    r = ui.ctx.get("r") or {}
    c = next((x for x in r.get("cands", []) if x["cid"] == 54), None)
    return (r.get("lane_opp"), r.get("lane_opp_auto"), c and c["score"], c and [w for w in c["why"] if w.startswith("contra")])


if RIVAL:
    ui.root.after(int(4.9 * PASO * 1000), lambda: print("ANTES   (rival, auto, puntos de Malphite, motivo):", malphite(), flush=True))
    ui.root.after(int(5.0 * PASO * 1000), lambda: ui.set_opp(23))
    ui.root.after(int(5.0 * PASO * 1000) + 3500, lambda: print("DESPUÉS (rival, auto, puntos de Malphite, motivo):", malphite(), flush=True))
for i, fase in enumerate(guion):
    ui.root.after(int((i + 0.8) * PASO * 1000), lambda i=i, fase=fase: grab(f"{i:02d}_{fase}"))
ui.root.after(int((len(guion) + 0.3) * PASO * 1000), ui.close)
threading.Thread(target=motor.run, args=(conf, champs, ui), daemon=True).start()
ui.root.mainloop()
log = os.path.join(TMP, "error.log")
print("errores de ventana:", len(errs), "| registro de errores:", open(log, encoding="utf-8").read()[:1500] if os.path.exists(log) else "vacío", flush=True)
print(open(os.path.join(TMP, "diag.log"), encoding="utf-8").read(), flush=True)

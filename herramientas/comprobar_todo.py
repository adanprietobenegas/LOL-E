"""Comprobación completa antes de publicar una versión. No necesita el cliente de LoL.

    python herramientas/comprobar_todo.py              # un paso detrás de otro; se para al primer fallo
    python herramientas/comprobar_todo.py --paralelo   # en tres carriles a la vez: unos 7 minutos en vez de 15
    python herramientas/comprobar_todo.py --rapido     # solo las pruebas y las pantallas a un ancho (tras un cambio; NO vale para publicar)

Pasos:
  1. las pruebas unitarias,
  2. un recorrido por TODAS las pantallas con la ventana real (a 560 y a 1340 px de ancho), sin guardar imágenes:
     cualquier error al pintar, de la ventana o registrado, cuenta como fallo,
  3. la app entera (ventana + bucle principal) contra el cliente falso: cola, selección, partida y fin; en la Grieta y en ARAM (con datos en vivo),
  4. las notas del parche contra la web y la demostración guiada.
La salida entera de cada paso queda en `herramientas/salida/comprobar_todo.log` según va terminando.
Abre la ventana en el monitor secundario. Con una partida en curso se niega a empezar.
En paralelo cada carril trabaja con una copia de `cache/`. Las demostraciones van por reloj: si con el PC cargado falla una, repetir sin `--paralelo`.
"""
import os, shutil, subprocess, sys, tempfile, threading, time

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import _comun

PY = sys.executable
RAIZ = os.path.dirname(D)
LOG = os.path.join(D, "salida", "comprobar_todo.log")
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
_candado = threading.Lock()
_DEMO_BIEN = lambda s: "errores de ventana: 0 | registro de errores: vacío" in s and "Partida terminada" in s


class Paso:
    def __init__(self, nombre, script, args=(), env=None, bien=lambda salida: True, rapido=False):
        self.nombre, self.script, self.args, self.env, self.bien, self.rapido = nombre, script, list(args), env or {}, bien, rapido


def carriles(rapido=False):
    """Tres grupos de pasos que no se estorban entre sí, repartidos para que duren parecido (cada recorrido de pantallas es el paso
    más largo y va solo). En serie se ejecutan en este orden: las pruebas primero, que son rápidas y paran antes."""
    def pantallas(ancho, es_rapido):
        return Paso(f"Todas las pantallas a {ancho} px", "capturas.py", [str(ancho), "730", f"comprobacion_{ancho}"],
                    {"LOLE_SINFOTO": "1", "LOLE_PAGINAS": "2"}, lambda s: "errores: 0" in s, es_rapido)
    grupos = [
        [Paso("Pruebas unitarias", "tests_unitarios.py", bien=lambda s: "\nOK" in s, rapido=True),
         Paso("Las notas del parche contra la web real de Riot (sin red, se omite)", "parche_vivo.py",
              bien=lambda s: "parche en vivo: bien" in s or "no es un fallo" in s),
         Paso("La app entera contra el cliente falso", "demo_falso.py", ["5", "comprobacion_demo"], bien=_DEMO_BIEN),
         Paso("La app entera contra el cliente falso, en ARAM", "demo_falso.py", ["5", "comprobacion_demo_aram"], {"LOLE_MODO": "aram"}, _DEMO_BIEN),
         Paso("La demostración guiada: todas las lecciones del recorrido", "demo_capturas.py", ["1100", "760", "comprobacion_tour"], {"LOLE_TOUR": "todo"},
              lambda s: "errores: 0" in s and "capturada 99_fin" in s)],
        [pantallas(560, False)],
        [pantallas(1340, True)],
    ]
    if rapido:
        grupos = [[p for p in g if p.rapido] for g in grupos]
    return [g for g in grupos if g]


def ejecutar(paso, extra=None):
    """(bien, segundos, líneas que explican el fallo)."""
    t = time.time()
    try:
        r = subprocess.run([PY, os.path.join(D, paso.script), *paso.args], capture_output=True, encoding="utf-8", errors="replace",
                           env={**ENV, **paso.env, **(extra or {})}, timeout=900)   # los hijos escriben UTF-8
        salida, codigo = (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired as e:
        salida, codigo = f"sin respuesta en {e.timeout} s", 1
    ok = codigo == 0 and paso.bien(salida)
    seg = time.time() - t
    with _candado:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"\n=== {paso.nombre} · {'bien' if ok else 'MAL'} · {seg:.0f} s ===\n{salida}\n")
    malos = [l for l in salida.splitlines() if any(k in l for k in ("ERROR", "FALLA", "Traceback", "errores de ventana: 1", "FAIL"))]
    return ok, seg, (malos or salida.splitlines()[-15:])[:25]


def anunciar(paso, ok, seg, malos, fallidos):
    with _candado:
        print(f"  {'bien' if ok else 'MAL '}  {seg:>4.0f} s  {paso.nombre}", flush=True)
        if not ok:
            fallidos.append(paso.nombre)
            print("\n".join(("          " + l)[:200] for l in malos), flush=True)


def correr(grupos, paralelo, ejecutar=ejecutar, preparar=None):
    """Los nombres de los pasos que fallan. En serie se para al primero; en paralelo cada carril se para al primer fallo suyo."""
    fallidos = []

    def carril(pasos, extra):
        for p in pasos:
            ok, seg, malos = ejecutar(p, extra)
            anunciar(p, ok, seg, malos, fallidos)
            if not ok:
                return False
        return True

    if paralelo:
        hilos = [threading.Thread(target=carril, args=(g, preparar() if preparar else None)) for g in grupos]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
    else:
        for g in grupos:
            if not carril(g, None):
                break
    return fallidos


def main(args):
    _comun.exigir_sin_partida("una comprobación pesada")
    rapido, paralelo = "--rapido" in args, "--paralelo" in args
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("comprobar_todo " + " ".join(args) + "\n")
    copias = []

    def preparar():
        """Cada carril con su carpeta de datos (copia de `cache/`), para que dos ventanas no se pisen los archivos."""
        d = tempfile.mkdtemp(prefix="lole-carril-")
        copias.append(d)
        if os.path.isdir(os.path.join(RAIZ, "cache")):
            shutil.copytree(os.path.join(RAIZ, "cache"), os.path.join(d, "cache"))
        if os.path.exists(os.path.join(RAIZ, "config.json")):
            shutil.copy2(os.path.join(RAIZ, "config.json"), d)
        return {"LOLE_DATA_DIR": d}

    t = time.time()
    try:
        fallidos = correr(carriles(rapido), paralelo, preparar=preparar if paralelo else None)
    finally:
        for d in copias:
            shutil.rmtree(d, ignore_errors=True)
    print(f"\nTotal: {time.time() - t:.0f} s · salida completa en {LOG}")
    if fallidos:
        print("LA COMPROBACIÓN HA FALLADO en:", "; ".join(fallidos))
        return 1
    print("Comprobación rápida en verde (para publicar hace falta la completa)." if rapido else "TODO BIEN: se puede publicar (si el usuario lo confirma).")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))

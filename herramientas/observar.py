"""Observa LOL-E en uso real (cola, selección, partida) a nivel de funcionamiento: qué fases pasó, qué pantallas miró y cuánto, qué avisos de estado
enseñó y cuáles se repitieron, y qué ideas salen de ahí (pantallas que nadie abre, avisos que se repiten, fases largas).
Requiere que LOL-E se haya abierto con LOLE_OBSERVAR=1 (`herramientas/observar.py abrir`): escribe en `observacion/` (fuera del repositorio).
  python herramientas/observar.py abrir      abre LOL-E desde el código con el modo observador (no cierra otras copias)
  python herramientas/observar.py seguir     en directo: una línea por fase/pantalla/aviso nuevo y una foto pasiva de la ventana en cada cambio de fase
  python herramientas/observar.py informe [archivo]   resumen de la última sesión (o del archivo dado) con ideas
Solo lee lo que LOL-E anota; no toca el cliente de LoL ni la partida."""
import collections
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(HERE)
CARPETA = os.path.join(RAIZ, "observacion")
sys.stdout.reconfigure(encoding="utf-8")
PANTALLAS = ["Inicio", "Selección", "Partida", "Historial", "Repertorio", "Enfrentamiento", "Meta", "Datos"]   # orientativo: se comparan con las que vio


def ultima():
    arch = sorted(glob.glob(os.path.join(CARPETA, "sesion_*.jsonl")))
    return arch[-1] if arch else None


def leer(ruta):
    out = []
    for linea in open(ruta, encoding="utf-8", errors="replace"):
        try:
            out.append(json.loads(linea))
        except ValueError:
            pass
    return out


def hms(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def informe(ev):
    if not ev:
        return "Sin datos: abre LOL-E con «observar.py abrir» y úsalo un rato."
    t0, t1 = ev[0]["t"], ev[-1]["t"]
    out = [f"Sesión de {hms(t1 - t0)} ({len(ev)} sucesos)"]
    fases = [(e["t"], e["fase"]) for e in ev if e["tipo"] == "fase"]
    if fases:
        out.append("\nFASES")
        for i, (t, f) in enumerate(fases):
            fin = fases[i + 1][0] if i + 1 < len(fases) else t1
            out.append(f"  {hms(t - t0)}  {f:<14} {hms(fin - t)}")
    pant = [(e["t"], e["nombre"]) for e in ev if e["tipo"] == "pantalla"]
    tiempo = collections.Counter()
    for i, (t, n) in enumerate(pant):
        tiempo[n] += (pant[i + 1][0] if i + 1 < len(pant) else t1) - t
    if pant:
        out.append("\nPANTALLAS (tiempo mirándolas)")
        for n, s in tiempo.most_common():
            out.append(f"  {n:<16} {hms(s)}  ({sum(1 for _, x in pant if x == n)} veces)")
        sin = [p for p in PANTALLAS if p not in tiempo]
        if sin:
            out.append("  Sin abrir: " + ", ".join(sin))
    est = collections.Counter(e["texto"] for e in ev if e["tipo"] == "estado" and e["texto"])
    if est:
        out.append("\nAVISOS DE ESTADO (veces)")
        for t, n in est.most_common(8):
            out.append(f"  {n:>3}  {t}")
    evs = collections.Counter(e["nombre"] for e in ev if e["tipo"] == "evento")
    if evs:
        out.append("\nEVENTOS MOTOR→VENTANA: " + ", ".join(f"{k} {v}" for k, v in evs.most_common(10)))
    sel = [e for e in ev if e["tipo"] == "seleccion"]
    if sel:
        out.append("\nSELECCIÓN: lo recomendado frente a lo elegido (ids de campeón)")
        for e in sel:
            marca = "bloqueado" if e["bloqueado"] else "marcado"
            seguido = e["mine"] in e["top"]
            out.append(f"  {hms(e['t'] - t0)}  línea {e['linea'] or '?'}  top {e['top']}  {marca} {e['mine'] or '—'}"
                       + ("  (era de los recomendados)" if seguido else "  (NO estaba entre los recomendados)" if e["mine"] else ""))
    for e in (x for x in ev if x["tipo"] == "fin_partida" and x.get("hojas")):
        sonadas = {k: v for k, v in e["hojas"].items() if not isinstance(v, str)}
        out.append(f"\nFIN DE PARTIDA ({e['ruta'].rsplit('/', 1)[-1]}): {len(e['hojas'])} claves; números/sí-no que suenan a PL o castigo:")
        out.extend(f"  {k} = {v}" for k, v in list(sonadas.items())[:30])
    sonidos = [e for e in ev if e["tipo"] == "aviso_sonoro"]
    if sonidos:
        out.append(f"\nAVISOS SONOROS ({len(sonidos)})")
        por_tipo = collections.defaultdict(list)
        for e in sonidos:
            por_tipo[e["nombre"]].append(e["minuto"])
        for n, ms in sorted(por_tipo.items()):
            out.append(f"  {n:<22} {len(ms)}  minutos {', '.join(f'{m:g}' for m in ms)}")
    comp = [e for e in ev if e["tipo"] == "compra"]
    if comp:
        out.append(f"\nSIGUIENTE OBJETO ({len(comp)} cambios; id · pagable · después · «O también» [id, %, partidas])")
        for e in comp[:25]:
            out.append(f"  {hms(e['t'] - t0)}  {e['objeto']}  {'sí' if e['pagable'] else 'no'}  {e['despues']}  {e['alternativas'] or ''}")
        con_alts = sum(1 for e in comp if e["alternativas"])
        out.append(f"  Con alternativas «O también»: {con_alts} de {len(comp)} cambios")
    pulsos = [e for e in ev if e["tipo"] == "partida"]
    if pulsos:
        u = pulsos[-1]
        out.append(f"\nPARTIDA ({len(pulsos)} pulsos cada 30 s): último a los {u['min']:g} min, modo {u['modo']}, {u['k']}/{u['d']}/{u['a']}, {u['cs']} cs, oro sin gastar {u['oro']}")
        mx = max(pulsos, key=lambda p: p["oro"])
        out.append(f"  Máximo oro sin gastar: {mx['oro']} a los {mx['min']:g} min")
    clics = [e for e in ev if e["tipo"] == "clic"]
    if clics:
        por = collections.Counter((e["pagina"], e["control"], e["texto"]) for e in clics)
        out.append(f"\nCLICS ({len(clics)}): pantalla, control, pestaña")
        for (p_, c_, t_), n in por.most_common(8):
            out.append(f"  {n:>3}  {p_ or '?'}  {c_}  {t_}")
    lentos = [e for e in ev if e["tipo"] == "repintado"]
    if lentos:
        out.append("\nREPINTADOS LENTOS (>0,15 s)")
        for e in sorted(lentos, key=lambda x: -x["seg"])[:6]:
            out.append(f"  {e['seg']:>5.2f} s  {e['evento']}  a los {hms(e['t'] - t0)}")
    ideas = []
    if sel and sum(1 for e in sel if e["bloqueado"] and e["mine"] and e["mine"] not in e["top"]) and not any(e["bloqueado"] and e["mine"] in e["top"] for e in sel):
        ideas.append("Bloqueaste un campeón que no estaba entre los recomendados: mira por qué (¿gusto, comodidad, algo que LOL-E no ve?).")
    if sel and len({tuple(e["top"]) for e in sel}) > 6:
        ideas.append("La lista de recomendados cambió más de 6 veces en la selección: ¿marea? Quizá convenga estabilizarla.")
    if lentos:
        ideas.append("Hubo repintados lentos: revisar esos eventos (`diag.log` los anota también).")
    if pulsos and max(p["oro"] for p in pulsos) >= 1500:
        mx = max(pulsos, key=lambda p: p["oro"])
        ideas.append(f"Llegaste a {mx['oro']} de oro sin gastar (min {mx['min']:g}): ¿faltó un aviso de «puedes comprar» o la compra no estaba clara?")
    if pulsos and not comp:
        ideas.append("Partida sin ninguna lectura de «Siguiente objeto»: ¿plan sin cargar o ventana oculta?")
    if pulsos and not sonidos:
        ideas.append("Ningún aviso sonoro en la partida: ¿apagados o sin dispararse?")
    if pant and len(tiempo) <= 2:
        ideas.append("Casi no se navega: lo que importa debería estar en la pantalla que se queda abierta; lo demás, candidato a simplificar.")
    rep = [t for t, n in est.items() if n >= 5]
    if rep:
        ideas.append(f"Avisos de estado repetidos 5+ veces ({len(rep)}): ruido, o falta un estado final que los sustituya.")
    largas = [(f, fin) for (t, f), fin in ((fases[i], (fases[i + 1][0] if i + 1 < len(fases) else t1) - fases[i][0]) for i in range(len(fases))) if fin > 1800]
    if largas:
        ideas.append("Fases de más de 30 min: " + ", ".join(f"{f} {hms(d)}" for f, d in largas))
    out.append("\nIDEAS\n" + ("\n".join("  · " + i for i in ideas) if ideas else "  (nada llamativo con esta sesión)"))
    return "\n".join(out)


def seguir():
    visto, fase_foto = 0, None
    print("Siguiendo la última sesión (Ctrl+C para parar)…", flush=True)
    while True:
        ruta = ultima()
        if ruta:
            ev = leer(ruta)
            for e in ev[visto:]:
                tipo = e["tipo"]
                if tipo in ("fase", "pantalla", "estado"):
                    print(f"{time.strftime('%H:%M:%S', time.localtime(e['t']))}  {tipo}: {e.get('fase') or e.get('nombre') or e.get('texto')}", flush=True)
                if tipo == "fase" and e["fase"] != fase_foto:
                    fase_foto = e["fase"]
                    time.sleep(2)   # deja pintar
                    subprocess.run([sys.executable, os.path.join(HERE, "foto_ventana.py")], capture_output=True)
            visto = len(ev)
        time.sleep(3)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "informe"
    if cmd == "abrir":
        env = {**os.environ, "LOLE_OBSERVAR": "1"}
        subprocess.Popen([sys.executable.replace("python.exe", "pythonw.exe"), os.path.join(RAIZ, "arranque.py")], cwd=RAIZ, env=env)
        print("LOL-E abierto con el modo observador. Escribe en", CARPETA)
    elif cmd == "seguir":
        seguir()
    else:
        ruta = sys.argv[2] if len(sys.argv) > 2 else ultima()
        print(informe(leer(ruta)) if ruta else informe([]))


if __name__ == "__main__":
    main()

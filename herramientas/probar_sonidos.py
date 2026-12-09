"""Genera las variantes propuestas para los avisos de partida y una página (`herramientas/salida/sonidos/escuchar.html`) para escucharlas y elegir de oído.
No cambia nada de la app ni reproduce nada: solo escribe archivos. Propuestas de un especialista de sonido (08/12/2026); cuando se elija una de cada, se pasan a `sounds.py`.

    python herramientas/probar_sonidos.py"""
import base64
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sounds

OUT = os.path.join(HERE, "salida", "sonidos")

# notas: (frecuencia en Hz, duración en s, inicio en s)
AVISOS = [
    ("Barón", "El más grave y lento.", {
        "A": [(392, .40, 0), (784, .20, 0), (277, .70, .42), (554, .45, .42), (831, .25, .42)],
        "B": [(247, .50, 0), (494, .40, 0), (740, .22, 0), (247, .60, .52), (494, .45, .52), (740, .25, .52)]}),
    ("Dragón", "Un par repetido (A) o un trino que remata arriba (B).", {
        "A": [(587, .14, 0), (880, .14, .11), (587, .14, .30), (880, .30, .41)],
        "B": [(622, .09, 0), (740, .09, .07), (622, .09, .14), (740, .09, .21), (622, .09, .28), (494, .45, .36), (988, .45, .36)]}),
    ("Larvas y Heraldo", "Compartido: cada uno sale una sola vez y el minuto dice cuál es.", {
        "A": [(392, .14, 0), (587, .14, 0), (392, .14, .19), (587, .14, .19), (523, .55, .40), (784, .55, .40)],
        "B": [(1319, .09, 0), (1047, .09, .10), (784, .09, .20), (1319, .09, .42), (1047, .09, .52), (784, .18, .62)]}),
    ("Puedes comprar", "Corto y agudo; se puede ignorar. La A es el «Cristal» de ahora.", {
        "A": [(1760, .50, 0), (2637, .35, .06)],
        "B": [(1976, .06, 0), (2637, .28, .07)]}),
    ("Objeto completado", "Golpe y acorde sostenido: suena a «hecho», no a «puedes». (Aviso nuevo, hoy no existe.)", {
        "A": [(262, .08, 0), (523, .10, 0), (784, .55, .12), (988, .55, .12), (1175, .55, .12), (1568, .40, .12)],
        "B": [(587, .09, 0), (740, .09, .09), (1175, .65, .20), (1480, .65, .20), (1760, .65, .20), (2349, .45, .20)]}),
]
DE_HOY = [("Arpegio", "lo que suena hoy en TODOS los objetivos"), ("Campana", "partida encontrada"), ("Doble tono", "el general de la selección")]


def generar(carpeta=OUT, volumen=0.7):
    """Escribe los .wav y la página; devuelve la ruta de la página."""
    os.makedirs(carpeta, exist_ok=True)

    def wav(nombre, notas):
        clave = f"prueba {nombre}"
        sounds.SOUNDS[clave] = notas
        try:
            ruta = os.path.join(carpeta, nombre.replace(" ", "_") + ".wav")
            sounds.synth_wav(ruta, clave, volumen)
        finally:
            sounds.SOUNDS.pop(clave, None)
        with open(ruta, "rb") as f:
            return base64.b64encode(f.read()).decode()

    def audio(b64):
        return f'<audio controls preload="auto" src="data:audio/wav;base64,{b64}"></audio>'

    filas = []
    for aviso, nota, variantes in AVISOS:
        bloque = "".join(f'<div class="v"><b>{letra}</b>{audio(wav(aviso + " " + letra, notas))}</div>' for letra, notas in variantes.items())
        filas.append(f"<section><h2>{aviso}</h2><p>{nota}</p>{bloque}</section>")
    hoy = "".join(f'<div class="v"><b>{n}</b>{audio(wav("actual " + n, sounds.SOUNDS[n]))}<span>{que}</span></div>' for n, que in DE_HOY)
    html = ('<!DOCTYPE html><html lang="es"><meta charset="utf-8"><title>Avisos de partida: elegir de oído</title>'
            '<style>body{font:15px system-ui,sans-serif;background:#0a1220;color:#e6e9ef;margin:24px;max-width:640px}h1{font-size:20px}h2{font-size:16px;margin:0 0 2px;color:#c8aa6e}'
            'p{margin:0 0 8px;color:#9aa7bd}section{background:#131f33;border-radius:10px;padding:14px 16px;margin:12px 0}.v{display:flex;align-items:center;gap:12px;margin:6px 0}'
            '.v b{min-width:80px}.v span{color:#9aa7bd;font-size:13px}audio{height:32px}</style>'
            '<h1>Avisos de partida: elige de oído</h1><p>Escucha fuera de partida y di una letra por aviso (por ejemplo «Barón B, Dragón A…»).</p>'
            + "".join(filas) + f'<section><h2>Para comparar: lo que suena hoy</h2>{hoy}</section></html>')
    pagina = os.path.join(carpeta, "escuchar.html")
    with open(pagina, "w", encoding="utf-8") as f:
        f.write(html)
    return pagina


if __name__ == "__main__":
    print(generar())

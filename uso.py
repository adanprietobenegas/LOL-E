"""Mapa de uso, solo en tu PC: cuánto tiempo miras cada pantalla y en qué momento (en reposo, en cola, en la selección, en partida o después).

Guarda contadores (segundos y veces) en `uso.json`, dentro de la carpeta de datos, y nada más: ni nombres, ni campeones, ni resultados. No se envía a ningún sitio:
solo sale de tu ordenador el texto que tú copies con «Copiar resumen». Se cuenta únicamente con la ventana a la vista y con el foco en ella.
"""
import os

import safeio

MOMENTOS = ("reposo", "cola", "seleccion", "partida", "despues")
ETIQUETA = {"reposo": "en reposo", "cola": "en cola", "seleccion": "en la selección", "partida": "en partida", "despues": "después de la partida"}
FASES = {"Matchmaking": "cola", "ReadyCheck": "cola", "ChampSelect": "seleccion", "GameStart": "partida", "InProgress": "partida", "Reconnect": "partida",
         "PreEndOfGame": "despues", "EndOfGame": "despues", "WaitingForStats": "despues"}
PASO_MAX = 5   # un salto de reloj mayor (ordenador dormido) no se cuenta como tiempo mirando


def momento(phase):
    """El momento del juego en el que estás, a partir de la fase del cliente."""
    return FASES.get(phase or "", "reposo")


def vacio():
    return {"v": 1, "seg": {}, "veces": {}}


def sumar(data, mom, page, secs=0.0, veces=0):
    """Suma al contador de (momento, pantalla). Puro: se prueba sin ventana."""
    if not page or mom not in MOMENTOS:
        return
    if secs:
        d = data["seg"].setdefault(page, {})
        d[mom] = d.get(mom, 0.0) + secs
    if veces:
        d = data["veces"].setdefault(page, {})
        d[mom] = d.get(mom, 0) + veces


def filas(data):
    """[(pantalla, segundos totales, veces, {momento: segundos})] de más a menos vista."""
    out = []
    for page in set(data["seg"]) | set(data["veces"]):
        por = {m: s for m, s in (data["seg"].get(page) or {}).items() if s >= 1}
        out.append((page, sum(por.values()), sum((data["veces"].get(page) or {}).values()), por))
    return sorted(out, key=lambda f: -f[1])


def tiempo(secs):
    secs = int(secs)
    if secs < 60:
        return f"{secs} s"
    if secs < 3600:
        return f"{secs // 60} min"
    return f"{secs // 3600} h {secs % 3600 // 60:02d} min"


def resumen(data, nombres=None):
    """Texto corto para copiar: una línea por pantalla con su tiempo, sus aperturas y dónde se ve más. Sin nada personal."""
    nombres = nombres or {}
    lineas = ["Uso de LOL-E (contadores locales, sin datos personales)"]
    for page, total, veces, por in filas(data):
        if total < 1 and not veces:
            continue
        donde = ", ".join(f"{ETIQUETA[m]} {round(100 * s / total)} %" for m, s in sorted(por.items(), key=lambda x: -x[1])[:3]) if total else ""
        lineas.append(f"- {nombres.get(page, page)}: {tiempo(total)}, {veces} veces" + (f" ({donde})" if donde else ""))
    if len(lineas) == 1:
        lineas.append("Todavía no hay datos.")
    return "\n".join(lineas)


def _sumar_en(dest, src):
    """Suma en `dest` todos los números de `src` (mismas claves anidadas)."""
    for k, v in (src or {}).items():
        if isinstance(v, dict):
            if not isinstance(dest.get(k), dict):
                dest[k] = {}
            _sumar_en(dest[k], v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            dest[k] = (dest.get(k) if isinstance(dest.get(k), (int, float)) else 0) + v


class Uso:
    """Cuenta el tiempo por pantalla y momento. Se llama a `tick` cada segundo desde la ventana principal; guarda cada minuto y al cerrar."""

    def __init__(self, path, activo=lambda: True):
        self.path, self.activo = path, activo
        self.data, st = safeio.read(path, vacio())
        self.protegido = st == "unreadable"   # no se pudo leer ahora: no se guarda encima hasta poder leerlo (se cuenta en memoria y se suma después)
        if not isinstance(self.data.get("seg"), dict) or not isinstance(self.data.get("veces"), dict):
            self.data = vacio()
        self.ultimo, self.page, self.sucio, self.guardado = None, None, False, 0.0

    def tick(self, now, page, phase, visible):
        """`visible`: la ventana se ve y tiene el foco. Cuenta el tiempo desde la última llamada a la pantalla en la que estabas."""
        mom = momento(phase)
        if not self.activo():
            self.ultimo = None
            return
        if self.ultimo is not None and visible and self.page:
            dt = now - self.ultimo
            if 0 < dt <= PASO_MAX:
                sumar(self.data, mom, self.page, secs=dt)
                self.sucio = True
        if visible and page != self.page and page:
            sumar(self.data, mom, page, veces=1)
            self.sucio = True
        self.page, self.ultimo = page, now
        if self.sucio and now - self.guardado >= 60:
            self.guardar(now)

    def guardar(self, now=0.0):
        try:
            if self.protegido:
                saved, st = safeio.read(self.path, vacio())
                if st == "unreadable":
                    return
                _sumar_en(saved, self.data)   # ya se puede leer: lo contado hasta ahora se suma a lo que había
                self.data, self.protegido = saved, False
            safeio.write(self.path, self.data)
            self.sucio, self.guardado = False, now
        except Exception:
            pass

    def borrar(self):
        self.data = vacio()
        self.guardar()
        try:
            os.remove(self.path)
        except OSError:
            pass

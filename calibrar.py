"""Calibrador de los pesos con TUS selecciones (registro local `rec_log.json`, ver reclog.py).

Pregunta que responde: ¿qué factores de la puntuación (maestría, tus victorias, meta, rol, equipo, rival, sinergia) se asocian con que ganes? Ajusta una
regresión logística «victoria ~ puntos totales + desviaciones por factor» con un castigo (ridge) a las desviaciones: sin muestra suficiente todo se queda en 1,0
(los pesos actuales); con ella, cada factor sale con un multiplicador sugerido (>1: el factor merece más peso; <1: menos).

Es SOLO UNA HERRAMIENTA DE LECTURA: no cambia ningún peso de la aplicación. Úsala desde una terminal: `python calibrar.py` (o con la ruta de la carpeta de datos).
Con menos de MIN_N selecciones resueltas no da multiplicadores y lo dice. Es una ASOCIACIÓN, no una causa: solo ves lo que elegiste, no lo que habría pasado con otro campeón, y el rol, el rival, tu forma y el MMR no están controlados. Si cambiaste de preajuste o
de estilo a mitad del registro, las filas no son comparables (los puntos se guardaron con los pesos de cada momento). Además, eliges tú, no se sortea; los campeones que más eliges suelen tener ya buena
puntuación, así que hay poca variación y los multiplicadores son orientativos incluso con muestra grande.
Python puro (sin numpy) para que funcione en cualquier instalación."""
import math
import os
import sys

FACTORS = ("mastery", "winrate", "role", "comp", "counter", "synergy", "meta")
MIN_N = 300          # con menos selecciones resueltas no se sugiere ningún cambio
LAMBDA = 8.0         # castigo ridge a las desviaciones por factor (en variables estandarizadas)
CLAMP = (0.25, 4.0)  # multiplicador mínimo y máximo que se sugiere


def rows(data):
    """[(x: {factor: puntos}, y: 0/1)] de las selecciones resueltas con desglose."""
    out = []
    for e in data or []:
        if "w" not in e:
            continue
        parts = e.get("parts") or {}
        if not parts:
            continue
        out.append(({k: float(parts.get(k, 0.0)) for k in FACTORS}, 1 if e["w"] else 0))
    return out


def _solve(a, b):
    """Resuelve a·x = b por eliminación gaussiana con pivote; None si es singular."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def _inverse(a):
    """Inverso de una matriz pequeña (resolviendo contra la identidad); None si es singular."""
    n = len(a)
    cols = []
    for j in range(n):
        x = _solve(a, [1.0 if i == j else 0.0 for i in range(n)])
        if x is None:
            return None
        cols.append(x)
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def _total_signal(z, ys, iters=30):
    """Regresión logística de una sola variable (el total estandarizado): (coeficiente, error estándar). Se hace aparte porque dentro del modelo conjunto el total es la
    suma de los factores (colineal) y su error estándar no significa nada."""
    b0 = b1 = 0.0
    for _ in range(iters):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for zi, yi in zip(z, ys):
            p = _sigmoid(b0 + b1 * zi)
            w = max(p * (1 - p), 1e-6)
            g0 += yi - p
            g1 += (yi - p) * zi
            h00 += w
            h01 += w * zi
            h11 += w * zi * zi
        det = h00 * h11 - h01 * h01
        if abs(det) < 1e-12:
            return 0.0, float("inf")
        d0, d1 = (h11 * g0 - h01 * g1) / det, (h00 * g1 - h01 * g0) / det
        b0, b1 = b0 + d0, b1 + d1
        if abs(d0) + abs(d1) < 1e-9:
            break
    return b1, math.sqrt(max(h00 / det, 0.0)) if det > 0 else float("inf")


def fit(data, lam=LAMBDA, iters=40):
    """Ajusta el modelo. Devuelve {n, wins, base, beta, mult: {factor: multiplicador}, ok} o {n, ok: False, why} si no hay muestra."""
    r = rows(data)
    n, wins = len(r), sum(y for _x, y in r)
    if n < MIN_N:
        return {"n": n, "wins": wins, "ok": False, "why": f"Hay {n} selecciones con resultado y desglose; hacen falta al menos {MIN_N} para sugerir cambios."}
    if wins in (0, n):
        return {"n": n, "wins": wins, "ok": False, "why": "Todas las partidas tienen el mismo resultado: no se puede ajustar nada."}
    tot = [sum(x.values()) for x, _y in r]
    mu_t = sum(tot) / n
    sd_t = math.sqrt(sum((t - mu_t) ** 2 for t in tot) / n)
    if sd_t < 1e-6:
        return {"n": n, "wins": wins, "ok": False, "why": "La puntuación de lo que elegiste casi no varía: no hay con qué calibrar."}
    # variables: intercepto, total estandarizado (sin castigo) y cada factor estandarizado (con castigo): la desviación respecto a «todo pesa igual»
    stats = {}
    for f in FACTORS:
        vals = [x[f] for x, _y in r]
        mu = sum(vals) / n
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / n)
        stats[f] = (mu, sd)
    use = [f for f in FACTORS if stats[f][1] > 1e-6]
    names = ["_c", "_t"] + use
    X = []
    for (x, _y), t in zip(r, tot):
        X.append([1.0, (t - mu_t) / sd_t] + [(x[f] - stats[f][0]) / stats[f][1] for f in use])
    ys = [y for _x, y in r]
    k = len(names)
    beta = [0.0] * k
    pen = [0.0, 0.0] + [lam] * len(use)
    for _ in range(iters):
        g = [0.0] * k
        h = [[0.0] * k for _ in range(k)]
        for xi, yi in zip(X, ys):
            p = _sigmoid(sum(b * v for b, v in zip(beta, xi)))
            w = max(p * (1 - p), 1e-6)
            for i in range(k):
                g[i] += (yi - p) * xi[i]
                for j in range(k):
                    h[i][j] += w * xi[i] * xi[j]
        for i in range(k):
            g[i] -= pen[i] * beta[i]
            h[i][i] += pen[i] + 1e-9
        step = _solve(h, g)
        if step is None:
            return {"n": n, "wins": wins, "ok": False, "why": "Los datos no permiten un ajuste estable."}
        beta = [b + s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < 1e-8:
            break
    b_t = beta[1]
    cov = _inverse(h)   # covarianza aproximada (a posteriori, con el castigo) de los coeficientes del modelo conjunto
    se = {name: math.sqrt(max(cov[i][i], 0.0)) if cov else float("inf") for i, name in enumerate(names)}
    b_simple, se_simple = _total_signal([x[1] for x in X], ys)
    informative = b_simple > 2 * se_simple and b_simple > 0.05 and b_t > 0   # el total tiene que predecir con claridad (más de 2 errores estándar) y con un efecto mínimo
    mult = {f: 1.0 for f in FACTORS}
    signal = {f: False for f in FACTORS}
    if informative:
        for f, d in zip(use, beta[2:]):
            signal[f] = abs(d) > 2 * se[f]   # solo cuentan los factores cuya desviación se distingue del ruido
            if not signal[f]:
                continue
            # desviación por punto del factor = d/sd_f; efecto base por punto del total = b_t/sd_t → multiplicador = 1 + (d/sd_f)/(b_t/sd_t)
            m = 1 + (d / stats[f][1]) / (b_t / sd_t)
            mult[f] = max(CLAMP[0], min(CLAMP[1], m))
    return {"n": n, "wins": wins, "base": round(100 * wins / n), "beta": b_t / sd_t, "mult": mult, "ok": True,
            "informative": informative, "used": use, "signal": signal}


def report(res):
    """El resultado en texto para una terminal."""
    if not res["ok"]:
        return res["why"]
    lines = [f"{res['n']} selecciones con resultado ({res['base']} % de victorias)."]
    if not res["informative"]:
        lines.append("La puntuación total no se distingue del ruido como predictor de tus victorias en este registro: no se sugiere ningún cambio.")
        return "\n".join(lines)
    lines.append("Multiplicador sugerido de cada peso (1,0 = dejarlo como está):")
    for f in FACTORS:
        m = res["mult"][f]
        nota = "  (sin variación en tus elecciones)" if f not in res["used"] else "" if res["signal"][f] else "  (sin señal: indistinguible de 1,0)"
        lines.append(f"  {f:<8} {m:4.2f}{nota}")
    lines.append("Asociación, no causa: solo ves tu elección, no lo que habría pasado con otra, y cambiar de preajuste o de estilo en medio del registro mezcla escalas. No se ha cambiado ningún peso.")
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cache = argv[0] if argv else os.path.join(os.environ.get("LOCALAPPDATA", "."), "LOL-E", "cache")
    import reclog
    print(report(fit(reclog.load(cache))))


if __name__ == "__main__":
    main()

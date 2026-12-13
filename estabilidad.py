"""Que la lista de recomendados no baile entre una lectura de la selección y la siguiente."""


def estabilizar(r, previo, tol=0.02):
    """Devuelve los ids de los candidatos en el orden que se enseña: el de puntuación, salvo que dos seguidos se lleven menos de `tol` (fracción de la
    escala del porcentaje): esos conservan el orden de la lectura anterior (`previo`), para que no se cambien de sitio a cada gesto de otros.
    No toca `r` (la calibración sigue viendo el orden exacto por puntuación). Con la cadena de empates, ninguno sube más de `tol` sobre su vecino."""
    cands = list(r.get("cands") or [])
    eps = tol * (r.get("pct_scale") or 0)
    if previo and eps > 0 and len(cands) > 1:
        pos = {c: i for i, c in enumerate(previo)}
        for _ in range(len(cands)):
            cambio = False
            for i in range(len(cands) - 1):
                a, b = cands[i], cands[i + 1]
                if a["cid"] in pos and b["cid"] in pos and pos[b["cid"]] < pos[a["cid"]] and a["score"] - b["score"] < eps:
                    cands[i], cands[i + 1] = b, a
                    cambio = True
            if not cambio:
                break
    return [c["cid"] for c in cands]

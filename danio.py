"""Qué daño hace de verdad cada campeón: físico, mágico o mezclado.

Meraki solo dice la estadística adaptativa (a Kayle la daba como «físico», con casi tres cuartos de su daño mágico). El daño medio por partida está en la
página de cada campeón de Lolalytics; herramientas/generar_danio.py lo guarda en assets/danio.json, con el parche y la fecha. De un campeón que no esté
(recién salido) vale lo de Meraki."""
import json
import os
import re
import sys

MARGEN = 0.2   # (físico − mágico) / (físico + mágico): por encima, físico; por debajo de −0,2, mágico; en medio, mezclado (el mismo margen que usa el asesor)
_cache = {}


def _path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "assets", "danio.json")


def load():
    """El archivo completo ({patch, verificado, champs: {id: [físico, mágico, verdadero]}}); vacío si falta o está roto."""
    if "d" not in _cache:
        try:
            with open(_path(), encoding="utf-8") as f:
                _cache["d"] = json.load(f)
        except (OSError, ValueError):
            _cache["d"] = {"patch": "", "verificado": "", "champs": {}}
    return _cache["d"]


def tipo(fisico, magico):
    """«PHYSICAL_DAMAGE», «MAGIC_DAMAGE» o «MIXED_DAMAGE» (los nombres de Meraki); «» sin daño que repartir."""
    total = fisico + magico
    if total <= 0:
        return ""
    lado = (fisico - magico) / total
    return "PHYSICAL_DAMAGE" if lado > MARGEN else "MAGIC_DAMAGE" if lado < -MARGEN else "MIXED_DAMAGE"


def aplicar(champs):
    """Corrige el tipo de daño de cada campeón con lo medido."""
    medido = load().get("champs") or {}
    for cid, c in champs.items():
        v = medido.get(str(cid))
        t = tipo(v[0], v[1]) if v else ""
        if t:
            c["dmg"] = t


def parse(html):
    """[físico, mágico, verdadero] de la página de un campeón en Lolalytics, o None si no vienen los tres (así un cambio de formato no guarda cifras falsas)."""
    h = re.sub(r"<script.*?</script>|<!--.*?-->", "", html, flags=re.S)
    plano = re.sub(r"\|+", "|", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", h)))
    out = []
    for clase in ("Physical", "Magic", "True"):
        m = re.search(clase + r" Damage:\s*\|\s*([\d,]+)", plano)
        if not m:
            return None
        out.append(int(m.group(1).replace(",", "")))
    return out if sum(out) > 1000 else None

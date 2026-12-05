"""El texto del globo de un objeto, igual en todas las pantallas: nombre y oro, sus estadísticas y qué hacen sus pasivas y activas (resumido).

Antes cada pantalla armaba el suyo: unas enseñaban solo el nombre, otras una frase corta que faltaba en la mitad de los objetos y otras el texto entero.
"""


def tier3(items, iid):
    """Botas de nivel 3 a las que mejoran unas de nivel 2 (Data Dragon), o None."""
    for nxt in (items.get(iid) or {}).get("into", []):
        if "Boots" in (items.get(nxt) or {}).get("t", []):
            return nxt
    return None


def tip(items, iid):
    """Globo de un objeto: «Nombre · 3.000 de oro», una línea con sus estadísticas, una línea por cada pasiva o activa y, si procede, una nota de botas, jungla o apoyo."""
    info = items.get(iid)
    if not info:
        return ""
    t = info.get("t", [])
    out = [f"{info['n']}  ·  {info['g']} de oro"]
    stats, efectos = info.get("s"), info.get("p")
    if stats:
        out.append("  ·  ".join(stats))
    if efectos:
        out += [(f"{n}: " if n else "") + b for n, b in efectos]
    elif not stats and info.get("d"):   # datos guardados antes de este formato (sin conexión): lo único que había
        out.append(info["d"])
    if "Boots" in t and (info.get("depth") or 2) <= 2:
        n3 = tier3(items, iid)
        out.append("Botas de nivel 2" + (f": mejoran a {items[n3]['n']} ({items[n3]['g']} de oro)" if n3 else ""))
    elif "Jungle" in t and "Consumable" not in t and info.get("depth") is None:
        out.append("Objeto de jungla: evoluciona al completar su misión")
    elif "GoldPer" in t and "Lane" in t:
        out.append("Objeto de apoyo: evoluciona al completar su misión")
    return "\n".join(out)

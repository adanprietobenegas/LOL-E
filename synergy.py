"""Sinergias entre campeones: reglas de composición + tu historial jugando con cada pareja."""


def _a(c, k, d=2):
    return (c.get("attr") or {}).get(k, d)


def _support_kind(c):
    if "Tank" in c["tags"] or _a(c, "control") >= 3:
        return "inicia"
    if _a(c, "utility") >= 2 and _a(c, "control") <= 2:
        return "protege"
    return "otro"


def pair(champs, a, b, lean, role="", b_role=""):
    """Reglas entre un campeón candidato (a) y un aliado (b). Devuelve [(puntos, texto)]. `b_role`: la línea que le ha tocado al aliado (si se sabe, manda sobre
    las posiciones en que PUEDE jugar: Zyra en central no es apoyo)."""
    ca, cb = champs[a], champs[b]
    ta, tb = set(ca["tags"]), set(cb["tags"])
    pa, pb = set(ca.get("pos", [])), set(cb.get("pos", []))
    nb = cb["name"]
    out = []
    adc_a, sup_a = "BOTTOM" in pa and "Marksman" in ta, "SUPPORT" in pa
    adc_b, sup_b = "BOTTOM" in pb and "Marksman" in tb, "SUPPORT" in pb
    if b_role:
        adc_b, sup_b = b_role == "BOTTOM" and "Marksman" in tb, b_role in ("SUPPORT", "UTILITY")
    if adc_a and sup_b and role in ("", "BOTTOM"):
        k = _support_kind(cb)
        out.append({"inicia": (0.6, f"{nb} inicia el combate y tú rematas"),
                    "protege": (0.6, f"{nb} te protege y te potencia"),
                    "otro": (0.2, f"Formáis dúo de línea con {nb}")}[k])
    if sup_a and adc_b and role in ("", "SUPPORT"):
        k = _support_kind(ca)
        out.append({"inicia": (0.6, f"Inicias el combate para {nb}"),
                    "protege": (0.6, f"Proteges y potencias a {nb}"),
                    "otro": (0.2, f"Formáis dúo de línea con {nb}")}[k])
    front_a = "Tank" in ta or _a(ca, "toughness") >= 3
    front_b = "Tank" in tb or _a(cb, "toughness") >= 3
    # el apoyo (el que lo juega de apoyo) no es el «carry» de nadie, y un campeón de poco daño tampoco: Lulu o Soraka no necesitan que Garen les abra el combate
    # sin línea asignada solo cuenta como apoyo quien SOLO juega de apoyo (Lux, Zyra o Seraphine también van de central)
    sup_a_juega = sup_a and (role == "SUPPORT" or (role == "" and pa <= {"SUPPORT"}))
    sup_b_juega = sup_b if b_role else (sup_b and pb <= {"SUPPORT"})
    daño_a, daño_b = _a(ca, "damage") >= 2 and not sup_a_juega, _a(cb, "damage") >= 2 and not sup_b_juega
    carry_a = ("Marksman" in ta or "Mage" in ta) and daño_a
    carry_b = ("Marksman" in tb or "Mage" in tb) and daño_b
    if front_a and carry_b and not sup_a:
        out.append((0.35, f"Haces de primera línea para {nb}"))
    if front_b and carry_a and not sup_b:
        out.append((0.35, f"{nb} abre el combate para ti"))
    if "Assassin" in ta and _a(cb, "control") >= 3:
        out.append((0.3, f"El control de {nb} prepara tu entrada"))
    if "Assassin" in tb and _a(ca, "control") >= 3:
        out.append((0.3, f"Tu control prepara la entrada de {nb}"))
    la, lb = lean(ca), lean(cb)
    carries = (carry_a or ("Assassin" in ta or "Fighter" in ta) and daño_a) and (carry_b or ("Assassin" in tb or "Fighter" in tb) and daño_b)
    if carries and la * lb < -0.25 and abs(la) > .5 and abs(lb) > .5:
        out.append((0.25, f"Daño complementario con {nb} (físico y mágico)"))
    elif carries and la * lb > 0.6:
        out.append((-0.2, f"Hacéis el mismo tipo de daño que {nb}"))
    if "Tank" in ta and "Tank" in tb and _a(ca, "damage") <= 2 and _a(cb, "damage") <= 2 and not sup_a_juega and not sup_b_juega:   # dos tanques de línea; un apoyo tanque no resta
        out.append((-0.3, f"Poco daño entre ambos con {nb}"))
    return out


def synergy_for(champs, cid, allies, pairs, lean, role="", min_pair=2, ally_roles=None):
    """Sinergia de un candidato con los aliados ya elegidos.
    Devuelve {'score': -1..1, 'items': [{ally, score, text, record}], 'why': [texto corto]}."""
    items, front = [], 0.0
    for al in allies:
        if al not in champs or al == cid:
            continue
        ps = pair(champs, cid, al, lean, role, (ally_roles or {}).get(al, ""))
        s = sum(p for p, _ in ps)
        for p, txt in ps:   # la primera línea es UNA necesidad: con cuatro carries aliados no suma cuatro veces (tope de dos)
            if txt.startswith("Haces de primera línea"):
                s -= max(0.0, front + p - 0.7) - max(0.0, front - 0.7)
                front += p
        g, w = pairs.get((cid, al), (0, 0))
        if g >= min_pair:  # lo que ya has vivido jugando con esta pareja
            s += ((w + 1) / (g + 2) - 0.5) * 1.2
        pos = [p for p in ps if p[0] > 0]
        best = (max(pos, key=lambda x: x[0]) if pos else max(ps, key=lambda x: abs(x[0])))[1] if ps else ""   # el motivo es una regla que suma (si la hay)
        if not pos and g >= min_pair and (w + 1) / (g + 2) > 0.5:
            best = f"Os ha ido bien juntos ({w}/{g})"   # solo hay reglas negativas: lo que suma es vuestro historial
        items.append({"ally": al, "score": s, "text": best, "record": (g, w) if g else None})
    total = max(-1.0, min(1.0, sum(i["score"] for i in items) / 1.5)) if items else 0.0
    why = [i["text"] for i in sorted(items, key=lambda i: -i["score"]) if i["score"] >= 0.5 and i["text"]][:1]
    return {"score": total, "items": items, "why": why}

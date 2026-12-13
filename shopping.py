"""«Puedes comprar…»: con tu oro y lo que ya llevas, cuál es el siguiente objeto de tu build y cuánto te falta (teniendo en cuenta los
componentes que ya tienes). Sin red ni ventana: solo cuentas con el catálogo de objetos de Data Dragon (`items.load`).

El catálogo es {id: {"g": coste total, "t": etiquetas, "from": [componentes, con repetición]}}. El precio de montar un objeto con sus
componentes es su coste total menos lo que cuestan los componentes; lo que ya llevas de esa receta se resta una sola vez por unidad.
"""


# Objetos que NO se compran: aparecen cuando el que ya llevas se transforma (acumulando cargas o por la misión). Data Dragon no les da receta, así que sin esto
# la app proponía «comprar» Muramana teniendo Manamune (y, al revés, comprar Manamune teniendo ya Muramana). base -> forma evolucionada
EVOLVES = {3004: 3042,    # Manamune -> Muramana
           3003: 3040,    # Bastón del arcángel -> Abrazo del serafín
           3119: 3121,    # Llegada del invierno -> El gran invierno
           2526: 2530,    # Diadema susurrante -> Diadema melodiosa
           3865: 3866, 3866: 3867}   # Atlas mundial -> Brújula rúnica -> Botín universal (misión del apoyo)
_BASE = {v: k for k, v in EVOLVES.items()}


def base(iid):
    """La forma comprable de un objeto: Muramana -> Manamune, Abrazo del serafín -> Bastón del arcángel…; los demás, ellos mismos."""
    while iid in _BASE:
        iid = _BASE[iid]
    return iid


def norm(iid, items):
    """`base` más las variantes de modo (Arena, Enjambre, ARAM Caos…: mismo objeto con el id prefijado, p. ej. 323003 = 3003 con otro precio): si el id con prefijo
    no es el comprable, se usa el del mismo nombre sin prefijo. Un id que no está en el catálogo se deja tal cual."""
    it = (items or {}).get(iid)
    if it and iid >= 10000:
        b = iid % 10000
        if b in items and items[b].get("n") == it.get("n"):
            iid = b
    return base(iid)


def is_quest(iid, items):
    """Objetos de la misión del apoyo y de la jungla (400 de oro nominales, se mejoran con oro de misión, no en la tienda)."""
    t = (items.get(iid) or {}).get("t") or []
    return "Lane" in t and "GoldPer" in t


# El juego solo deja llevar UNO de cada uno de estos grupos (Data Dragon no lo dice: wiki oficial, página «Item group», revisada el parche 26.12).
EXCLUSIVE = (
    (4632, 3102, 3814),                       # anulación
    (4630, 4010, 8010, 3137, 3302, 3135),     # penetración mágica
    (3803, 6657),                             # eternidad
    (3035, 3071, 3036, 3033, 6694, 3302),     # penetración de armadura
    (3077, 6698, 3074, 6631, 3748),           # hidras
    (6660, 3068, 6664),                       # inmolación
    (3003, 3155, 6673, 3156, 2525, 3040, 3053),   # salvavidas
    (3003, 3004, 3070, 2526, 3119),           # lágrima
    (3139, 3140),                             # fajín de mercurio
    (3057, 2510, 3508, 6662, 3100, 3078),     # hoja encantada
    (2420, 2421, 3157),                       # estasis
)


def build_kind(items, ids):
    """Qué tipo de build es: «AP», «AD», «Tanque» o «Mixta», según las etiquetas de sus objetos (sin botas ni consumibles). None si no se sabe."""
    ap = ad = tank = 0
    for i in ids:
        t = (items.get(i) or {}).get("t") or []
        if "Boots" in t or "Consumable" in t:
            continue
        ap += "SpellDamage" in t
        ad += "Damage" in t or "CriticalStrike" in t or "AttackSpeed" in t
        tank += ("Armor" in t or "SpellBlock" in t) and "SpellDamage" not in t and "Damage" not in t
    total = ap + ad + tank
    if not total:
        return None
    for name, v in (("AP", ap), ("AD", ad), ("Tanque", tank)):
        if v / total >= 0.6:
            return name
    return "Mixta"


def blocked_by(iid, items, inventory):
    """El objeto que llevas y que impide comprar `iid` (mismo grupo exclusivo y no es una pieza de su receta), o 0."""
    tree = recipe_tree(iid, items)
    for have in inventory:
        have = norm(have, items)
        if have != iid and have not in tree and any(iid in g and have in g for g in EXCLUSIVE):
            return have
    return 0


def recipe_tree(iid, items, _seen=None):
    """Todos los objetos que forman `iid` (componentes y sub-componentes), sin él mismo."""
    out = set()
    for c in (items.get(iid) or {}).get("from") or []:
        if c not in out:
            out.add(c)
            out |= recipe_tree(c, items)
    return out


def remaining_cost(iid, items, inventory):
    """Oro que te falta para tener `iid` con lo que ya llevas. `inventory`: lista de ids (con repetición). Cada unidad que llevas cubre una
    sola vez su parte de la receta. Si `iid` no está en el catálogo devuelve None: no se inventa un precio."""
    if iid not in items:
        return None
    inv = {}
    for i in inventory:
        inv[i] = inv.get(i, 0) + 1

    def need(i):
        if inv.get(i, 0) > 0:
            inv[i] -= 1
            return 0
        it = items.get(i) or {}
        comps = it.get("from") or []
        total = int(it.get("g") or 0)
        if not comps:
            return total
        combinar = max(0, total - sum(int((items.get(c) or {}).get("g") or 0) for c in comps))
        return combinar + sum(need(c) for c in comps)
    return need(iid)


def base_boots(iid, items):
    """Las botas que de verdad se compran en la tienda. Si `iid` es una mejora (nivel 3 o más: se consigue con la misión, no se compra), las de nivel 2 de las
    que viene; en cualquier otro caso, el propio objeto. La web de builds a veces lista la mejora donde el jugador solo puede comprar las normales."""
    cur = iid
    for _ in range(4):
        info = items.get(cur) or {}
        if "Boots" not in (info.get("t") or []) or (info.get("depth") or 0) <= 2:
            return cur
        parent = next((p for p in info.get("from") or [] if "Boots" in ((items.get(p) or {}).get("t") or [])), None)
        if parent is None:
            return cur
        cur = parent
    return cur


VETO = {3041}      # Mejai: la web lo da con porcentajes absurdos (se compra al ir ganando de sobra); nunca se propone como opción de un hueco
MIN_OPCION = 100   # partidas mínimas de una opción de hueco para fiarse de su porcentaje (si todas están por debajo, se usan igualmente)
EQUIV_WR, EQUIV_PARTIDAS = 1.5, 0.25   # «equivalente» a la mejor del hueco: a menos de 1,5 puntos de victorias y con al menos un 25 % de las partidas de la más jugada


def slot_options(items_build, stats, k, is_boots, is_skip):
    """Las opciones de un hueco (i4, i5, i6) por orden de la web, sin calzado, sin misión, sin los vetados ni los de muestra mínima, y cuáles de ellas son
    «equivalentes» a la mejor ([(id, victorias, partidas)]; vacío si no hay porcentajes)."""
    ids = [i for i in (items_build.get(k) or []) if not is_boots(i) and not is_skip(i)]
    info = {o["id"]: o for o in (stats or {}).get(k) or [] if isinstance(o, dict) and "id" in o}
    sanos = [i for i in ids if i not in VETO and (i not in info or info[i].get("games", 0) >= MIN_OPCION)]
    opts = sanos or [i for i in ids if i not in VETO] or ids
    rows = [(i, info[i].get("wr", 0.0), info[i].get("games", 0)) for i in opts if i in info]
    eq = []
    if rows:
        best = rows[0]
        top = max(r[2] for r in rows)
        eq = [r for r in rows if best[1] - r[1] <= EQUIV_WR and r[2] >= top * EQUIV_PARTIDAS]
    return opts, eq


def build_order(items_build, is_boots, is_skip=lambda i: False, base=lambda i: i, stats=None):
    """Orden en el que se compra la build de la web (ver `build_plan`, que además devuelve los huecos)."""
    return build_plan(items_build, is_boots, is_skip, base, stats)[0]


def build_plan(items_build, is_boots, is_skip=lambda i: False, base=lambda i: i, stats=None):
    """(orden, huecos). Orden: primer principal, botas, resto de principales y la primera opción libre de cada hueco siguiente. Huecos: [{"slot", "first",
    "opts", "eq"}], uno por cada objeto de esos huecos: cualquiera de `opts` que llegues a tener da el hueco por cubierto, y `eq` son las equivalentes a `first`.
    `items_build`: el diccionario «items» de builds.py ({start, core, i4, i5, i6}); `stats`, el «stats» (porcentajes por opción); `is_boots(id)` dice si es calzado;
    `is_skip(id)` lo que no se compra en la tienda (la mejora del objeto de misión del apoyo, que la web pone la primera del núcleo y dejaba las botas como
    objetivo desde el minuto 0)."""
    core = [i for i in (items_build.get("core") or []) if not is_boots(i) and not is_skip(i)]
    boots = next((base(i) for k in ("core", "i4", "i5", "i6") for i in (items_build.get(k) or []) if is_boots(i)), None)   # siempre las que se compran (`base`)
    later, slots = [], []
    for k in ("i4", "i5", "i6"):
        opts, eq = slot_options(items_build, stats, k, is_boots, is_skip)
        first = next((i for i in opts if i not in core and i not in later), None)   # si la mejor ya está en otro hueco, la siguiente (antes el hueco se perdía)
        if not first:   # las de muestra pequeña que se habían descartado valen antes que dejar el hueco vacío
            first = next((i for i in items_build.get(k) or [] if i not in VETO and not is_boots(i) and not is_skip(i) and i not in core and i not in later), None)
            if first:
                opts = opts + [first]
        if first:
            later.append(first)
            slots.append({"slot": k, "first": first, "opts": opts, "eq": eq})
    web = [base(i) if is_boots(i) else i for i in (items_build.get("core") or []) if not is_skip(i)]
    if boots and boots in web:   # la web puso las botas en el núcleo: se respeta su sitio (antes iban siempre segundas)
        seq = web + later
    else:
        seq = core[:1] + ([boots] if boots else []) + core[1:] + later
    return list(dict.fromkeys(seq)), slots


MIN_PIEZA = 500   # una pieza suelta de la receta solo se propone comprarla ya si cuesta (lo que te falta de ella) al menos esto: no se avisa por una daga de 300
FOLLOW = 700   # oro invertido en componentes de otro objeto a partir del cual se entiende que vas a por él (un componente suelto y barato no lo dice)


# Primeras piezas que se compran para tenerlas ya y se dejan «a medias» (cortar curaciones, una defensa puntual): llevarlas no significa que ahora vayas
# a por el objeto entero, así que no cambian la sugerencia; se recuerdan aparte.
PARKED = {3076,   # Chaleco de zarzas
          3123,   # Llamada del verdugo
          3916,   # Orbe del olvido
          3140,   # Fajín de mercurio
          3155,   # Sorbemaleficios
          2420}   # Brazalete de la buscadora


COMPLETO = 2200   # oro a partir del cual un objeto que llevas cuenta como «terminado» (ocupa un hueco de la build)


def covered(order, slots, inv, items, palette=()):
    """Objetos del orden que se dan por cubiertos aunque no los lleves, porque ya tienes terminado otro en su lugar (una build parecida):
    un objeto terminado que es una opción de un hueco (i4, i5, i6) cubre ese hueco; si no es de ninguna, y es de los habituales con tu campeón (`palette`),
    ocupa el primer objeto del núcleo que te falta; si no (algo situacional), el último hueco libre."""
    if not slots:
        return set()
    firsts = {s["first"] for s in slots}
    ordenados = {norm(i, items) for i in order}   # lo que llevas está en su forma comprable (`norm`): se compara igual con lo de la web
    core_left = [i for i in order if i not in firsts and i in items and "Boots" not in items[i].get("t", []) and i not in inv and not is_quest(i, items)]
    free = [s for s in slots if s["first"] not in inv]
    cubiertos = set()
    sobrantes = []
    for it in dict.fromkeys(inv):
        info = items.get(it) or {}
        if it in ordenados or int(info.get("g") or 0) < COMPLETO or "Boots" in info.get("t", []) or "Consumable" in info.get("t", []) or is_quest(it, items):
            continue
        slot = next((s for s in free if it in {norm(o, items) for o in s["opts"]}), None)
        if slot:
            free.remove(slot)
            cubiertos.add(slot["first"])
        else:
            sobrantes.append(it)
    for it in sobrantes:
        if it in palette and core_left:
            cubiertos.add(core_left.pop(0))
        elif free:
            cubiertos.add(free.pop()["first"])
        elif core_left:
            cubiertos.add(core_left.pop(0))
    return cubiertos


def next_purchase(order, inventory, gold, items, skip=(), pin=0, options=(), slots=(), palette=()):
    """Tu siguiente compra: normalmente el primer objeto de `order` que todavía no tienes (ni has mejorado a otro que lo contiene). Pero manda lo que
    haces: `pin` es el que has elegido a mano; `skip`, los que has saltado; y si del primero no llevas nada y sí componentes caros de otro (de la
    build o de `options`, las alternativas que se compran con tu campeón), se sigue ese.
    Una pieza de `PARKED` sola no hace seguir su objeto (hace falta haber seguido con otra de sus piezas).
    Devuelve {id, remaining, affordable, missing, partial, why, upcoming, parked} o None si no hay nada que proponer (build vacía, todo comprado o saltado, o
    precios desconocidos). `partial`: piezas sueltas de esa receta que ya llevas; `why`: "" (el orden), "pin" o "follow"; `upcoming`: los siguientes;
    `parked`: [(objeto entero, oro que te falta)] de las piezas que tienes aparcadas."""
    inv = [norm(i, items) for i in inventory if i]   # lo que llevas, en su forma comprable (Muramana cuenta como Manamune)
    in_stock = set(inv)
    cubiertos = covered(order, slots, in_stock, items, palette)
    # con unas botas de segundo nivel o más ya puestas, no se propone otro par (la build puede traer unas distintas de las que elegiste)
    boots_made = any("Boots" in (items.get(j) or {}).get("t", []) and (items.get(j) or {}).get("depth") not in (None, 1) for j in in_stock)

    def open_(ids):
        for iid in ids:
            iid = norm(iid, items)
            if iid not in items or iid in in_stock or iid in cubiertos or is_quest(iid, items):
                continue
            if boots_made and "Boots" in items[iid].get("t", []):
                continue
            if any(iid in recipe_tree(j, items) for j in in_stock):   # ya llevas uno mejor hecho con él
                continue
            if blocked_by(iid, items, in_stock):   # el juego no deja tener los dos
                continue
            if remaining_cost(iid, items, inv) is not None:
                yield iid

    skip = {norm(i, items) for i in skip}
    pending = [i for i in dict.fromkeys(open_(order)) if i not in skip]
    pinned = next(open_([pin]), 0) if pin else 0
    planned = {norm(i, items) for i in order}
    loose = [i for i in inv if i not in planned]   # un objeto de la build ya terminado no cuenta como «vas a por» el que lo contiene
    invested = lambda i: int(items[i].get("g") or 0) - remaining_cost(i, items, loose)
    target, why = (pinned, "pin") if pinned else (pending[0] if pending else 0, "")
    if not pinned and (not target or invested(target) <= 0 or "Boots" in items[target].get("t", [])):   # las botas básicas (300) no atan: con más oro en otro objeto se sigue ese
        others = [i for i in dict.fromkeys(pending + list(open_(options))) if i not in skip and i != target]
        going = lambda i: invested(i) >= FOLLOW and int(items[i].get("g") or 0) > remaining_cost(i, items, [x for x in loose if x not in PARKED])
        best = max(filter(going, others), key=invested, default=0)
        if best and (not target or invested(best) > invested(target)):   # solo si llevas más oro en el otro que en el objetivo del orden (unas botas básicas de 300 no lo frenan)
            target, why = best, "follow"
    if not target:
        return None
    rem = remaining_cost(target, items, inv)
    parked = []
    known = [norm(i, items) for i in list(order) + list(options)]
    for part in dict.fromkeys(i for i in inv if i in PARKED):
        into = [i for i in (items.get(part) or {}).get("into") or [] if i < 10000]
        into.sort(key=lambda i: i not in known)   # primero el que se compra con tu campeón
        whole = next(open_(into), 0)
        if whole and whole != target and whole not in pending and whole not in skip and whole not in [p for p, _r in parked]:
            parked.append((whole, remaining_cost(whole, items, inv)))
    alts = []
    mi = next((s for s in slots if s["first"] == target), None) or next((s for s in slots if target in s["opts"]), None)   # el hueco de ese objeto (primero como propuesto, luego como opción)
    if mi:
        planned_ = {norm(i, items) for i in order}
        for i, wr, games in mi["eq"]:   # las casi igual de buenas del hueco; si has fijado otra, también sale la propuesta de la web; no las que ya son parte de otro hueco
            if i != target and i not in skip and (i not in planned_ or i == mi["first"]) and next(open_([i]), 0):
                alts.append((i, wr, games))
    piece = None if gold >= rem else piece_to_buy(target, inventory, int(gold), items)
    return {"piece": piece, "alts": alts[:2], "parked": parked, "id": target, "remaining": rem, "affordable": gold >= rem, "missing": max(0, rem - int(gold)), "why": why,
            "upcoming": [i for i in pending if i != target and i not in alts_ids(alts)][:4],
            "partial": sorted(in_stock & recipe_tree(target, items))}   # solo piezas SUELTAS: las ya gastadas en otro objeto no cuentan


def piece_to_buy(target, inventory, gold, items):
    """Cuando no te llega el oro para `target` entero, la pieza de su receta (componente o subcomponente que aún no llevas) más cara que SÍ puedes pagar ya,
    como (id, oro que cuesta con lo que llevas) o None. Así no se queda el oro parado durante minutos esperando a juntar un objeto de 3.000."""
    inv = [norm(i, items) for i in inventory if i]
    absorbidas = set().union(*(recipe_tree(i, items) for i in inv)) if inv else set()   # lo que ya forma parte de un objeto que llevas no se vuelve a comprar
    mejor = None
    for p in recipe_tree(target, items) - absorbidas:
        if p not in items or is_quest(p, items) or "Boots" in (items.get(p) or {}).get("t", []) or p in inv:
            continue
        costo = remaining_cost(p, items, inv)
        if costo is not None and MIN_PIEZA <= costo <= gold and (mejor is None or costo > mejor[1]):
            mejor = (p, costo)
    return mejor


def alts_ids(alts):
    return [a[0] for a in alts]


def full_inventory(inventory, items):
    """¿Llevas seis objetos de verdad (sin contar baliza ni consumibles)? Entonces comprar uno más exige vender o combinar antes."""
    real = [i for i in inventory or [] if i and "Trinket" not in (items.get(i) or {}).get("t", []) and "Consumable" not in (items.get(i) or {}).get("t", [])]
    return len(real) >= 6


def describe(res, items, inventory=None):
    """Frase para la pantalla a partir de `next_purchase`. Con `inventory` avisa si no te cabe lo que vas a comprar."""
    nombre = lambda i: (items.get(i) or {}).get("n") or f"objeto {i}"
    lead = {"pin": "Has elegido", "follow": "Vas a por"}.get(res.get("why"), "Siguiente objeto de tu build:")
    if res["affordable"]:
        extra = " Inventario lleno: vende algo antes." if inventory is not None and not res["partial"] and full_inventory(inventory, items) else ""
        return f"{lead} {nombre(res['id'])}. Con tu oro ya puedes comprarlo ({res['remaining']} de oro).{extra}"
    txt = f"{lead} {nombre(res['id'])}. Te faltan {res['missing']} de oro"
    if res["partial"]:
        txt += f" (ya llevas {', '.join(nombre(c) for c in res['partial'])})"
    txt += "."
    if res.get("piece"):
        txt += f" Con tu oro ya puedes comprar {nombre(res['piece'][0])} ({res['piece'][1]} de oro) para ir montándolo."
    return txt


def candidate_pool(items, build):
    """Objetos completos (sin botas ni consumibles, de 1000+ de oro) entre los que más se compran con este campeón: la paleta de la página
    y las opciones de los huecos 4 a 6. `build`: los datos de builds.py. Es la cantera de las «situaciones»."""
    pool = []
    for i in list(build.get("palette") or []) + [o["id"] for k in ("i4", "i5", "i6") for o in (build.get("stats") or {}).get(k, [])]:
        info = items.get(i)
        if i not in pool and info and not info.get("into") and info["g"] >= 1000 and "Boots" not in info["t"] and "Consumable" not in info["t"]:
            pool.append(i)
    return pool


def counter_item(enemy, pool, items, inventory, minimum=2500):
    """UN objeto concreto contra lo que llevan los rivales, o None. `enemy`: resultado de live.itemization (oro en daño físico/mágico y en
    armadura/resistencia mágica). Primero la penetración si acumulan una defensa; si no, la defensa contra su tipo de daño dominante.
    Solo habla con oro suficiente (`minimum`) y entre los objetos de `pool` que aún no llevas. Devuelve {id, why}."""
    have = {norm(i, items) for i in inventory}
    libres = list(dict.fromkeys(norm(i, items) for i in pool if norm(i, items) not in have and not is_quest(norm(i, items), items)
                                and not blocked_by(norm(i, items), items, have)))
    defensa, ataque = enemy["armor"] + enemy["mr"], enemy["ad"] + enemy["ap"]
    if defensa >= minimum:
        for dom, otro, efecto, texto in (("armor", "mr", "penarm", "acumulan armadura"), ("mr", "armor", "penmag", "acumulan resistencia mágica")):
            if enemy[dom] >= 1.8 * enemy[otro]:
                it = next((i for i in libres if efecto in items[i].get("x", [])), None)
                if it:
                    return {"id": it, "why": f"Los rivales {texto}: penetración."}
    if ataque >= minimum:
        for dom, tag, texto in (("ad", "Armor", "físico"), ("ap", "SpellBlock", "mágico")):
            if enemy[dom] >= 0.7 * ataque:
                it = next((i for i in libres if tag in items[i]["t"]), None)
                if it:
                    return {"id": it, "why": f"El daño rival es sobre todo {texto} ({round(100 * enemy[dom] / ataque)} %): {'armadura' if tag == 'Armor' else 'resistencia mágica'}."}
    return None

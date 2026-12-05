"""Aleatorizador: sortea campeón, runas, hechizos, objetos y orden de habilidades para una partida «de broma» o para probar algo distinto.

Solo propone: LOL-E no elige, no acepta ni juega por ti (el campeón lo escoges tú en el cliente), y las runas solo se envían si pulsas el botón de
enviar, como cualquier otra página. Todo sale con `random.Random`: con la misma semilla, el mismo resultado (así se prueba).
Lo sorteado respeta las reglas del juego: una página de runas válida (una piedra angular, tres filas del árbol principal, dos filas distintas del
secundario y tres fragmentos), dos hechizos distintos (Aplastar solo en la jungla), botas y cinco objetos completos sin choques entre sí.
"""
import random

import shopping

# Fragmentos por fila (parche actual): ofensiva, flexible y defensa
SHARD_ROWS = ((5008, 5005, 5007), (5008, 5010, 5001), (5011, 5013, 5001))
SPELLS = {1: "Limpiar", 3: "Extenuar", 4: "Destello", 6: "Fantasmal", 7: "Curar", 11: "Aplastar", 12: "Teletransporte", 14: "Prender", 21: "Barrera"}
SMITE, FLASH = 11, 4
LANES = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")
KINDS = ("AP", "AD", "Tanque")   # el tipo de objetos; None = cualquiera


def rng_of(seed=None):
    return seed if isinstance(seed, random.Random) else random.Random(seed)


def roll_champion(champs, rng, owned=None, pool=None, exclude=(), tag=None):
    """Un campeón al azar. `owned`: solo entre los que tienes (None = todos); `pool`: solo entre estos ids (por ejemplo, los de una línea);
    `exclude`: ids que no pueden salir; `tag`: una etiqueta de Data Dragon («Mage», «Tank», «Support»…). None si no queda ninguno."""
    ids = [c for c in champs if (owned is None or c in owned) and (pool is None or c in pool) and c not in set(exclude)
           and (tag is None or tag in (champs[c].get("tags") or []))]
    return rng.choice(sorted(ids)) if ids else None


def champion_kind(champ):
    """«AP», «AD» o «Tanque» según el campeón (sus indicadores de Data Dragon y sus etiquetas)."""
    info, tags = champ.get("info") or {}, champ.get("tags") or []
    if "Tank" in tags and info.get("magic", 0) < 6 and info.get("attack", 0) < 7:
        return "Tanque"
    return "AP" if info.get("magic", 0) > info.get("attack", 0) else "AD"


def roll_runes(slots, rng, tree=None):
    """Una página de runas válida con el formato de `ui_build.rune_ids`: {keystone, primary[3], secondary[2], shards[3]}.
    `slots`: {árbol: [[ids de la fila]...]} (fila 0 = piedras angulares). `tree`: fuerza el árbol principal."""
    trees = sorted(slots)
    main = tree if tree in slots else rng.choice(trees)
    second = rng.choice([t for t in trees if t != main])
    rows = sorted(rng.sample(range(1, 4), 2))
    return {"keystone": rng.choice(slots[main][0]), "primary": [rng.choice(slots[main][r]) for r in (1, 2, 3)],
            "secondary": [rng.choice(slots[second][r]) for r in rows], "shards": [rng.choice(row) for row in SHARD_ROWS],
            "trees": (main, second)}


def roll_spells(rng, lane=None, keep_flash=True):
    """Dos hechizos distintos. En la jungla siempre Aplastar; fuera de ella, nunca. `keep_flash`: Destello siempre (lo más habitual)."""
    pool = [s for s in SPELLS if s != SMITE]
    if lane == "JUNGLE":
        return [SMITE, rng.choice([s for s in pool if s != FLASH] if not keep_flash else [FLASH])]
    first = [FLASH] if keep_flash else [rng.choice(pool)]
    return first + [rng.choice([s for s in pool if s != first[0]])]


def roll_skills(rng):
    """El orden en que subir las tres habilidades normales (la R siempre que puedas)."""
    order = ["Q", "W", "E"]
    rng.shuffle(order)
    return order


def item_kind(items, iid):
    t = (items.get(iid) or {}).get("t") or []
    if "SpellDamage" in t:
        return "AP"
    if "Damage" in t or "CriticalStrike" in t or "AttackSpeed" in t:
        return "AD"
    if "Armor" in t or "SpellBlock" in t:
        return "Tanque"
    return None


def legal_items(items, kind=None, boots=False):
    """Objetos que pueden salir: completos (nada se construye con ellos), de la Grieta, sin consumibles, sin las mejoras de Ornn ni los de misión
    de apoyo o jungla. `boots`: las botas completas en vez de los objetos. `kind`: «AP», «AD» o «Tanque» (None: cualquiera)."""
    out = []
    for iid, it in items.items():
        t = it.get("t") or []
        if boots and (it.get("depth") or 2) > 2:   # solo las botas que se compran (nivel 2): las de nivel 3 o más son la mejora de la misión
            continue
        if it.get("sr") is False or (it.get("into") and not boots) or iid >= 7000 or any(x in t for x in ("Consumable", "Trinket", "Jungle", "Lane", "GoldPer")):
            continue
        if ("Boots" in t) != boots or (not boots and it.get("g", 0) < 2200) or (boots and it.get("g", 0) < 900):
            continue
        if shopping.is_quest(iid, items) or (kind and not boots and item_kind(items, iid) != kind):
            continue
        out.append(iid)
    return sorted(out)


def roll_items(items, rng, kind=None, count=5):
    """Botas y `count` objetos completos que no choquen entre sí (los grupos de `shopping.EXCLUSIVE`: dos de anulación, dos hidras…).
    Devuelve {boots, items}; puede dar menos objetos si el tipo pedido no tiene suficientes."""
    pool, chosen = legal_items(items, kind), []
    rng.shuffle(pool)
    for iid in pool:
        if len(chosen) == count:
            break
        if not shopping.blocked_by(iid, items, chosen):
            chosen.append(iid)
    boots = legal_items(items, boots=True)
    return {"boots": rng.choice(boots) if boots else None, "items": chosen}


def roll(opts, ctx, seed=None):
    """El sorteo completo. `opts`: qué sortear: champion, runes, spells, skills, items (bool) y los filtros lane (de LANES), kind (de KINDS),
    owned_only, tag, keep_flash. `ctx`: champs, items, slots (las filas de runas), owned y pool (ids de la línea, si se sabe), cid (el campeón ya
    elegido, si no se sortea). Devuelve un dict solo con lo sorteado."""
    rng = rng_of(seed)
    out = {}
    cid = ctx.get("cid")
    if opts.get("champion"):
        cid = roll_champion(ctx["champs"], rng, ctx.get("owned") if opts.get("owned_only") else None, ctx.get("pool"), tag=opts.get("tag"))
        out["champion"] = cid
    kind = opts.get("kind") or (champion_kind(ctx["champs"][cid]) if cid in ctx.get("champs", {}) and opts.get("kind_from_champion", True) and opts.get("champion") else None)
    if opts.get("runes") and ctx.get("slots"):
        out["runes"] = roll_runes(ctx["slots"], rng)
    if opts.get("spells"):
        out["spells"] = roll_spells(rng, opts.get("lane"), opts.get("keep_flash", True))
    if opts.get("skills"):
        out["skills"] = roll_skills(rng)
    if opts.get("items") and ctx.get("items"):
        out["build"] = {**roll_items(ctx["items"], rng, kind), "kind": kind}
    return out

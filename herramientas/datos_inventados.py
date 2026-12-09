"""Carpeta de datos INVENTADA para las capturas que van al repositorio o al zip (guía visual): copia solo datos públicos de `cache/` y fabrica un historial
aleatorio de un jugador ficticio. NUNCA copia historial, cuenta, op.gg ni análisis del usuario.

    python herramientas/datos_inventados.py <carpeta_del_proyecto> <carpeta_destino>
    LOLE_DATA_DIR=<carpeta_destino> LOLE_CONF='{"pistas":false,"tour_pending":false,"tour_offered":true}' python herramientas/capturas.py 1100 760 guia

Luego se recortan a 1100x730 (la franja blanca de abajo es el borde de la ventana) y se guardan en `docs/img/`."""
import json, os, random, shutil, sys
ORIG, DEST = sys.argv[1], sys.argv[2]
shutil.rmtree(DEST, ignore_errors=True)
os.makedirs(os.path.join(DEST, "cache"))
PUBLICO = ["champions.json", "items.json", "items", "icons", "runeicons", "runes.json", "meraki.json", "meta.json", "trends.json", "augments.json", "augicons",
           "builds", "matchups", "guide", "parche", "profileicons", "shardicons", "spellicons", "splash", "emblems", "schema.json", "sounds"]
for n in PUBLICO:
    s, d = os.path.join(ORIG, "cache", n), os.path.join(DEST, "cache", n)
    if os.path.isdir(s): shutil.copytree(s, d)
    elif os.path.exists(s): shutil.copy2(s, d)
rnd = random.Random(7)
import time
ahora = int(time.time() * 1000)
roles = {"TOP": [86, 122, 54, 14, 516], "JUNGLE": [64, 121, 254, 32], "MIDDLE": [103, 134, 61, 7, 99], "BOTTOM": [222, 51, 81, 18, 67], "SUPPORT": [89, 412, 111, 117]}
juegos = {}
for i in range(130):
    rol = rnd.choices(list(roles), [3, 1, 2, 3, 2])[0]
    c = rnd.choice(roles[rol][:3] if rnd.random() < .7 else roles[rol])
    aram = rnd.random() < .15
    gid = str(8000000000 + i * 137)
    juegos[gid] = {"id": gid, "t": ahora - i * 17 * 3600 * 1000 - rnd.randint(0, 3600000), "d": rnd.randint(1300, 2300), "q": 450 if aram else rnd.choice([420, 420, 440]),
                   "c": c, "w": rnd.random() < .54, "r": "" if aram else rol, "rv": 2, "k": rnd.randint(1, 13), "de": rnd.randint(1, 9), "a": rnd.randint(2, 16),
                   "cs": rnd.randint(60, 240), "lv": rnd.randint(14, 18), "dm": rnd.randint(11000, 36000), "g": rnd.randint(9000, 17000), "v": rnd.randint(8, 50),
                   "rm": False, "it": [3078, 3111, 3071, 0, 0, 0, 3340], "gm": "ARAM" if aram else "CLASSIC", "gt": "MATCHED_GAME", "pl": None, "au": []}
json.dump(juegos, open(os.path.join(DEST, "cache", "history.json"), "w"))
json.dump({}, open(os.path.join(DEST, "cache", "games.json"), "w"))
print("listo", len(juegos))

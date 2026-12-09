"""Contrato con el cliente de LoL: qué campos, y de qué tipo, lee LOL-E de cada respuesta del cliente. No importa nada de la app.

Sirve para dos cosas: (1) una prueba obliga al cliente falso (`demo_cliente`) a cumplirlo, así que no puede «inventar» una forma que el cliente real no tiene;
(2) `herramientas/prueba_cliente_real.py` lo aplica a las respuestas del cliente real y, si Riot cambia o quita un campo, dice cuál antes de que lo note el usuario.

Esquema: un tipo (`int`, `str`, `bool`, `NUM`) · un dict `{"clave": esquema}` (una clave que acaba en «?» es opcional; la clave «*» vale para todas las demás) ·
una lista `[esquema]` (todos sus elementos lo cumplen; vacía vale) · `ANY`. `None` en un campo opcional vale."""
NUM = (int, float)
ANY = object()

_PARTICIPANTE = {"participantId": int, "teamId": int, "championId": int,
                 "stats": {"win": bool, "kills": int, "deaths": int, "assists": int},
                 "timeline?": {"lane?": str, "role?": str}}
_PARTIDA = {"gameId": int, "gameCreation": int, "gameDuration": int, "queueId": int, "gameMode": str,
            "participants": [_PARTICIPANTE],
            "participantIdentities": [{"participantId": int, "player": {"puuid": str}}]}
_JUGADOR_SELECCION = {"cellId": int, "championId": int, "assignedPosition?": str, "puuid?": str}

CONTRATOS = {
    "/lol-gameflow/v1/gameflow-phase": str,
    "/lol-gameflow/v1/session": {"gameData": {"queue": {"id": int, "gameMode": str}, "gameId?": int,
                                              "teamOne?": [{"championId": int, "puuid?": str, "selectedPosition?": str}],
                                              "teamTwo?": [{"championId": int, "puuid?": str, "selectedPosition?": str}]},
                                 "map?": {"gameMode?": str}},
    "/lol-champ-select/v1/session": {"localPlayerCellId": int, "myTeam": [_JUGADOR_SELECCION], "theirTeam": [_JUGADOR_SELECCION],
                                     "bans": {"myTeamBans": [int], "theirTeamBans": [int]},
                                     "timer": {"phase": str, "adjustedTimeLeftInPhase": NUM, "totalTimeInPhase": NUM},
                                     "actions": [[{"actorCellId": int, "type": str, "isInProgress": bool, "completed": bool, "championId": int}]],
                                     "benchChampions?": [{"championId": int}]},
    "/lol-summoner/v1/current-summoner": {"puuid": str, "gameName": str, "tagLine": str, "summonerLevel": int, "profileIconId": int},
    "/lol-match-history/v1/products/lol/current-summoner/matches": {"games": {"games": [_PARTIDA]}},
    "/lol-match-history/v1/games/{id}": _PARTIDA,
    "/lol-champion-mastery/v1/local-player/champion-mastery": [{"championId": int, "championPoints": int}],
    "/lol-champions/v1/owned-champions-minimal": [{"id": int}],
    "/lol-ranked/v1/current-ranked-stats": {"queueMap": {"*": {"tier": str, "division": str, "leaguePoints": int, "wins": int, "losses": int}}},
}


def _tipo(v):
    return type(v).__name__


def _nombre(t):
    return "número" if t == NUM else t.__name__


def comprobar(esquema, datos, ruta="$"):
    """Lista de problemas (texto) de `datos` frente a `esquema`; vacía si lo cumple."""
    if esquema is ANY:
        return []
    if isinstance(esquema, dict):
        if not isinstance(datos, dict):
            return [f"{ruta}: se esperaba un objeto y llegó {_tipo(datos)}"]
        out = []
        comodin = esquema.get("*")
        for k, sub in esquema.items():
            if k == "*":
                continue
            opcional = k.endswith("?")
            nombre = k.rstrip("?")
            if nombre not in datos:
                if not opcional:
                    out.append(f"{ruta}.{nombre}: falta")
                continue
            if datos[nombre] is None and opcional:
                continue
            out += comprobar(sub, datos[nombre], f"{ruta}.{nombre}")
        if comodin is not None:
            for k, v in datos.items():
                if not any(k == c.rstrip("?") for c in esquema):
                    out += comprobar(comodin, v, f"{ruta}.{k}")
        return out
    if isinstance(esquema, list):
        if not isinstance(datos, list):
            return [f"{ruta}: se esperaba una lista y llegó {_tipo(datos)}"]
        out = []
        for i, x in enumerate(datos[:50]):   # con 50 elementos sobra para ver la forma
            out += comprobar(esquema[0], x, f"{ruta}[{i}]")
        return out
    if esquema is bool or esquema is str or esquema is int:
        ok = isinstance(datos, esquema) and not (esquema is int and isinstance(datos, bool))
    elif esquema == NUM:
        ok = isinstance(datos, NUM) and not isinstance(datos, bool)
    else:
        ok = True
    return [] if ok else [f"{ruta}: se esperaba {_nombre(esquema)} y llegó {_tipo(datos)}"]


def comprobar_ruta(ruta, datos):
    """Problemas de la respuesta de `ruta` (la de CONTRATOS que le corresponda); [] si no hay contrato para esa ruta."""
    clave = ruta.split("?")[0]
    if clave not in CONTRATOS:
        import re
        if re.fullmatch(r"/lol-match-history/v1/games/\d+", clave):
            clave = "/lol-match-history/v1/games/{id}"
        else:
            return []
    return comprobar(CONTRATOS[clave], datos)

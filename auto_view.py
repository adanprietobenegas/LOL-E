"""Qué enseña sola la pantalla en partida, sin que la toques: al cargar, los diez jugadores; a los pocos segundos de juego, vuelve arriba (lo que va
en vivo). Después, si se quedó desplazada y el ratón no está encima de la ventana, también vuelve arriba. Sin ventana: solo decide."""

GAME_SECONDS = 20     # segundos de reloj de partida a partir de los cuales se quitan los jugadores
MIN_SHOWN = 12        # y como poco este rato a la vista (si la partida carga muy rápido o los datos llegan tarde)
LATE = 90             # si los jugadores llegan con la partida ya así de avanzada (LOL-E abierta a media partida), no se enseñan
IDLE = 40             # sin el ratón encima este rato y desplazada: vuelve arriba


class AutoView:
    def __init__(self):
        self.reset()

    def reset(self):
        self.state, self.since, self.idle_from = "wait", 0.0, None

    def step(self, now, players, game_t, away, pointer_over):
        """now: reloj local; players: ya hay jugadores leídos; game_t: segundos de partida o None (cargando); away: la pantalla no está arriba;
        pointer_over: el ratón está sobre la ventana. Devuelve «players» (enséñalos), «top» (vuelve arriba) o None."""
        if self.state == "wait":
            if game_t is not None and game_t >= LATE:
                self.state = "done"
            elif players:
                self.state, self.since = "players", now
        if self.state == "players":
            if game_t is not None and game_t >= GAME_SECONDS and now - self.since >= MIN_SHOWN:
                self.state = "done"
                return "top"
            return None if pointer_over else "players"   # con el ratón encima estás mirando: no se te mueve
        if self.state == "done":
            if not away or pointer_over:
                self.idle_from = None
                return None
            if self.idle_from is None:
                self.idle_from = now
            elif now - self.idle_from >= IDLE:
                self.idle_from = None
                return "top"
        return None

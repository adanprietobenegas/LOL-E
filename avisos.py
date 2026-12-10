"""Qué aviso sonoro toca en cada lectura de la partida (sin ventana ni sonido: solo decide, para poder probarlo).

Un solo árbitro y como mucho un aviso por lectura, porque `winsound` corta el sonido anterior al empezar otro. Prioridad: Barón, dragón, larvas y Heraldo, objeto
completado y, al final, «puedes comprar». Lo que se aplaza no se da por avisado: sale en la lectura siguiente."""
import live
import shopping

NOMBRES = {"baron": "Barón", "drake": "dragón", "grubs": "larvas", "herald": "Heraldo", "done": "objeto completado", "buy": "puedes comprar"}
SONIDO = {"baron": "baron", "drake": "drake", "grubs": "pit", "herald": "pit", "done": "done", "buy": "buy"}   # larvas y Heraldo salen una vez cada uno: comparten sonido
PRIORIDAD = ("baron", "drake", "grubs", "herald")


def es_completo(iid, items):
    """¿Es un objeto terminado que merece celebrarse? Los que ya no se mejoran, de 1000 de oro o más (nada de consumibles, centinelas ni el de la misión) y las
    botas de segundo nivel."""
    it = (items or {}).get(iid)
    if not it:
        return False
    tags = it.get("t") or []
    if "Consumable" in tags or "Trinket" in tags or shopping.is_quest(iid, items):
        return False
    if "Boots" in tags:
        return it.get("depth") == 2
    return (not it.get("into") or iid in shopping.EVOLVES) and it.get("g", 0) >= 1000   # los que luego evolucionan solos (Diadema susurrante) ya están terminados


class Avisos:
    def __init__(self):
        self.nueva()

    def nueva(self):
        """Partida nueva: todo vuelve a poder sonar (las claves de los objetivos se repiten de una partida a otra)."""
        self.objetivos, self.compras = set(), set()
        self.vistos, self.pendientes, self.primera = set(), [], True   # objetos terminados que ya se han visto, y los que faltan por anunciar
        self.reloj = 0

    def _terminados(self, snap, items):
        yo = next((p for p in snap.get("players") or [] if p.get("me")), None)
        if not yo or not items:
            return
        ahora = [i for i in (shopping.norm(x, items) for x in yo.get("items") or []) if es_completo(i, items)]
        nuevos = [i for i in ahora if i not in self.vistos]
        self.vistos.update(ahora)
        if not self.primera:   # lo que ya llevabas al abrir LOL-E no se anuncia
            self.pendientes += nuevos
        self.primera = False

    def elegir(self, snap, items=None, compra=None, activos=("objetivos", "done", "buy")):
        """El aviso que toca ahora, o None. `compra`: id del objeto que ya puedes pagar. Devuelve el tipo («baron», «drake», «grubs», «herald», «done» o «buy»)."""
        reloj = (snap or {}).get("t", 0)
        if reloj + 60 < self.reloj:   # el reloj de la partida ha retrocedido: es otra (por si no llegó el aviso de que acabó la anterior)
            self.nueva()
        self.reloj = reloj
        self._terminados(snap or {}, items)
        if "done" not in activos:
            self.pendientes = []
        permitidos = PRIORIDAD if "objetivos" in activos else tuple(t for t in PRIORIDAD if t in activos)   # «objetivos» = los cuatro; también se pueden dar uno a uno
        if permitidos:
            salen = sorted((k for k, _ in live.objective_due(snap) if k not in self.objetivos and k[0] in permitidos), key=lambda k: PRIORIDAD.index(k[0]))
            if salen:
                self.objetivos.add(salen[0])
                return salen[0][0]
        if self.pendientes:
            self.pendientes = []   # dos a la vez: un solo sonido
            return "done"
        if "buy" in activos and compra and compra not in self.compras:
            self.compras.add(compra)
            return "buy"
        return None

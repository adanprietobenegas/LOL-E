"""Las colas de LoL y los modos que forman: la única lista de ids (no se repite en cada módulo). No importa nada de la app."""

SR_QUEUES = {400, 420, 430, 440, 480, 490, 700, 710}   # las de la Grieta
RANKED_QUEUES = {420, 440, 710}
MAYHEM = 2400                                           # ARAM: Caos
MAYHEM_QUEUES = {MAYHEM}
ARAM_QUEUES = {450, 720, MAYHEM}                        # 720: ARAM Clash
ARENA_QUEUES = {1700, 1710, 1740, 1750}

# (nombre del grupo, colas) en el orden en que se muestran
QUEUE_GROUPS = [("Solo/Dúo", {420}), ("Flexible", {440}), ("Normales", {400, 430, 490}), ("Modo rápido", {480}),
                ("ARAM", ARAM_QUEUES), ("Arena", ARENA_QUEUES), ("Clash", {700}), ("Clasificatorias de 5", {710})]


def is_mayhem(qid):
    return qid in MAYHEM_QUEUES

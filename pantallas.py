"""La lista de pantallas de LOL-E. La barra lateral, las cabeceras, los atajos Ctrl+1…7, «Pestaña inicial» y las vistas de la ventana salen de aquí.

Para añadir una pantalla:
1. Una fila en `TODAS`.
2. Su vista (clase con `box` y `refresh(ctx, force)`), creada en `GUI.build_views` como `self.<vista>_view`.
3. Su icono en `ui_rail.icon` (si sale en la barra) y su texto en `ayuda.PAGES`.
Las pruebas de `tests/test_pantallas.py` fallan si falta alguno de los pasos."""
from collections import namedtuple

import parche

# pagina: lo que se guarda en los ajustes · clave: el nombre con el que se pide (`set_page`) · vista: `self.<vista>_view` (None: la pone el asesor,
# Inicio o selección) · icono: el de la barra (None: no está en la barra) · vivo: nombre en la barra con cola, selección o partida
# titulo y subtitulo: la cabecera grande (None: sin cabecera, porque ahí manda el estado y el tiempo importa)
Pantalla = namedtuple("Pantalla", "pagina clave vista icono nombre vivo titulo subtitulo")

TODAS = (
    Pantalla("asesor", "Asesor", None, "home", "Inicio", None, None, None),
    Pantalla("partida", "Partida", "game", "live", "Partida", "En vivo", None, None),
    Pantalla("enfrentamiento", "Enfrentamiento", "matchup", "swords", "Enfrentamiento", None,
             "Enfrentamiento", "Elige a tu rival de línea y mira qué campeón le gana."),
    Pantalla("repertorio", "Repertorio", "pool", "star", "Campeones", None,
             "Campeones", "Tu repertorio: lo que dominas, lo que te va bien y lo que te conviene practicar."),
    Pantalla("historial", "Historial", "history", "list", "Historial", None,
             "Historial", "Tus partidas guardadas, con resultado, KDA y lo que se puede aprender de cada una."),
    Pantalla("parche", "Parche", "patch", "doc", "Parche", None, "Parche", "Qué cambia en el parche y a quién le sienta bien."),
    Pantalla("datos", "Datos", "data", None, "Datos", None, "Datos y fuentes", "De dónde sale cada cosa y cómo se calcula tu afinidad."),
    Pantalla("ficha", "Ficha", "ficha", None, "Ficha", None, None, None),   # no sale en la barra: se abre pulsando un campeón en «Parche»
)

# página de la barra -> vista; el resto sigue al asesor (idle / select)
VISTA_DE_PAGINA = {p.pagina: p.vista for p in TODAS if p.vista}
CABECERAS = {p.vista: (p.titulo, p.subtitulo) for p in TODAS if p.titulo}
VISTAS = tuple(p.vista for p in TODAS if p.vista)


def activas():
    """Las que se ven: «Parche» puede estar apagada (`parche.ACTIVO`)."""
    return tuple(p for p in TODAS if p.pagina != "parche" or parche.ACTIVO)

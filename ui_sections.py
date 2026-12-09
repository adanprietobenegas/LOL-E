"""Las tarjetas (secciones) de la ventana, en sus módulos: `ui_section` (base y ayudas), `ui_inicio`, `ui_seleccion`, `ui_recs` y `ui_parche_tarjetas`.

Este archivo solo las reexporta para que `from ui_sections import X` siga valiendo; el código nuevo debe importar del módulo que la define."""
from ui_section import Section, _HIST, ago_text, history_cached, history_fecha  # noqa: F401
from ui_recs import CLASES, ORDENES, Recs, TABS  # noqa: F401
from ui_inicio import AchievementsCard, FormCard, ModesCard, PoolCard, ProfileCard, ProfileStrip, SummaryCard, TourOffer, WaitCard, rank_block  # noqa: F401
from ui_seleccion import BanIdeas, BansRow, CounterPicks, DuoCard, Enemies, JumpBar, Lobby, MyPick, PlanCard, TurnCard, ban_fill, ban_lists, comp_line, jump_buttons, mate_champs, profile_toggle, rival_lines, skipped_text, team_bars  # noqa: F401
from ui_parche_tarjetas import PatchRisers, SelectRisers  # noqa: F401

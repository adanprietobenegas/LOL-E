# LOL-E · Punto de partida para cualquier conversación nueva

Última actualización: 01/12/2026 (versión del código: 1.36.8). Este archivo es corto a propósito: dice dónde estamos, las reglas
y cómo seguir. El detalle va en `docs/HISTORIAL_DE_SESIONES.md` y el rumbo en `docs/PLAN_DE_FUTURO.md`.

## 0. Cómo arrancar (2 minutos)

1. Lee este archivo entero.
2. Ejecuta `python herramientas/estado.py --pruebas`: dice qué está publicado y qué no (commits desde la última publicación), si git
   está limpio, si hay partida o cliente abierto, qué versión corre en el PC del usuario y si los documentos están al día.
3. Solo si hay que decidir rumbo: `docs/PLAN_DE_FUTURO.md`. Para el porqué de algo antiguo: `docs/HISTORIAL_DE_SESIONES.md`.
4. **Antes de acabar la conversación**: actualiza la sección 2 («Estado») y añade una línea al «Registro de actualizaciones» del
   final. Una prueba (`Documentacion` en `tests_unitarios.py`) falla si este archivo no menciona la versión del código o si hay una
   herramienta de `herramientas/` que no está en la tabla de la sección 6.

## 1. Qué es

App de Windows (Python 3.12 + CustomTkinter, interfaz en español) que lee el cliente de League of Legends para aconsejar en la selección de
campeón, mostrar build y jugadores de la partida (y, en directo, marcador y objetos), resumir y analizar cada partida y guardar historial.
Repositorio **público** `adanprietobenegas/LOL-E`, rama `main`. Pestañas: Inicio (en selección, «Selección») · Partida («En vivo») ·
Enfrentamiento · Campeones · Historial · Parche (+ Ayuda, Ajustes y Datos). No usa claves de Riot: lee el cliente local (LCU), la API local de
la partida y datos públicos (Data Dragon, Lolalytics, op.gg). Escribe en el cliente **solo** objetos y la página de runas «LOL-E» (con botón o
con un interruptor apagado de serie) y tus dos hechizos en la selección (solo con botón).

Piezas principales: `lol_advisor.py` (motor y bucle `run`, puntuaciones, `APP_VERSION`), `gui.py` (ventana), `ui_sections.py` (selección e
Inicio), `ui_game.py` / `ui_live.py` (partida), `ui_analysis.py` (resumen y análisis), `ui_build.py` (build y runas), `analysis.py`,
`patrones.py` (objetivo), `duo.py`, `rivals.py`, `players.py`, `live.py`, `itemset.py`, `runesend.py`, `spellsend.py`, `backfill.py`, `novedades.py`.

## 2. Estado (actualizar al terminar cada conversación)

**1.36.1 vista en real (01/12, una Solo/Dúo):** los diez salieron solos en la carga y caben enteros en su ventana, vuelta a lo vivo sin tocar,
compra con piezas sueltas correcta (contrastada con su inventario) y siguiendo lo comprado, barra de daño alineada, resumen y PL; sin errores.
**Sin ver:** vuelta arriba a los 40 s desplazada, bloqueo de objetos incompatibles (no se dio el caso), no pisar «vs X».
**Publicado en GitHub: 1.36.2** (01/12, verificada).
**En la 1.36.7 (03/12 noche, comprobar_todo en verde; sin ver en real):** franja de enfrentamientos aclarada (`ui_opp.strip`: «Con X contra Y: n %», «contra quién ganas más/menos con X», leyenda) y PLEGADA en partida (`folded=in_game`); al empezar la partida la vista sube sola (`gui.scroll_top_soon`: arrastraba el desplazamiento de la selección); reintento de `runesend.send` ante 5xx (el cliente dio un 500 al bloquear); línea de diagnóstico en `ui_build.auto_items` (rival y si hay datos contra él: los objetos saltaban entre «vs X» y el genérico, 4 envíos en 10 s); «Además, tu visión fue de X por minuto, menos de la mitad de tu media» en «A mejorar» (`ui_analysis.low_vision_note`, tres derrotas seguidas con visión 0,4-0,6 contra 1,4); aviso «Vas N súbditos por detrás… objetivo» entre el minuto 4,5 y el 10 (`live.cs_goal_note`, en la línea del temporizador). Aviso «Visión baja (X por minuto)» entre el minuto 8 y el 30 (`live.vision_note`, de la puntuación `wardScore` de la API en vivo; umbral 0,3 por minuto, 0,8 de apoyo; sin ver en real). Todo sin ver en real (337 pruebas en verde, sin comprobar_todo). **«Tu forma reciente» en Inicio (mejora grande, sin ver con el historial real):** `form.py` (lógica pura: últimas 10 partidas de la Grieta de 15+ min frente a las 20 anteriores; visión, muertes, súbditos y daño por minuto; cambio de menos del 15 % = «≈») y `ui_sections.FormCard` entre la espera y «Suben este parche»; `capturas.py` renumerado (`idle_secs[5]` es el aleatorizador y `[6]` el resumen). Debajo, «Para la siguiente partida: …» (`form.next_goal`, volver a tu media anterior en lo que más empeoró). `ui_sections.history_cached()` evita releer el historial en cada repintado de Inicio. **En la 1.36.8 (03/12 noche; comprobar_todo en verde al publicar):** aviso sonoro de objetivos a 30 s (`live.objective_due`, `gui.objective_alert`, sonido «Arpegio», interruptor «objective_alert» en Ajustes › Ventana y partida, una vez por objetivo con la hora de salida en la clave); «Tu plan para esta partida» en la selección con el campeón bloqueado (`ui_sections.PlanCard`, bloque `plan` en `GUI.ORDERS`, ahora trece; antes de «Tu campeón»: objetivo de línea, «PARA TI» de `form.next_goal` y el % contra el rival); la visión por jugador en el tablero de los diez (`PlayerCell`). Buscador dentro de Ajustes (`gui.build_dock`: `show`, `refilter`; coincide con el título de la sección y con los textos de sus controles). Sin ver en real. **En local, sin commit (03/12 noche, 4), candidatas a la 1.36.9:** (1) botón «Actualizar a X» con prioridad en la cabecera (`gui.show_update_button`, `update_text`: «⬆ 1.36.9» por debajo de 760 px lógicos); (2) contenido atascado a medio ancho tras Ajustes: `on_resize` ignoraba los cambios si `docking` no terminaba; ahora `dock_t0` y un vigilante de 2,5 s, y `after_resize` suelta un panel «abierto» que no se ve; (3) «Tu plan» y «Tu forma reciente» por línea (`form.trends(role=)`, sin súbditos para apoyo; antes decía «vuelve a 6,7 súbditos» a un apoyo); (4) resumen de fin de partida: la media es de tu misma línea (`analysis.vs_average` con scope «role», `average_where`; antes comparaba el daño de apoyo con el de todas tus líneas); (5) «Esta sesión: 1V 3D · −N PL» en Inicio (`sesion.summary_line`, solo si se conocen todos los PL); (6) Ayuda: forma, suben, avisos, aleatorio, buscar_ajuste; (8) aviso de la definitiva frente a tu rival de línea (`live.level_note`: niveles 6, 11 y 16; solo en línea y hasta el minuto 25; en la línea de avisos de LiveView); (9) línea «CON {CAMPEÓN}» en «Tu plan»: victorias de tus últimas 10 con él en tu línea y KDA medio (`form.champion_record`, mínimo 3 partidas); (10) ventana estrecha (560 px): «Selección en curso» ya no sale cortado (título y emblema más pequeños, fases separadas por « · »), «Tu plan» con el rótulo encima del texto, el botón de actualizar con «↑ 1.99.0» (el símbolo «⬆» no se dibuja en la fuente) y el número de versión oculto mientras hay actualización en ventana estrecha (`gui.fit_version_label`). Las cifras de la derecha de las barras de «En vivo» ya no salen cortadas a 560 px (`LiveView.W = width - 130`); (11) «Tu forma reciente» con selector de línea (`FormCard.roles`, `pick_role`; solo líneas con 13+ partidas y con 2 o más líneas); (12) nota de rango en la tarjeta de Inicio con datos del cliente (`players.rank_info`: `series`, `demotion`; `players.rank_note`: serie de ascenso, aviso de descenso o «cerca del límite de la división» con 10 PL o menos; sin inventar reglas; el cliente da `warnings: None` y `miniSeriesProgress: ''` en tu cuenta hoy); (13) esperas para registrar la partida: 15 en vez de 8 (la Arena del 03/12 tardó más de un minuto en salir en el historial; `lol_advisor.run`). **Dato de la Arena (cola 1740, `CHERRY`):** el detalle `/lol-match-history/v1/games/{id}` sí existe: 18 participantes, `stats.subteamPlacement` (puesto 1 a 6) y `playerSubteamId` (equipos de 3). Repasadas todas las pantallas a 800 y 1000 px: sin fallos. (14) de un vistazo en «En vivo»: indicador del estado de la partida junto al reloj («Vais por delante» / «Igualada» / «Vais por detrás», `live.game_state`: oro en objetos ≥4 %, bajas ≥15 % desde 6, torres; dos de tres deciden) y, en cada barra, la cifra del que va por delante con el color de su lado (`BarRow.update`). **Variantes de la pantalla en partida** (A franja única con los diez debajo, B dos columnas, C solo lo esencial y plegables): enseñadas como maquetas el 04/12. **DECIDIDO (04/12): estilo visual de A y B, con la información de la C (solo lo esencial), y SIN los diez jugadores debajo (en el juego ya se ven mejor; lo único útil sería el oro, y no es tan relevante). Pendiente de implementar; no se ha empezado.** (7) `toggle_filters` robusto; `LOLE_TRAZA=1` en capturas.py imprime la traza de los errores de callback. Visto en real con la 1.36.8 (03/12 noche): «Tu plan» y la franja plegada salen bien; los avisos sonoros no se pudieron oír desde la sesión. **PUBLICADA (05/12, candidata a la 1.36.12, 363 pruebas; los cinco puntos de abajo YA ARREGLADOS salvo lo que se diga):** pistas solo en reposo y con el elemento a la vista (`pistas.en_vista`, `gui.en_reposo`; `ORDEN` ya sin pantallas en vivo); compras de apoyo (`shopping.build_order(is_skip)`, botas básicas no frenan, las botas respetan su sitio del núcleo web); `gui.ORDERS` (en «myturn» recs justo tras el turno; en «locked» mypick antes de plan); «Suben este parche» con `SelectRisers.fit`. TAMBIÉN HECHO (05/12): grupos de 3-5 en Flexible (`duo.party_kind`, `party_rows`, `DuoCard.group`; el cliente da todos los miembros de la sala; el grupo de 5 NO visto en real), aciertos nuevos en `analysis.advice` (sin morir antes del 15, ganks tempranos y objetivos de jungla, jugar para tu tirador, mejor visión, farmeo constante, oro gastado a tiempo), `form.strengths` («A tu favor») y `form.champion_strength` en «Tu forma reciente», `gui.order_idle` (Inicio con «Tu última partida» delante del perfil tras jugar), «En vivo» con compra y avisos antes que el marcador; escena `08c4_grupo_de_cinco` en capturas. También hecho: `patrones.strengths` (inicios y pocas muertes antes del 10, en el Historial) y los aciertos «Ventaja de experiencia en el 10», «Recuperaste tu línea» y «Mucho daño para tu oro». Revisado por un experto (375 pruebas; correcciones aplicadas: `pistas.en_vista` con el lienzo visible, `gui.order_idle` tras reconstruir, flecha de `form.strengths`, caché de `DuoCard.group`, umbral de `champion_strength`). También hecho: marca del 50 % en `BarRow`, la banda ya no adelanta el reloj (`gui.update_band` usa la misma hora que la tira), «Tú contra» en una franja de tres diferencias (`Duel.cells`; las barras ya no se colocan), `capturas.paginas` empieza siempre por arriba. El marcador en una fila ya lo estaba en partida (barras lado a lado con `compact`). SIN HACER: el hueco del dúo al plegar (no se pudo reproducir); sin fuente fiable: Dragón Ancestral, definitiva de campeones con R desde el nivel 1, delta del cruce; «muertes que costaron objetivos» con torres propias pide guardar la posición de la muerte y subir `VERSION`. IDEAS DEL experto de UX (algunas hechas arriba): «En vivo» con compra y avisos arriba y marcador en una fila, «Tú contra» en una franja, Inicio con «Tu última partida» arriba tras jugar, hueco al plegar «Tu dúo». **VISTO EN REAL con la 1.36.11 (05/12, una Grieta de apoyo) y PENDIENTE DE ARREGLAR:** (1) las pistas de `pistas.py` salen EN PARTIDA y la tarjeta tapa el marcador: mostrarlas solo en reposo; (2) una pista puede salir de una pantalla que no es la visible (salió «Tus runas» en Inicio: el widget estaba mapeado en otra página) y la etiqueta «AQUÍ» cae arriba a la izquierda sin borde: comprobar que el elemento está en la página actual y colocar según su posición real con el desplazamiento; (3) la tarjeta de pista tapa justo lo que explica y deja un fondo cuadrado tras las esquinas redondeadas; (4) «Suben este parche» corta los nombres en 1000 px; (5) a los ~15 min la siguiente compra de un apoyo seguía siendo las botas: revisar el orden de la build de apoyo. Bien en real: estado «Vais por delante», cifras de color, compra en verde, 10 jugadores completados, PL leídos a la primera, resumen de apoyo correcto. **Publicado en GitHub: 1.36.15** (05/12, comprobar_todo en verde, verificada con `--verificar`; sin ver en real). **1.36.11 (05/12, 361 pruebas; el usuario pidió publicar y APAGAR el PC al terminar):** además `pistas.py` (pistas de la primera vez en `gui.tick`; `conf pistas`/`pistas_vistas`), `ui_vistazo.py` (ventana para segundo monitor desde Ajustes), `analysis` guarda `cg_s` (oro sin gastar; consejos «minutos con 1.300 de oro» y «muertes con 1.000 encima», SIN subir `VERSION`), y `form.length_note` (línea DURACIÓN en «Tu plan»: victorias en partidas cortas/largas con tu campeón, 20+ partidas y diferencia clara). NO hechas, con motivo: tamaño de texto (ya existe «Tamaño de la interfaz» 90-130 %), modo «quedan 10 s» (el anillo ya se pone rojo a ≤8 s), «cómo empieza tu rival de línea» (5-10 peticiones por partida y sin confirmar que el cliente dé la línea de tiempo de otra cuenta). «Una cosa para la próxima» ya existía (`PARA LA SIGUIENTE` en `ui_analysis`). Contiene: con ideas de dos especialistas: `live.window_note` (con 2+ rivales muertos y >15 s de reaparición: «ventana para presionar torre u objetivo») y `live.recall_note` (objetivo en 45-120 s y ya te llega el oro de la siguiente compra: «si vuelves ahora, llegas con ella»), ambos en la línea de avisos de `LiveView`. IDEAS PENDIENTES de los especialistas: «una cosa para la próxima» tras la partida (`patrones.py`), modo vistazo para segundo monitor, modo «quedan 10 s» en la selección, pistas de onboarding con datos reales, tamaño de texto, curva de victorias según duración (20+ partidas), oro sin gastar/muertes con oro (guardar `currentGold`, subir `VERSION`), cómo empieza tu rival de línea. **Publicado en GitHub: 1.36.10** (04/12 noche, comprobar_todo en verde, verificada con `--verificar`; el primer intento dio 404 en el instalador por retraso de GitHub y a los pocos segundos salió bien; sin ver en real). Contiene lo siguiente: (1) `analysis.infer_roles`: el apoyo se decide primero por su objeto de misión (`SUPPORT_ITEMS`; el resumen de una partida de apoyo decía «Farmeo por debajo de tu rival» porque la regla de menos súbditos la confundió con la tirador); prueba `ApoyoPorSuObjetoDeMision`. Los tres envíos de objetos con «rival 0» en la selección NO son un fallo: `ui_build.auto_items` reenvía cuando cambia el contenido y los bloques «Si:» cambian según los rivales que se van viendo. (2) Pantalla en partida decidida por el usuario: en la Grieta y en partida ya no hay pliegue de «Los 10 jugadores en directo» (`ui_game.live_block` pasa `detail=None`; `LiveView.fold` es None; sin chip «Los 10»); en modos «other» (Arena) sigue. 350 pruebas en verde; visto en captura a 1000 px (04/12 noche): sin chip «Los 10» ni pliegue, queda la franja, «Jugadores de la partida» (rangos) y el resto. Aún sin ver en una partida real. (4) Con los especialistas (04/12): `analysis.fix_support` corrige al cargar los análisis YA guardados (el apoyo por su objeto de misión; `VERSION` sigue en 5); `live.level_note` distingue la definitiva (nivel 6) de su mejora (11 y 16); `live.cs_goal_note`: la jungla solo avisa con 20+ de diferencia y desde el minuto 8 el texto pide no perder más oleadas; `live.vision_note`: la jungla avisa por debajo de 0,6; `gui.update_band` mide el ancho en píxeles lógicos y no pisa la variable `live`; `after_resize` no suelta el panel de Ajustes con la ventana minimizada; en ARAM sigue el tablero de los diez (solo la Grieta lo pierde); siguiente compra en VERDE cuando ya te llega el oro (`Hint.set` con tercer dato), avisos de objetivos en blanco (el azul queda para mágico y enlaces), porcentaje contra tu rival en blanco entre 48 y 52 % (`ui_opp`), tres barras de «Tú contra» desde 600 px, «Lo mejor» prefiere un punto con explicación. HECHO después (04/12 noche, 352 pruebas en verde y 0 errores en todas las capturas a 1000 px): objetivos épicos con peso (`analysis.objective_weight`: larvas 1/3, Barón 2) y desglose por tipo; «poco daño para el oro» sin tanques (etiqueta o 26 % del daño recibido); «poca visión» sin el apoyo en la media; veredicto de cruce solo con 300+ partidas (`ui_sections`, «pocas partidas: tómalo solo como orientación»); «Tu forma reciente» sin línea elegida: los súbditos solo de partidas que no son de apoyo (`form._is_support`); ayuda con Heraldo e inhibidores; reloj de la banda oculto en «En vivo» (la tira ya lo trae). También: selector de línea de «Tu forma reciente» con nombres cortos por debajo de 620 px (`FormCard.SHORT`; sin ver con historial real); la escena `resumen_final` de capturas usa un rango de ejemplo («Oro II · 47 PL»); 0 errores en todas las capturas a 560 px. «Muertes que costaron objetivos» con torres de tu lado NO es posible hoy: el análisis guardado no lleva la posición de la muerte (haría falta guardarla y subir `VERSION`). PENDIENTE: diferencia del cruce sobre la media del campeón (¿trae Lolalytics el delta?); aviso del Dragón Ancestral (sin confirmar fuente oficial); aviso de la definitiva sin campeones con R desde el nivel 1 (Jayce, Elise, Nidalee, Udyr, Karma); «Muertes que costaron objetivos» solo con torres de tu lado (`analysis` 346-354); un solo reloj (banda y tira difieren hasta 12 s); marca del 50 % en las barras; «En vivo» de la barra lateral encendido en selección (`ui_rail` 115); selector de línea de «Tu forma reciente» en 460-560 px; ayuda.py:55 sin Heraldo/inhibidores. DATOS PERSONALES (HECHO 04/12, a petición del usuario): se limpió este documento y se REESCRIBIÓ el historial público (filter-branch: `CONTINUAR.md`, `HISTORIAL_DE_SESIONES.md` y `docs/rediseno/cierre/maquetas.py` quitados de todos los commits y etiquetas; push forzado de `main` y las etiquetas; las versiones publicadas y el actualizador siguen bien). GitHub puede conservar los commits viejos accesibles por su hash hasta que se purgue su caché: si importa, pedírselo a GitHub Support. REGLA: en estos documentos NO anotar PL, rango, resultados por partida ni campeones jugados con su rival; solo lo técnico. (3) La banda naranja de arriba añade el estado («· Vais por delante») en cualquier pantalla (`gui.update_band`, solo con ventana de 820 px o más y partida en curso con lectura reciente); sin ver en captura (la escena de capturas usa el reloj de la selección) ni en real. NOTA: `capturas.py` con `LOLE_SOLO=10` da «errores: 2» («no encuentro el botón Saltar este / Volver al orden») cuando la escena sale en ARAM: pasa también sin estos cambios. Vista en real la 1.36.9: resumen de apoyo correcto. Vista en real la 1.36.9 (tres partidas de apoyo, 04/12): indicador «Vais por delante» y cifras con color bien; sonidos sin oír. **Publicado en GitHub: 1.36.9** (04/12, comprobar_todo en verde, verificada con `--verificar`; sin ver en real, solo capturas y pruebas): contiene los puntos (1)–(14). **Publicado en GitHub: 1.36.8** (03/12 noche, verificada; también la 1.36.7, también la 1.36.6, también la 1.36.5, 1.36.4 y 1.36.3). **Vista en real la 1.36.5 (03/12, Flexible de apoyo):** «Suben este parche» en la selección y «Peores enfrentamientos» en la partida salen bien; «Mejores contra tu rival» salía VACÍA sin candidatos (arreglado en la 1.36.6). Sin ver todavía: Arena y el aleatorizador en una partida real, Ajustes plegables. **En la 1.36.5 (02/12 noche, 2): Ajustes en acordeón** (`gui.build_dock`: `section()` es un encabezado plegable, `conf["ajustes_abiertos"]`; por defecto abiertas Apariencia, Ventana y partida y Acerca de; barra lateral de 14 px; sección nueva «Ventana y partida»); **«Suben este parche» también en la selección** (`ui_sections.SelectRisers`, una línea con la línea que te toca, bloque `risers` en `GUI.ORDERS`, ahora doce bloques); `Recs.filter_built` inicializado y `toggle_filters` robusto. Sin ver en real. Dónde ver quién sube: Inicio (tarjeta), selección (franja), Parche › Estadísticas y Enfrentamiento › «En auge». **En la 1.36.5 (comprobar_todo en marcha al escribir esto):** títulos de Arena y escenas 25b/25c de Arena en `capturas.py` (vistas en captura: selección con «Tu equipo · 2 aliados», partida sin torres ni líneas). **En la 1.36.4 (02/12 noche, comprobar_todo en verde; sin ver en real), Arena (cola 1740: equipos de TRES, 18 jugadores; la API en vivo los da todos como «ORDER» y sin posición):** en la selección «Tu equipo» enseñaba 17 aliados (`sanitize_session` ahora deja solo tus tres casillas, `cellId // 3`, deducido de los hechizos de Arena ya asignados en las casillas 3-5: SIN CONFIRMAR); al empezar la partida `gui.on_roster` rehacía el plan con `kind: sr` a mano y pintaba el tablero de la Grieta (líneas, objetivo de súbditos, 5 contra 5): ahora hereda el modo de la selección; `players.complete_roster` inventaba jugadores (22 → 27): no completa con más de 10; `LiveView(kind=)` oculta torres/dragones/barón en modos «other». Sin ver en pantalla. Pendiente: una escena de capturas de Arena y comprobar en su próxima Arena. **También en local: tarjeta «Mejores contra tu rival de línea» en compacto** (`CounterPicks.build_compact`, candidatos «posible rival»). **Aleatorizador** pedido por el usuario («sortea campeón, runas, build…»): `randomizer.py` (lógica pura con semilla: runas válidas, hechizos, objetos sin choques de `shopping.EXCLUSIVE`, tipo AP/AD/Tanque) y `ui_random.RandomCard` en Inicio (opciones plegables, «Sortear», enviar runas/objetos con botón); `runes.load` guarda ahora `slots`. **Sin ver en pantalla** (hay que ejecutar capturas.py con un escenario de la tarjeta; se escribió con partida en curso). **Vistas en real con la 1.36.3 (02/12 tarde, dos partidas de apoyo):** los diez jugadores salen solos a los 4 s de empezar y la vista vuelve sola a lo vivo (6 min); «Cuidado con» ya no repite a tu rival de línea; el cliente dio 9 jugadores y LOL-E completó el décimo con la partida en vivo a los 10 s. Una partida salió «±0 PL» tras 8 esperas (el rango seguía igual de lejos): pudo ser retraso del cliente; la siguiente leyó los PL a la primera. Sin ver todavía: «Peores/Mejores enfrentamientos» con datos reales en partida, etiquetas AP/AD de op.gg y tendencia. **En la 1.36.3 (comprobar_todo en verde, sin ver en real):** (1) «Peores/Mejores enfrentamientos» de tu campeón en su línea, en el panel de build (`ui_opp.strip`, `matchups.extremes`, mismas filas de Lolalytics que el selector de rival); (2) las builds de op.gg llevan etiqueta AP/AD/Tanque/Mixta (`shopping.build_kind`); si Yorick AP no sale, es que ni op.gg ni Lolalytics lo cuentan entre sus 3-4 builds más usadas; (3) «Cuidado con» ya no repite a tu rival de línea; (5) **op.gg cambió su página** (02/12: «9,831 games|» en vez de «| |Games|»): `opgg_builds.ROW` lee los dos formatos; hasta entonces «Según op.gg» fallaba con «no tiene todavía esta build». Con eso, Ezreal AP central sale en op.gg (Gunblade+Lich Bane+Shadowflame, 17,7 %); se muestran las 4 builds de op.gg con etiqueta y «(distinta de la habitual)». (4) `ui_build._VS` es dict {uid: rival}: el genérico no pisa el «vs X» con el mismo rival. Partida 02/12: sin errores; «Cuidado con» y barras vistos en real. Pendiente de ver: visión muy baja (0,6 contra 1,3) no se destaca en el resumen. Antes: tarjeta «Suben este parche» en Inicio (`ui_sections.PatchRisers`, `parche_stats.risers`/`cached`):
5 campeones que más suben en victorias en tu línea de siempre, solo lo guardado en disco (si falta, lo pide en segundo plano); «Ver todo ›» abre Parche › Estadísticas.
Pedido por el usuario: no encontraba esa lista (está en Parche › Estadísticas y, por uso, en Enfrentamiento › «En auge»). Sin ver en real. **Tercera partida (Solo/Dúo, no vigilada):** sin errores; objetos, runas y hechizos enviados; el rival se corrigió a mitad de la selección.
**En la 1.36.2 (publicada; comprobar_todo en verde, sin ver en real):** borde de las tarjetas de tu línea ya sin recortar (`pady=2` en `Board.lanes`);
barra de súbditos tú contra tu rival junto a nivel y oro (`ui_live.Duel`, tres en fila con ventana ancha; sirve al objetivo del minuto 10); «Cuidado con» los
rivales que van fed (`live.threats`: 4 bajas y +3 sobre muertes, hasta 2, con icono y marcador). Pendiente: verlo en partida; proponer variantes de la pantalla en partida.

**1.36.1** (01/12): al cargar salen solos los diez (`auto_view.py`, solo ventana ancha en la Grieta), vuelve arriba
a los 20 s de partida y si queda desplazada 40 s sin el ratón encima; compra sin piezas ya gastadas; no se pisa el conjunto «vs X»; barra y consejo de daño; grupos de objetos
excluyentes (`shopping.EXCLUSIVE`, de la wiki, parche 26.12: revisar si cambian); tablero compacto en partida (el usuario quiere los diez en una pantalla,
claro y conciso).
Comprobar en su partida: que los diez salen en la carga y caben enteros en su ventana, y que vuelve a lo vivo al empezar.
**Pedido por el usuario:** en partida no sale del juego; quiere ver todo lo relevante sin tocar LOL-E. Pendiente: variantes de una pantalla en partida más compacta.

**1.36.0 vista en real (01/12, dos Solo/Dúo):** «Tú contra», barra de daño, tu media en el resumen, envíos, compra que sigue y cierre con PL; sin errores.

**1.36.0** (01/12/2026): en vivo, «Tú contra» tu rival con barras de nivel y oro en objetos y
barra de daño rival; barras frente a tu media en el resumen de fin de partida. Comprobar en su partida: que aparecen y se actualizan, y que
el resumen trae las barras nada más acabar.

**1.35.1** (30/11/2026). El usuario juega clasificatorias (Solo/Dúo y flexible, EUW), a menudo en dúo; la app instalada se actualiza sola.
Al retomar: `python herramientas/estado.py --pruebas` dice qué está publicado.

**1.35.0 vista en real (30/11, una Solo/Dúo):** arranca tras actualizarse, baneos rellenos con «peor te va», icono de línea, equipos en casillas,
botones agrupados, runas en columnas, rival «Probable», «Después» y «Saltar este», la compra siguió sola a otro objeto al comprar su componente, penetración
de armadura con Urgot, cierre con PL; sin errores nuevos en `error.log`. **Sin ver:** «A medias», pulsar «Saltar»/un icono, aviso sonoro (no se puede oír),
consejo con campeón mágico.
**En la 1.35.1 (sin ver en real):** «Enviar al cliente» por encima del historial contra el rival (`build_panel(intro=)`); en baneos
una sola derrota ya no desplaza a lo fuerte del parche (`ban_fill`); en el análisis, tu partida frente a tu media en barras con una marca en la media
(`ui_analysis.average_bars`, `analysis.average_rows`). Visto en capturas.

**Vista en real la flexible del 30/11 (1.34.1):** oro en objetos neutro con rivales sin ver, dos selecciones canceladas, envío de objetos y runas, cierre con
ascenso.

**1.34.1, sin ver en partida real:** práctica fuera del historial, oro en objetos neutro si algún rival está sin ver, perfil estrecho en una columna y
recomendaciones antes que «Tu dúo» en tu turno.
Comprobado sin partida (30/11): con los datos reales la práctica ya no se ve; la barra de oro neutra, en captura con datos inventados; el orden de tu turno,
solo con prueba automática.
**1.34.0 vista en real (29/11, dos Solo/Dúo):** «Enviar hechizos», apertura sola de la selección desde Historial, runas, objetos,
10 jugadores, rival «Probable» (acertó), «Más ideas» y «Ver más en la lista», baneos sin los campeones del dúo, «Tu dúo» compacto, objetivo retirado tras el minuto 10.
**Visto y sin resolver:** a 23 s del final de una selección una foto salió vacía bajo la cabecera (a los 26 s estaba bien; no reproducido).

**1.33.2, sin ver en partida real:** «Más ideas» bajo las recomendaciones (`Recs.more_ideas`; el usuario usa el modo compacto), rival «Probable»
(`lol_advisor.likely_opponent`; 47 aciertos, 3 fallos y 20 sin opinar en 70 partidas), objetivo según campeón y línea (`patrones.find_for`),
guía de jungla sin texto de línea (`guide.for_lane`), aviso de runas propio, búsqueda de versiones cada hora.

**Visto funcionando en real (29/11, 1.33.0 y 1.33.1):** envío automático de objetos, «Enviar runas» (reutiliza la página «LOL-E…»), PL con
ascenso y descenso, resumen de fin de partida, 10 jugadores (y completado cuando el cliente da 9), oro en objetos correcto, sin «Tu dúo» en
grupo de 3, recomendaciones a la vista en tu turno. **Nunca vistos en real:** 
corrección del rival en partida, envío automático de runas, «‹ Volver al resumen».

**Decisiones pendientes del usuario:** registrar la app en el portal de Riot (borrador en `docs/RIOT_REGISTRO.md`, sin enviar).

El detalle de cada versión está en `docs/NOTAS_DE_VERSION.txt` y en `docs/HISTORIAL_DE_SESIONES.md`.

## 3. Reglas del usuario

- **No hacer commit, push, preparar versión ni publicar hasta que lo pida.** Cada autorización vale para esa publicación («sí, publica»,
  «publica luego»), no para las siguientes. Las mejoras se agrupan en local.
- No construir ni subir instaladores con partida en curso. Mientras juega, solo lectura en su PC y **no abrir nada en la pantalla principal**
  (las ventanas de prueba van al monitor secundario; si está jugando, preguntar antes de abrir ninguna). Publicar cuando no vaya a entrar en cola:
  la actualización instala sola en reposo y reinicia LOL-E.
- Cuando dice que va a jugar: comprobar que tiene la última versión (si no, que pulse el número de versión o reinicie) y vigilar con
  `herramientas/vigia.py`, avisando breve y solo de lo útil; al acabar, contar qué funcionó, qué falló y qué no se pudo comprobar.
- **Los consejos deben ir según la línea y el campeón** (objetivo, guía, análisis, recomendaciones). Si no hay muestra, no se inventa.
- LOL-E **nunca borra páginas de runas**; escribir en el cliente solo con botón o interruptor apagado de serie. Nunca aceptar, elegir ni banear.
- Solo datos reales (nada de PL estimados). Sin telemetría por defecto. Sin porcentajes de victoria de mejoras ni tiempos de recarga del rival.
- Diseño sobrio (franja y aro sí; degradado con icono no); ante cambios de aspecto, ofrecer variantes con captura.
- Ser honesto con lo no probado en partida real (`publicar.py --sin-probar` lo exige). Responder en español; si dice «como veas», decidir y explicar.
- **No copiar datos de `%LOCALAPPDATA%\LOL-E` al repositorio, que es público**; las muestras se inventan (`cliente_falso.live_sample()`).
  Las fotos de la vigilancia van a la carpeta temporal.
- El rediseño completo de navegación (`docs/rediseno/prototipo_v2.html`) no se implementa sin que lo revise.

## 4. Cómo trabajar

- **Sin subagentes en paralelo** (siete a la vez agotaron el límite de 5 horas en dos minutos). Trabajar en línea, por orden.
- Archivos grandes (`ui_sections.py`, `lol_advisor.py`, `gui.py`, `ui_views.py`) se leen por fragmentos (Grep, Read con `offset`/`limit`).
- La carpeta `%LOCALAPPDATA%\LOL-E` que ve la sesión mezcla copias antiguas (el sistema la virtualiza): sirve el `diag.log` (archivo nuevo)
  pero no `history.json`, `config.json`… antiguos. Probar con `cache/` del proyecto o con `prueba_cliente_real.py`.
- Para ediciones con acentos y comillas, escribir un script `.py` en el scratchpad y ejecutarlo. **Cuidado: en un script lanzado desde la
  línea de órdenes, `\\n` llega como un salto de línea real; usa la herramienta de edición para esas cadenas.** Los archivos del proyecto
  usan CRLF: leer y escribir con `newline=""`.
- Un cambio de interfaz se comprueba con `capturas.py` (mirar la imagen) y se cierra con `comprobar_todo.py`: las pruebas unitarias no pintan nada.
- Ante un cuelgue de Tk, volcar las pilas: `LOLE_VIGILA=200` en `capturas.py` (`faulthandler`) mostró el interbloqueo del recolector.
- Un comando encadenado con `&&` sigue aunque unas pruebas fallen si usas `grep` sobre su salida: comprueba el resultado antes de hacer commit.

## 5. Publicar una versión

1. Subir `APP_VERSION` en `lol_advisor.py`, entrada arriba en `novedades.py` y en `docs/NOTAS_DE_VERSION.txt`; actualizar este archivo. Commit y push.
2. `python herramientas/publicar.py --sin-probar "lo que NO se ha probado"`: comprueba partida, git limpio y subido, versión coherente,
   pasa `comprobar_todo.py` (~16 min; en segundo plano y sin tocar el código mientras corre), construye, verifica instalador y huella SHA-256, escribe `release/notas_X.Y.Z.md` desde `novedades.py`
   y muestra el comando `gh release create ...`. No publica.
3. Con el sí del usuario en el chat, lanzar ese comando.
4. `python herramientas/publicar.py --verificar`: espera a que el actualizador vea la versión nueva (GitHub tarda a veces un minuto).
5. Marcar la versión como publicada en la sección 2.

## 6. Herramientas (carpeta `herramientas/`)

| Herramienta | Para qué |
|---|---|
| `estado.py` | Foto del estado real (versión, qué está sin publicar, git, cliente, instalación del usuario, documentos). `--pruebas` |
| `vigia.py [fase]` | Vigila una partida en solo lectura: fases y avisos de `diag.log`, errores, páginas de runas y fotos de la ventana. Con la herramienta Monitor |
| `builds_raras.py campeon:linea ...` | Busca en op.gg builds de otro tipo (AP/AD/Tanque) que la principal o que suben en uso; solo lee, sin ventanas (sirve con partida en curso) |
| `foto_ventana.py [nombre]` | Foto pasiva de la ventana de LOL-E (sin activarla ni moverla), a la carpeta temporal `lole-vigia` |
| `espaciado.py` | Pasa los `padx/pady` de la interfaz a la escala 0/2/4/8/12/16/24; sin argumentos solo cuenta, con `--aplicar` reescribe (idempotente). |
| `parche_vivo.py` | Descarga las últimas notas del parche de la web de Riot y comprueba que se reconocen (secciones, campeones, cambios «antes ⇒ después»); sin red lo dice y termina bien. Lo llama `comprobar_todo`. |
| `demo_capturas.py` | Recorre las escenas del modo demostración (`demo_mode.py`) y guarda una captura de cada una; termina con «errores: N». |
| `comprobar_todo.py` | **Antes de publicar** (~10 min, sin cliente): pruebas + recorrido de TODAS las pantallas a 560 y 1340 px + la app entera contra el cliente falso |
| `publicar.py` | Prepara una publicación de principio a fin (sección 5); no publica por sí solo. `--verificar`, `--ensayo` |
| `tests_unitarios.py` | Pruebas sin ventana ni cliente (incluye el bucle principal contra el cliente falso y la regla de líneas) |
| `capturas.py [ancho] [alto] [carpeta]` | Capturas de todas las pantallas sin cliente; `LOLE_SOLO`, `LOLE_PAGINAS`, `LOLE_CONF`, `LOLE_PERFIL`, `LOLE_SINFOTO`, `LOLE_VIGILA` |
| `cliente_falso.py` | Cliente de LoL de mentira con guion por pasos y datos inventados con la estructura real (`live_sample()`) |
| `demo_falso.py` | La app entera (ventana + bucle) contra el cliente falso, con una captura por fase; `LOLE_RIVAL=1` |
| `prueba_cliente_real.py` | Con LoL abierto y en reposo: lectura de solo lectura contra el cliente REAL (cuenta, historial, migración, líneas, perfil) |
| `validar_lineas.py [n]` | Con el cliente abierto: cruza etiqueta de línea, Aplastar y objeto de rol en n partidas (valida `history.role_of`) |
| `usuarios.py` | Cuánta gente usa LOL-E, en privado y sin rastrear a nadie: descargas del instalador por versión, comprobaciones de versión (`latest.json`) y tráfico del repositorio, vía `gh api`. Guarda una foto en `cache/usuarios_historial.json` (histórico, fuera de git). No da países: LOL-E no tiene telemetría. |
| `hover_cpu.py` | Mide la CPU que gasta la ventana por cada tipo de cambio de la selección (marcar un campeón, un aliado, un rival, un ban, una ráfaga de imágenes) y qué secciones se repintan. |
| `tiempos.py [ancho] [texto]` | Mide y perfila el pintado de cada pantalla y el coste del recolector |
| `generar_claves.py` | Genera `assets/claves.json` (claves de los campeones) desde `docs/rediseno/claves_campeones.json` |
| `demo_live.py`, `shots2.py`, `test_modes.py` | Antiguas: capturas y demo que necesitan el cliente REAL abierto y compañeros inventados; sustituidas por `capturas.py` y `demo_falso.py`, que no lo necesitan |

## 7. Lo que se sabe del cliente de LoL y del entorno (costó descubrirlo)

- **La etiqueta de línea del cliente (`timeline.lane`) falla mucho**: en 60 equipos reales solo 14 tenían los cinco puestos distintos.
  Regla propia en `history.role_of` / `team_roles` (objeto de rol `stats.roleBoundItem`: 1220/1221 top, 1209 jungla, 1206 mid, 1208/2055 apoyo,
  botas 3006/3008/3009/3020/3047/3158 el tirador; Aplastar = jungla): 55 de 60 equipos completos. Son valores observados, no de Riot.
- El cliente entrega a veces solo 20 partidas aunque se pidan 200; el detalle por identificador (`/lol-match-history/v1/games/{id}`) sí sirve partidas antiguas.
- Tras abrir el cliente, algunas lecturas llegan vacías un rato (p. ej. los campeones en propiedad): se reintenta.
- **Certificados de internet**: en algunos Windows Python falla con `CERTIFICATE_VERIFY_FAILED` por una raíz que Windows aún no tiene (visto con op.gg y GitHub).
  `lol_advisor.install_certs()` suma los de `certifi`; el actualizador tiene además `curl.exe` de reserva. El contexto sin verificar certificado solo se usa para 127.0.0.1.
- **API local de la partida** (`https://127.0.0.1:2999/liveclientdata/allgamedata`, solo existe en partida): por jugador `championName`, `rawChampionName`
  (clave del icono), `team` ORDER/CHAOS, `level`, `scores`, `isDead`, `respawnTimer`, `items` (con `itemID`, `price`, `count`, `slot`, `consumable`) y `position`
  (`NONE` en Mayhem); `activePlayer.currentGold`; `events.Events` (ChampionKill, TurretKilled, InhibKilled, …). Único acceso: `augments.fetch_live`.
- El historial se guarda por cuenta (`history_<puuid>.json`); los antiguos sin dueño se copian a la primera cuenta que los reconoce. `cache/schema.json` versiona los datos.
- **Tkinter y hilos**: no llamar a Tk desde otro hilo, ni dejar que el recolector de basura destruya objetos de Tk fuera del hilo principal (interbloqueo).
  En `ui_build.render()` el nombre `core` es una lista local, no el módulo: usar funciones de módulo (`current_patch()`).
- `cache/diag.log` (conexión, cuenta, fases, lecturas, migraciones) y `cache/error.log` son lo primero que pedir a quien diga que «no le sale» algo:
  Ajustes › «Copiar informe de diagnóstico». La instalación del usuario es `%LOCALAPPDATA%\Programs\LOL-E`; sus datos, `%LOCALAPPDATA%\LOL-E`.
- **Objetos excluyentes**: Data Dragon no los marca; la lista está a mano en `shopping.EXCLUSIVE`.
- **En la API en vivo, `items[].price` es solo lo que costó la última combinación**, no el coste del objeto: usar el catálogo (`live.item_value`).
  Los objetos de los rivales llegan según se han visto; `position` da la línea real de los diez en la Grieta.
- En clasificatoria el cliente no da la posición de los rivales en la selección; sí la de tus aliados. El grupo sale de la sala (`lobby_party`).
- Nada más acabar una partida el historial del cliente puede traer solo 2 partidas un rato; los PL llegan en segundos.
- Desde la sesión, `diag.log` está en `%LOCALAPPDATA%\LOL-E\cache\`; para historial y partidas usar los archivos por cuenta
  (`history_<puuid>.json`, `games_<puuid>.json`). El cliente se puede leer con `core.LCU(*core.find_client(core.load_conf()))`.
- La carpeta temporal de la sesión de Claude no sobrevive: lo que sirva más de una vez va a `herramientas/`.

## 8. Siguiente trabajo

1. Implementar la pantalla en partida decidida el 04/12 (franja única estilo A/B, contenido de C, sin los diez; ver sección 2). Estado guardado: todo en local sin commit, candidato a 1.36.9 (publicada: 1.36.8); falta comprobar_todo y que el usuario diga «publica».
2. Selección en blanco: se vio al empezar (1.34.1) y a 23 s del final (1.34.0); medir con fotos seguidas.
3. Nunca vistos en real: envío automático de runas, corrección del rival en partida, «‹ Volver al resumen».
4. Publicado en la 1.35.0: salto visual aprobado (le gustó este tipo de mejora; candidatas siguientes: partida en vivo, resumen final, Inicio), tienda que no
   se atasca (`shopping.PARKED`, `ui_live.NextSteps`) y ajustes en estrecho. En ventana estrecha, `team_bars` alarga un poco la tarjeta de turno.
5. Pendiente: ver en partida lo de la 1.35.0; medir la selección en blanco al empezar. Meta de Lolalytics caído (error 526) la tarde del 30/11: comprobar que volvió.
6. Pendiente de su decisión: registro en Riot. Resto en `docs/PLAN_DE_FUTURO.md`.

## 9. Registro de actualizaciones de este documento

- 01/12/2026 (noche, 2): 1.36.1 observada en una Solo/Dúo (sin commit).
- 01/12/2026 (noche): 1.36.1 publicada y verificada tras dos partidas observadas.
- 01/12/2026 (tarde): 1.36.0 observada en una Solo/Dúo; tres arreglos pendientes (sin commit).
- 01/12/2026: 1.36.0 publicada y verificada (enfoque visual en partida y resumen).
- 30/11/2026 (última): 1.35.1 publicada y verificada.
- 30/11/2026 (final): 1.35.0 observada en una Solo/Dúo; anotado (sin commit).
- 30/11/2026 (noche): flexible observada, arreglos y 1.35.0 publicada.
- 30/11/2026 (tarde): arreglos en estrecho y práctica; propuestas visuales en local; el usuario eligió el mismo día y quedaron aplicadas. Comprobación completa (comprobar_todo) en verde con las propuestas apagadas.
- 30/11/2026 (cierre): 1.34.1 publicada y comprobada sin partida; anotado lo pendiente.
- 30/11/2026: dos partidas observadas con la 1.34.0; 1.34.1 con sus arreglos.
- 29/11/2026 (noche, 2): 1.34.0 (publicada: hechizos con botón, selección que se abre sola, prototipos sin nombre de invocador).
- 29/11/2026 (noche): puesto al día para una conversación nueva (estado y reglas resumidos, detalle movido al historial, `vigia.py` y `foto_ventana.py`).
- 29/11/2026 (tarde): publicada la 1.33.2 (consejos según línea y campeón, más recomendaciones).
- 29/11/2026: dos partidas reales observadas; preparada y publicada la 1.33.1.
- 27/11/2026: preparada y publicada la 1.33.0 (tarjeta del dúo, runas automáticas opcionales, volver al resumen y arreglos).
- 13/11/2026 (noche, 3): «Siguiente objeto» en vivo (`shopping.py`), pie sin «Cargando…», demo ARAM en `comprobar_todo`.
- 13/11/2026 (noche, 2): partida en vivo ampliada (rival directo), comparación con tu media, corrección del cierre tras esquivar, escenarios del bucle; plan y
  estado al día.
- 13/11/2026 (noche): reorganizado en capas (este archivo + `PLAN_DE_FUTURO.md` + `HISTORIAL_DE_SESIONES.md` + `herramientas/estado.py`); añadidas pruebas de
  frescura de documentos. Estado: 1.22.15 publicada.
- 13/11/2026 (tarde): 1.22.5 a 1.22.10 publicadas (actualizador, certificados, regla de líneas v2, recálculo de partidas antiguas). Ver el historial.
- 12/11/2026: auditoría visual, textos, etapa 1 (historial por cuenta, diagnóstico, cliente falso), rendimiento. Ver el historial.

## Visto en real con la 1.36.12 (partida de Flexible, grupo de 3)

- Funcionó: orden de la selección (recomendaciones sin bajar), badge «Tu grupo» con grupo de 3, tira «Tú contra» en verde y rojo, marca del 50 %, aviso de ventana (3 veces), compra que sigue el progreso, análisis final con resultado, a mejorar, lo mejor y frente a tu media.
- No visto: aviso de volver a base (no se dio el caso) y pistas de la primera vez.
- Por pulir: «Twisted F» cortado en «Suben este parche»; la píldora de estado se vio rota una vez a medio repintar.
- En local, SIN publicar (para 1.36.13): icono del campeón en el Aleatorizador (ahora se descarga si falta) y filtro de objetos del sorteo a los que se venden en la Grieta (campo «sr» en items.py, SCHEMA 5).
- También en local para 1.36.13: nombres sin cortar en «Suben este parche» (hasta 12 letras) y atajo «Tu trío»/«Tu grupo» en vez de «Tu dúo» cuando vais más de dos. 377 tests OK.
- Mapa de uso local (uso.py, ui_uso.py, Ajustes › «Apuntar qué pantallas uso» y «Ver mi mapa de uso»): contadores de tiempo y aperturas por pantalla y momento en cache/uso.json; solo local, se copia a mano. Arreglado además un fallo de la 1.36.12: la vista rápida no abría (colores de la paleta sin resolver en Tk sencillo). 382 tests OK.

## Calibración de la puntuación (05/12/2026, auditoría de un especialista; local, sin publicar)

- Meta: `META_K` 1500→350 con K según muestra (`meta_k`: 120/150/340/400) y centro que baja hasta 44 con pocas partidas (`meta_adjust`). Medido con la tabla pública de Lolalytics (Bayes empírico); la tabla real bajaba hasta 36, se usó la mitad por ser un solo parche.
- Victorias propias: `winrate_prior` 4→15 (rango hasta 60) y se suaviza hacia la mitad entre 50 % y tu media (`player_mean`); la puntuación sigue midiéndose contra 50 %.
- Contra el rival: modelo jerárquico (`kc`=8): 1/1 vale ≈ +0,3 en vez de +1,0 y no duplica tus victorias.
- Equipo: tanque graduado por aliados elegidos (sin el escalón en 3) y daño graduado (0–1) ponderado por el daño de cada aliado; sin el umbral `|bal|>1`.
- ARAM: maestría con raíz como en la Grieta. Pesos: winrate +0,5 en los tres preajustes.
- NO hecho (criterio de diseño, decidir con el usuario): unificar escalas meta/victorias propias (1 punto de meta pesa ~7 veces uno propio), doble recuento de tanque y de daño con `synergy`, «elección flexible» dentro de `comp`, maestría máxima por línea, meta /5.
- Para calibrar de verdad falta registrar por selección (local, sin telemetría): top recomendado con sus `parts`, lo elegido y el resultado. Hoy no se guarda. Con ≥300 selecciones se podría ajustar una regresión logística.
- 1.36.13 PUBLICADA (05/12/2026): puntuación calibrada, reclog.py (registro local de selecciones; frase en Historial con ≥10 resultados), mapa de uso, vista rápida arreglada. Sin ver aún en partida real: registro de selecciones, mapa de uso, puntuación nueva, aviso de volver a base y pistas.
- 1.36.14 (05/12/2026): arregla que el mapa de uso y la vista rápida se abrieran en blanco (el color se resuelve con `ui.kit.hexm`; las pruebas imitan la ventana real), icono del Aleatorizador que repinta al llegar, clases en español.
- 1.36.15 (05/12/2026): botas que se compran (shopping.base_boots; la mejora solo en central), globo único de objetos (itemtext.py, items SCHEMA 6 con s y p) e icono del Aleatorizador (borde de la paleta resuelto en ui_kit.icon).
- En local, sin publicar (para 1.36.16): la tarjeta «Suben este parche» de Inicio tiene chips para ver las cinco líneas (la tuya marcada con ●); PatchRisers.sel/choose/lane_picker. 408 tests OK.
- 1.36.16 (05/12/2026): ARAM sin objetivos de la Grieta ni aviso de visión (ui_live), sin «sin línea asignada» (ui_game) y chips de línea en «Suben este parche» (ui_sections.PatchRisers). 408 pruebas.

### Sin publicar (para 1.36.16), tras vigilar un ARAM Mayhem
- En ARAM la barra «En vivo» solo cuenta torres e inhibidores (sin dragón, Heraldo, larvas ni Barón) y no sale el aviso de visión baja (`ui_live.py`). 408 tests OK.
- Visto bien en ARAM: selección con build de op.gg, botas normales, análisis final con premios. «Volver a base» ya solo sale en la Grieta (en ARAM no se puede volver; Mayhem tiene alguna mejora que sí, pero el consejo no aplica). «sin línea asignada» ya no sale en ARAM. Sin verificar: la barra de daño rival «100 % mágico» (puede ser real si los rivales eran todos AP).

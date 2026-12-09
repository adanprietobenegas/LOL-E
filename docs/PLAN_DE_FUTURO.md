# LOL-E · Plan de futuro

Actualizado el 09/12/2026 (versión del código 1.38.0; el cuerpo del plan se escribió en noviembre y se tacha por partes: lo último hecho está en `docs/CONTINUAR.md` §2 y §9). Sustituye a `HOJA_DE_RUTA.md` y a `ESTADO_Y_PENDIENTES.md`. Lo que ya está hecho
está en `docs/HISTORIAL_DE_SESIONES.md`; el estado de hoy, en `docs/CONTINUAR.md`. **Este plan se revisa al terminar cada fase: tacha lo
hecho (con la versión) y reordena lo demás.** No es un compromiso de fechas.

> 30/11/2026, 1.34.1: A2 y la apertura sola de la selección, vistos en real con la 1.34.0. Por ver: los arreglos de la 1.34.1.
>
> 29/11/2026, 1.34.0: hechos **A2** (hechizos con botón) y abrir la selección sola desde otra pestaña. Pendiente verlos en real.

## Al día a 29/11/2026 (versión 1.33.2)

Hechos A1, A3, A4, A5 y A6, además de lo visto en tres partidas reales (1.33.0 a 1.33.2). Sin hacer: **A2** (hechizos, falta su aprobación);
abrir la selección sola desde otra pestaña (sin decidir); objetivo de jungla cuando haya muestra; registro en Riot.

## Análisis del 26/11/2026 (versión 1.31.0) — lo vigente

Sale de la primera clasificatoria observada, de las pruebas de runas contra el cliente real y de revisar el código. **Sustituye a las tablas
P0–P1 de más abajo**, que quedan como registro (casi todo está hecho). Se usan las mismas claves de impacto, esfuerzo y riesgo.

### Primero: cerrar lo publicado sin ver en una partida
| Qué | Cómo se comprueba |
|---|---|
| Botón «Enviar runas al cliente» pulsado en una selección | El cliente queda con la página «LOL-E · campeón» seleccionada |
| Jugador que el cliente no entrega (completado con la API en vivo) | Salen los 10; línea «9 leídos» en `diag.log` |
| Sin marcador en vivo al acabar; objetivo que caduca; recomendaciones plegadas | A ojo, en una partida |
| Política de Riot sobre escribir runas y registro de la app en el portal de desarrolladores | Antes de que la use más gente (ver `INFORME_COMERCIALIZACION.md`) |

### Siguiente: lo que se nota en cada partida
| # | Qué | Por qué | Impacto | Esfuerzo | Riesgo | Decide el usuario |
|---|---|---|---|---|---|---|
| A1 | ~~**Analizar en segundo plano las últimas clasificatorias**~~ HECHO el 27/11/2026 sin publicar (`backfill.py`), probado con el cliente real; falta verlo en la app instalada | El objetivo y los patrones piden 8+ partidas analizadas y hoy solo se analizan las que acaban con LOL-E abierto: un recién instalado (el compañero) tarda días en tener nada | A | S–M | b (solo lee) | No hace falta |
| A2 | **Hechizos junto a las runas** (`my-selection`), con un botón | Hoy se ponen a mano. Hay que respetar en qué tecla llevas Destello | M | S | m (escribe en la selección) | Sí |
| A3 | **Enviar runas solas al bloquear** (interruptor, apagado de serie) | Como el de objetos; el botón ya está probado | M | S | m | Sí |
| A4 | ~~**Tu historial contra el rival de línea**~~ HECHO el 27/11/2026 sin publicar (`rivals.py`) | Es el dato que ninguna web tiene; ya está guardado | A | M | b | No |
| A5 | ~~**Cierre de partida en 10 segundos**~~ HECHO el 27/11/2026 sin publicar (combinada B/C) | El análisis es largo para leerlo entre dos colas | M | M | b | Maqueta primero |
| A6 | ~~**Ficha del dúo habitual**~~ HECHO el 27/11/2026 sin publicar (`duo.py`); queda por líneas | Se juega en dúo; «Juntos 3V 2D» se queda corto | M | M | b | No |

### Calidad de fondo
| # | Qué | Impacto | Esfuerzo | Riesgo |
|---|---|---|---|---|
| B1 | **Peso por antigüedad en las recomendaciones** (hoy una partida de hace un año cuenta como la de ayer) | M | S | m (cambia puntuaciones: enseñar antes y después) |
| B2 | **Avisar en el registro de lo que se pinta mal sin dar error** (huecos, bloques que quedan de la partida anterior): pasos de captura para cada fase real | M | M | b |
| B3 | **Partir `lol_advisor.py` y `ui_sections.py`** y convertir el bucle principal en una máquina de estados (los fallos de la ranked eran de estados) | B | L | a |
| B4 | Instalador firmado, idiomas (`INFORME_IDIOMAS.md`) y comercialización: solo si se quiere abrir a más gente | M | L | m |

Medido hoy y **sin problema** (no tocar): pintar Inicio lee 220 partidas en 2 ms y calcula el patrón en 6 ms.

Se mantiene «Qué NO hacer». Se añade: ni aceptar partida, ni elegir, ni banear automáticamente.

## Revisión del 27/11/2026 (sin publicar)

- **A2** (hechizos) sigue pendiente de tu aprobación. **A3** (runas solas) está hecho, igual que el envío de objetos en segundo plano.
- **B1 (peso por antigüedad): no compensa ahora.** Medido con el historial real: lo guardado abarca unos 50 días y las recomendaciones usan sobre
  todo la temporada de op.gg, que no trae fechas. Con vida media de 60, 120 o 240 días no cambia el orden en ninguna línea y la mayor diferencia es
  de 0,15 puntos. Volver a medirlo cuando haya un año de partidas.
- **Riot:** hay que registrar el producto; el borrador está en `RIOT_REGISTRO.md`. Preguntar por el envío automático antes de darlo a más gente.

## Cómo leerlo

- **P0** ahora · **P1** próximas 1–3 semanas · **P2** 1–3 meses · **P3** ideas a explorar.
- **Impacto**: A (se nota cada partida) · M (se nota a menudo) · B (mejora de fondo o puntual).
- **Esfuerzo**, en sesiones de trabajo (una conversación larga ≈ una sesión): S (< 1) · M (1–2) · L (3 o más).
- **Riesgo**: b / m / a de romper algo que ya funciona o de depender de algo que no controlamos.
- **Validar**: cómo se sabe que está bien. Casi todo lo «en partida» solo se puede validar jugando: eso es el cuello de botella real.

## Principios (ya vigentes; no se discuten sin motivo)

1. Un dato equivocado es peor que un dato ausente: si no se sabe, no se muestra (por eso hay líneas vacías y «orientativo»).
2. Los fallos se ven y quedan en el registro (`diag.log`, `error.log`); nada de `except: pass` en lecturas del cliente.
3. Dos ritmos: en selección y partida, decidir en segundos; en consulta (Repertorio, Historial, Enfrentamiento), explorar con calma.
4. Síntesis antes que cantidad: una frase con la conclusión, el detalle plegado.
5. Honestidad sobre lo no probado: se dice en las notas de cada versión.
6. Nada que dé ventaja que el propio juego no muestre: solo lo que el cliente y la API local ya enseñan (ver «Qué no hacer»).

## P0 · Ahora (esta semana)

| # | Qué | Impacto | Esfuerzo | Riesgo | Validar |
|---|---|---|---|---|---|
| 0.1 | **Publicar la 1.22.11** (Repertorio con pestaña, corrección del interbloqueo, partida en vivo) | A | S | b | `publicar.py`; que el usuario se actualice y use la pestaña |
| 0.2 | **Ver el bloque en vivo en una partida real** y ajustar: nombres de eventos de dragón/barón/heraldo, quién los mata, `position` en la Grieta, tiempos de refresco | A | S | m | Capturar la ventana con `PrintWindow` durante una partida; `diag.log` sin errores |
| 0.3 | Confirmar en la instalación del usuario la 1.22.10: líneas recalculadas, Repertorio/Historial sin toplanes como jungla | A | S | b | `estado.py` + su `diag.log`; mirar su pantalla |
| 0.4 | **Compañero a quien «no le salen» los jugadores**: conseguir su informe de diagnóstico | M | S | b | La línea «Jugadores de la partida …» del informe |

## P1 · Próximas 1–3 semanas (valor en partida y en consulta)

| # | Qué | Impacto | Esfuerzo | Riesgo | Validar |
|---|---|---|---|---|---|
| 1.1 | ~~**«Puedes comprar…»**~~ HECHO en `main` (`shopping.py`): siguiente objeto de tu build y lo que te falta restando componentes. Falta verlo en una partida real y el aviso con sonido al poder comprarlo ya está (`GUI.buy_alert`, ajuste `buy_alert`) | A | S | b | Una partida real |
| 1.2 | ~~**Objeto según lo que llevan los rivales**~~ HECHO en `main` sin publicar (`shopping.counter_item`, línea en el bloque en vivo): UN objeto de la cantera de tu campeón, penetración si acumulan una defensa o defensa contra su daño dominante; solo con 2.500+ de oro rival. Falta verlo en partida real y ligarlo a «Situaciones» (heridas graves, tenacidad) | A | M | m | Partidas reales; que el consejo cambie con la partida |
| 1.3 | **Temporizadores de objetivos**: HECHO en `main` el Barón (20:00, 6 min) y las larvas del Vacío (8:00–14:45, confirmado en la wiki) como «estimado» (`live.timers`); también el dragón elemental (5:00 y 5 min, wiki «Dragon pit»); FALTAN heraldo e inhibidores: confirmar antes de mostrar. Original: (dragón, barón, heraldo, inhibidores) a partir de los eventos. **Verificar los tiempos de reaparición del parche actual antes de mostrarlos**; mostrarlos como «estimado» | A | M | m | Comparar con el reloj del juego en 2–3 partidas |
| 1.4 | ~~**Resumen de la partida al terminar, comparado contigo**~~ HECHO en `main` (KDA y farmeo frente a tu media con ese campeón). Daño por minuto y visión por minuto añadidos en `main` (visión solo en la Grieta) | M | S | b | Con partidas guardadas |
| 1.5 | ~~**Gráfico de PL/rango en el tiempo**~~ REHECHO en `main` sin publicar (`lpseries.py` + `ui_lp.py`: fechas, rango real, filtros por tramo y cola, cuadro al pasar el ratón, fotos diarias de op.gg). Falta: marcas de subida/bajada de división y ver el historial real | M | M | b | Con el `lp.json` real del usuario |
| 1.6 | ~~**Repertorio: «qué aprender»**~~ HECHO en `main` sin publicar (`learn.py`, tarjeta en Repertorio): si una línea con 8+ partidas depende ≥70 % de un campeón, propone hasta 3 que ya tienes con buena tasa en el parche (Lolalytics). Falta: huecos por rivales difíciles y por línea nunca jugada | M | M | m | El usuario decide si le sirve; con su historial real |
| 1.7 | Mejorar la **jerarquía de la pantalla de selección** (la recomendación y sus alternativas arriba; lo demás plegado) a partir de lo que el usuario vea en partida real | M | M | b | Capturas y uso real |
| 1.8 | ~~**Rival de línea en directo**~~ HECHO en `main` (`live.duel`): nivel, objetos y marcador frente a él. Falta verlo en una partida real | M | S | b | Una partida real |

## P2 · 1–3 meses (calidad de fondo)

| # | Qué | Impacto | Esfuerzo | Riesgo | Validar |
|---|---|---|---|---|---|
| 2.1 | **Rendimiento del pintado**: repintar una sección cuesta ~300 ms porque Tk recalcula toda la página. Menos widgets por pantalla (widgets ligeros de Tk, construcción incremental, listas virtualizadas) | M | L | m | `tiempos.py` antes/después; objetivo: selección < 400 ms |
| 2.2 | **Partir `lol_advisor.py` (~1.600 líneas) y `ui_sections.py` (~1.700)**: configuración, cliente, lectura de datos, motor y bucle por separado; bucle principal como máquina de estados (hoy ~15 variables sueltas) | B | L | a | La batería actual (pruebas + `comprobar_todo.py` + `prueba_cliente_real.py`) debe seguir en verde en cada paso |
| 2.3 | ~~**Robustez de las fuentes externas**~~ HECHO en `main` sin publicar: sin red, build, meta, op.gg (builds y tendencias) usan lo último guardado, marcado; Lolalytics con otro formato da un aviso claro; el meta rechaza tasas fuera de escala; el puesto de op.gg no se borra si la página lo pierde. Falta solo mirar de vez en cuando que las fuentes no hayan cambiado (`prueba_cliente_real.py`) | A | M | m | Pruebas con red simulada (hechas) |
| 2.4 | **Escala visual única** (tipografía hecha; falta el espaciado: 17 valores distintos en el código) y pulido del tema claro | B | M | b | Capturas antes/después que el usuario apruebe |
| 2.5 | **Rediseño de navegación** (`docs/rediseno/prototipo_v2.html`). El usuario decide; ya se hizo el cambio puntual del Repertorio | M | L | m | Prototipo revisado por el usuario antes de tocar código |
| 2.6 | **Instalador firmado** (certificado de firma de código) o, al menos, reputación en SmartScreen: hoy algunos antivirus protestan | M | M | b | Instalar en un PC limpio |
| 2.7 | **Cliente falso: más casos del bucle**. HECHO en `main`: esquivar, caída del cliente, ARAM/Arena, reconexión, cuenta desconocida, sesiones raras (encontró un fallo real al esquivar). HECHO también el remake (`history.is_remake`: no se espera un cambio de PL que no llegará ni se guarda variación). Falta: cola de dos fases, respuestas grabadas y anonimizadas a mano | B | M | b | Pruebas del bucle |
| 2.8 | ~~**Informe de diagnóstico con un clic** más completo~~ HECHO en `main` sin publicar (`lol_advisor.health_lines`: esquema, partidas con línea de regla antigua o sin línea, PL guardados, edad del meta y de las builds, ajustes relevantes). Guía de «qué enviar» en la nota del botón (Ajustes) | M | S | b | Un compañero lo usa |

## P3 · Ideas a explorar (sin prometer)

- **Guías de campeón y de cruces escritas a mano** (idea del usuario, 09/12/2026; **PILOTO en local, sin publicar**: `guias.py`, `assets/guias/Urgot.json`, ver CONTINUAR §9). Modelo del formato: la guía de Urgot de GoliathGames en Mobafire (valoración, runas con variantes, objetos con su porqué, plan por tramos de nivel y una ficha por cruce con 3-5 consejos). Lo que aporta frente a Lolalytics/op.gg es el porqué y el qué hacer en cada tramo. Reglas: solo el formato, nunca su texto (repositorio público); sin ficha no se enseña nada; «borrador» hasta que lo valide quien conoce el campeón (hoy solo Urgot, el usuario). Siguientes pasos: validar Urgot, pintarla en la app y crecer solo donde haya quien valide; los datos medibles (porcentajes, runas y objetos más usados) siguen viniendo de las fuentes estadísticas.
- **Sonidos propios para cada objetivo y para «objeto completado»** (idea del usuario, 07/12/2026; **HECHO y PUBLICADO en la 1.38.0** (08-09/12/2026); oído en partida real: el «objeto completado» suena varias veces por partida, los de Barón, dragón y larvas siguen sin oírse en una Grieta real: `avisos.py`, ver CONTINUAR §8.12. Lo que sigue es la propuesta original). Hoy los avisos de objetivo (Barón, dragón, Heraldo y
  larvas, a 30 s de que salgan) suenan **todos igual** («Arpegio», `gui_vivo.objective_alert`) y el de «puedes pagar el siguiente objeto» es «Cristal» (`gui_vivo.buy_alert`); los sonidos
  son tonos sintetizados (`sounds.SOUNDS`, `sounds.play_alert`) y las fases de la selección ya admiten un `.wav` propio por fase (`phase_sounds`). Lo que se quiere: que se **distinga
  de oído** qué objetivo viene (sin mirar la pantalla) y cuándo se completa un objeto, con **sonidos por defecto más representativos** y, si encaja, elegibles en Ajustes como los de la
  selección.
  A investigar: (1) qué objetivos merecen sonido propio (¿dragón de cada tipo y Dragón Anciano aparte? ¿Barón y Heraldo con timbres muy distintos? ¿larvas más discreto?) y cuáles se confunden hoy;
  (2) timbres distinguibles con tonos sintéticos (grave/agudo, número de notas, ritmo) frente a incluir archivos `.wav` propios del proyecto, sin copiar sonidos del juego (derechos de Riot) y
  de pocos KB para no engordar el instalador; (3) un sonido de «objeto completado» que no se confunda con el de «puedes comprar» (hoy son dos momentos: poder pagarlo y tenerlo hecho);
  (4) que no molesten ni se pisen con los sonidos del propio juego ni con las voces del equipo (volumen relativo, duración corta, una sola vez por objetivo, ya garantizado);
  (5) ajustes: un interruptor por tipo de aviso y el sonido elegible, sin llenar la pantalla de Ajustes. Antes de tocar nada, mirar `ui_stats`/Ajustes y las pruebas de avisos
  (`en_vivo`: `TemporizadorDelBaron`, `AvisoDeCompra`).
  **Especialista recomendado: un diseñador de sonido / UX de audio** (qué timbres se distinguen en medio de una partida y cómo dar sonidos por defecto representativos), con apoyo de **un
  jugador/coach de LoL** (qué avisos importan de verdad y en qué momento) y una revisión de **accesibilidad** (personas con oído limitado o que juegan con sonido bajo: que el aviso no sea
  lo único, y que se pueda apagar cada uno). Esfuerzo estimado S–M; riesgo bajo (solo avisos locales); se prueba con el vigía en una partida real.

- **Hecho el 14/11/2026, de las propuestas de los expertos** (ver `HISTORIAL_DE_SESIONES.md`): sesión y forma tras derrotas (`sesion.py`), patrón repetido en
  derrotas + objetivo + evaluación (`patrones.py`), picos del rival en vivo (retirados el 26/11/2026 por las normas de terceros), rango estimado hacia atrás (`lpseries.estimate`).
  Siguen sin hacer: mapa de dónde mueres (necesita la posición de las muertes de la línea de tiempo), analizar el historial en segundo plano para
  tener más partidas con las que sacar patrones, y un resumen tipo «Wrapped» de fin de temporada.

- **Parche: siguientes pasos** (17/11/2026, tras la primera versión de la pantalla «Parche»):
  1. **Nueva build por parche**: para los campeones tocados o con más cambio de uso, comparar las 3 primeras piezas y las runas del parche con las del anterior (la
     página de builds de Lolalytics acepta `patch=`; el analizador de `builds.py` es el que habría que reutilizar). Esfuerzo M–L por el volumen de peticiones.
  2. **«Cómo te fue antes y después»**: con tu historial, comparar tus victorias con un campeón tocado antes y después del parche (muestra pequeña: avisarla). S–M.
  3. **Fotos diarias del parche**: ya se guardan si LOL-E está abierto; mostrar una pequeña gráfica de la evolución de un campeón (victorias y uso por día). M.
  4. **Elo a elegir** en Estadísticas (hoy el tuyo y superiores) y filtro de región. S.
  5. **Aviso al salir un parche** con la lista de «tus campeones» tocados (hoy solo el punto de la barra). S.
  6. **Mismo aviso de parche en Enfrentamiento y en el análisis de partida**. S.
  7. **Leer los parches con una prueba viva**: un paso opcional en `comprobar_todo` que descargue la última nota y compruebe que se reconoce (hoy solo hay pruebas con HTML de ejemplo);
     avisaría el día que Riot cambie su web. S.
- **Robustez del bucle principal** (auditoría de 22/11/2026): HECHO todo en `main` sin publicar, con pruebas en el cliente falso (`fallos=`, `sin_historial=`, `caidas=`): fase
  «ChampSelect» visible; plan «game» cerrado al entrar en otra cola; un 5xx puntual no acaba la selección (se pide una segunda lectura sin sesión y una fase desconocida conserva la anterior);
  partida ya empezada al abrir LOL-E o al volver el cliente se analiza al terminar (con 3 esperas; TFT y personalizadas no); agotadas las esperas no se analiza otra partida; un fallo de red
  no pierde el cierre pendiente; una selección nueva no borra el cierre de la anterior ni pisa su rango de antes; al caer el cliente en la selección se reinicia su estado; reconectar en
  plena partida no borra el marcador. Sin ver con un cliente real: mirar `diag.log` («en marcha sin haber visto su selección», «no aparece en el historial»).
- **Integridad de los datos del usuario** (auditoría de 22/11/2026): HECHO `safeio.py` (escritura atómica con `fsync`, temporal único y cerrojo; lectura que aparta lo dañado como
  `.corrupt-FECHA` y distingue «no existe» / «dañado» / «no se puede leer ahora») en historial, `lp.json`, `games_*.json`, ajustes y fotos de rango. HECHO también: fotos de op.gg por perfil (`snaps_path`) y `patrones` solo con las partidas de la cuenta actual. HECHO (22/11/2026, sin publicar): copia diaria `.bak` de `lp.json`, ajustes y fotos de rango (`safeio.write(..., daily_backup=True)`) y recuperación automática desde ella si el archivo se daña (`safeio.read`). HECHO también: fotos de op.gg con la fecha LOCAL (las guardadas con fecha UTC se fusionan sin duplicar); las migraciones de historial ya COPIAN (no mueven) los archivos antiguos, así que no necesitan `.bak`; el aviso de actualización incompleta ya existe (1.23.0). PENDIENTE (bajo): `.bak` de `games_*.json`
  y poda de `cache/analysis`. Los archivos de caché de red no se tocan: se vuelven a bajar.
- **Fuentes externas** (auditoría de 22/11/2026): HECHO nombres con apóstrofo o «&» en contrarrestos (Cho'Gath, Kai'Sa, Nunu…: `matchups.norm` y `unescape`), `RETRY` sin definir en
  `ui_opp` (un `
` dentro de un comentario rompía el selector de rival tras un error de datos), freno de reintentos en builds y guías (5 min), archivo temporal único en op.gg y ARAM,
  `matchups.load` con reserva si la fuente falla (y 404 ≠ 429/5xx), builds que se refrescan cada 6 h en sesión larga. HECHO también: meta que exige 10+ filas por línea y tendencias parciales con caché de 30 min, meta y tendencias que se vuelven a mirar cada 6 h fuera de cola, enfrentamiento con margen de error ("favorable" solo si el margen no cruza el 50 %) y reintento a los 90 s. PENDIENTE (menor): runas vacías cacheadas, `minor=1` en cambio de temporada, Meraki sin refrescar con campeón nuevo, `safeio` en las cachés de red, meta global con pocos datos en el primer día de parche (encoger hacia 50).
- **Bloque en vivo** (auditoría de 22/11/2026): HECHO bucle de iconos de mejoras (Mayhem/ARAM) que repintaba sin fin, plan de otro campeón aplicado a la partida, repintado cada 10 s con la
  pestaña Análisis abierta, «tú» duplicado con nombres iguales y distinta etiqueta, temporizador del dragón con 2-2 (el alma es 4 de un equipo), reloj de la banda sin adelantarse más de 12 s ni
  seguir con datos de hace 30 s, primera lectura reintentada a los 3 s y mejoras solo si cambian. Revisado el 08/12/2026: `patrones` en el hilo de Tk
  cuesta ~40 ms con 80 partidas y ya se precarga aparte (no se toca); los avisos de un `LiveView` recreado se recalculan de la lectura y lo que saltas se guarda en el módulo (nada se pierde).
  PENDIENTE (menor): `catalog()` con cerrojo durante la red, rótulo «sin datos desde hace X s» en la tira.
- **Motor de recomendaciones** (auditoría de 22/11/2026): HECHO el motor ya no recorta a 36 candidatos antes de los filtros de la pantalla, las listas «Contra tu rival» / «Ventaja» y
  la tarjeta de contrarrestos excluyen baneados y ya elegidos, los remakes no cuentan como derrota en ninguna estadística, «te falta un tanque» solo con 3+ aliados, los bonos de
  composición pesan según el preset, y el «has jugado bastante» del rol cuenta partidas de ESE rol. HECHO también (22/11, con pruebas `PuntuacionAjustada`): el registro del rol se suaviza hacia el RESTO de partidas del campeón (no hacia 50 ni contando dos veces las del rol), meta
  encogido por muestra (`META_K` = 1500), sinergia de dúo con la línea ASIGNADA del aliado, motivo de sinergia positivo («Os ha ido bien juntos (3/3)» si solo hay reglas negativas), bans solo de
  tu línea (`P["oppr"]`), maestría con raíz, y diferencias de sesión (`sesion.clearly_higher`) solo si superan el azar. PENDIENTE: recencia (partidas de hace un año pesan igual), ARAM sin
  intercambios ni propiedad, `lane_share_min` por defecto (2 %), prior de «Mis campeones»/`counter` ligado al parámetro `winrate_prior`.
- **Actualización y empaquetado** (auditoría de 22/11/2026): HECHO `LOL-E.exe --autotest` (importa todos los módulos de `AUTOTEST_MODULES`, mira recursos, certificados y Tk) que
  `publicar.py` ejecuta sobre el exe construido antes de dar nada por publicable; `--verificar` baja de verdad el instalador y comprueba su huella; la descarga va a un `.part` único, se
  comprueba contra el archivo en disco y que no se cortó; no se instala con cola/selección/partida/cierre de partida (se mira otra vez al terminar de bajar; el botón manual avisa);
  si no se puede lanzar el instalador la app sigue abierta y lo dice; un solo reintento pendiente; versión con formato X.Y.Z exigido al publicar; mensajes de error menos engañosos.
  HECHO después: aviso al arrancar si una actualización no se completó (1.23.0), copia de seguridad antes de migrar (`migraciones.py`, 08/12/2026, publicada en la 1.38.0) y `build_release.py` solo
  sustituye `release/` cuando todo ha salido bien (08/12/2026).
- **Saber desde dónde se usa LOL-E** (22/11/2026): HECHO el código (`stats.py`, `ui_stats.py`, `servidor/`; ver CONTINUAR), voluntario y anónimo. Desplegado y PUBLICADO en la 1.24.0 (el Worker funciona con `STATS_URL`; comprobado en la documentación el 08/12/2026). Lo de GitHub sigue en `herramientas/usuarios.py` (sin países). PENDIENTE: mirar el panel de vez en cuando con usuarios reales.
- **Coaching con IA**: un resumen en lenguaje natural de la partida o de tu semana. Pide decidir dónde corre el modelo, clave de API o coste, y
  qué datos salen del PC (privacidad). Esfuerzo L, riesgo a. Solo si el usuario lo quiere y con consentimiento claro.
  **Mirado el 08/12/2026 cómo hacerlo gratis (aparcado, sin hacer).** Una clave metida en la app no vale (el código es público: la gastaría cualquiera): cada uno pondría la suya. Camino propuesto: (1) botón «Copiar resumen» sin nombres de nadie, para pegarlo en el chat que se quiera y ver si el consejo vale la pena; (2) botón dentro de la app con una clave gratuita de **Groq** puesta por cada usuario: sin tarjeta, su contrato (4.2) prohíbe entrenar con lo enviado y por defecto no lo guarda; unas 1.000 peticiones al día (hay avisos de terceros, sin confirmar en su web, de un recorte a 100 desde el 14/12/2026: sobra igual). Falta probar la calidad en español. Descartados: **Gemini gratis** (sus condiciones de 23/03/2026 solo permiten el plan de pago en apps ofrecidas a usuarios de Europa), **Mistral gratis** (entrena por defecto y no está claro que siga habiendo API gratis), **OpenRouter** (50 al día y la privacidad depende de quién sirva cada modelo). Otras: un modelo en el propio PC (gratis y privado, pero varios GB y peor en español) o un servidor propio en Cloudflare Workers AI (cuota diaria gratis sin clave para nadie, pero hay que desplegarlo, cualquiera podría agotar la cuota y los datos de otros pasarían por él). De pago, como referencia: Claude Haiku 5.5, del orden de mil resúmenes por dólar.
- **Varias cuentas**: el historial ya es por cuenta; falta una interfaz para ver/cambiar de cuenta y comparar. M. **08/12/2026: de momento no, pero la idea interesa** (ampliar la base que ya hay); volver a proponerla más adelante. Camino por pasos: primero solo el selector para mirar el historial de otra cuenta, y después la comparación lado a lado.
- **Fin de temporada**: DECIDIDO el 14/11/2026 hacerlo ya (sobrio, con captura para aprobar, exportable como imagen). Instalador firmado (2.6): más adelante. Idea original: (resumen estilo «Wrapped»: campeón del año, mejor racha, rango máximo). S–M, ideal para compartir.
- **Dúo/compañeros**: «Juntos 3V 2D» ya existe; ampliarlo a una ficha del dúo habitual (campeones, líneas, % juntos). M.
- **Otros idiomas y regiones**: hoy español (EUW). i18n de los textos y selección de región. L.
- **Compartir**: exportar el análisis o el repertorio como imagen. S–M.
- **Versión para otros sistemas**: hoy solo Windows (rutas del cliente, `PrintWindow`, instalador). L; solo si hay demanda real.

## Qué NO hacer

- **Superposición («overlay») dentro del juego**: riesgo con el anticheat y la política de terceros de Riot; la ventana de LOL-E es aparte (y
  puede ir siempre visible solo en selección). Antes de cualquier cosa que se acerque a eso, leer la política vigente de Riot.
- **Seguimiento de tiempos de recarga de hechizos o ultis rivales** u otra información que el propio juego no muestre al jugador.
- Reescribir en otra tecnología de interfaz mientras Tk dé lo que hace falta (el coste no compensa).
- Más temas visuales sin que nadie los pida: en la 1.38.0 se añadieron cuatro (Escarcha, Ciruela, Grafito, Salvia) con el botón ◐ porque un compañero no sabía que se podía cambiar el aspecto; ahora son 17 y no se añaden más hasta ver cuáles se usan.
- Lanzar varias tareas a la vez en la misma sesión (agota el límite de uso).
- Guardar o publicar datos de otros jugadores: lo guardado de depuración va sin nombres ni identificadores (ver `core.scrub`).

## Riesgos conocidos y cómo se mitigan

| Riesgo | Efecto | Mitigación actual / pendiente |
|---|---|---|
| Cambia el formato de Lolalytics u op.gg (HTML) | Builds o meta vacíos | Aviso en pantalla y caché; **pendiente 2.3** (validadores) |
| Cambia la API local del cliente o del juego | Lecturas vacías o líneas mal | `diag.log`, `soft_fail`, regla de líneas con señales múltiples; `validar_lineas.py` para revalidar |
| Valores del objeto de rol (1220, 1206…) son observados, no oficiales | Líneas mal deducidas si cambian | Se exige coherencia con otras señales; sin pistas la línea queda vacía; revalidar cada parche grande con `validar_lineas.py` |
| Certificados raíz de Windows incompletos | Fallos de red intermitentes | `install_certs()` (certifi) y `curl.exe` de reserva en el actualizador |
| Un cambio de interfaz pasa las pruebas pero falla al pintar | Pantalla rota | `comprobar_todo.py` recorre todas las pantallas; es obligatorio antes de publicar |
| Interbloqueos de Tk (hilos) | Ventana congelada | Recolector de basura solo en el hilo principal; vigilante `LOLE_VIGILA`; regla: nada de Tk fuera del hilo principal |
| Actualización automática rota en PC antiguos | PC atascados en una versión vieja | Corregido en la 1.22.5; los PC anteriores necesitan una instalación manual |
| Depender de una sola persona/sesión para el contexto | Se repite trabajo o se rompen reglas | `CONTINUAR.md` + `estado.py` + pruebas de frescura de documentos |

## Qué necesita decidir el usuario

1. ¿Publicar la 1.22.11 ya, o esperar a ver el bloque en vivo en una partida?
2. ~~¿Espaciado único de la interfaz?~~ DECIDIDO el 14/11/2026: sí, en todo, con capturas antes/después para que lo apruebe.
3. ¿Rendimiento del pintado ahora (P2.1, trabajo grande) o seguir con valor en partida (P1)?
4. ~~¿Rediseño de navegación (P2.5)?~~ DECIDIDO el 14/11/2026: prototipo primero; no se toca código hasta que lo apruebe.
5. ¿Hay interés en compartir LOL-E con más gente además de los compañeros? Eso sube la prioridad del instalador firmado (2.6), de las fuentes
   externas robustas (2.3) y de revisar la política de Riot.

## Cómo medir que va bien

- Cada versión pasa `comprobar_todo.py` y `prueba_cliente_real.py` en verde; el número de fallos que llegan a un compañero baja.
- Ninguna partida real queda con línea «jungla» sin Aplastar; los equipos con los cinco puestos distintos se mantienen por encima del 90 %.
- El tiempo de repintado de la selección baja de ~1 s a menos de 400 ms (P2.1).
- Cuando algo falla en un PC ajeno, el informe de diagnóstico basta para saber por qué sin pedir más.

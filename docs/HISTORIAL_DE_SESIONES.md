# LOL-E · Historial de las sesiones del 12 y 13/11/2026

Detalle de lo hecho y lo medido, por si hace falta. Lo que importa para seguir está en `CONTINUAR.md`.

## Auditoría visual (12/11/2026)

Capturas sin cliente de LoL: `python herramientas/capturas.py [ancho] [alto] [carpeta]` (monitor secundario; salen en
`herramientas/salida/`). Usa `cache/` y jugadores inventados; `LOLE_SOLO=10,13` limita a esas pantallas.

Corregido (publicado en la 1.22.2):
- Escala tipográfica única de 5 tamaños (10, 12, 14, 17, 22) en `ui_kit.py` (`TYPE`, `tsize`): `font()` y `tkf()`
  ajustan cualquier tamaño pedido al escalón más cercano. Antes había 13 tamaños distintos.
- Inicio: sin cliente, el título es «Abre League of Legends» y la pista va debajo (antes se montaba sobre el título).
- Textos cortados: «afinidad» en la vista Lista, nota de «Enviar al cliente», botón de build del rival, notas de
  Ajustes, «Clasificatorias de 5» en Historial; el rango de un jugador desaparecía si tenía varias etiquetas.
- Partida en ventana estrecha: con plan, primero tu campeón, rival y build; los 10 jugadores van al final (en ancho
  sigue el tablero plegable arriba).
- Selección: los filtros van plegados tras un botón «Filtros» con el resumen de lo activo al lado (se recuerda si
  los dejas abiertos, `folds.rec_filters`).
- «pestaña Datos» → «Datos (botón de arriba)»; «porcentaje» → «% de victorias» en el resumen de la recomendación.

Propuestas de estructura, aplicadas el 12/11/2026 con criterio propio (el usuario dio vía libre):
- Selección: las miniaturas de las otras opciones van justo bajo la imagen, antes de las pestañas.
- Selección › Resumen: fuera la cifra de afinidad repetida (queda en el anillo y la miniatura) y la etiqueta «2/3 victorias».
- ARAM: la imagen dice «Tu campeón actual» o «Mejor del banquillo para ti»; afinidad 0 (sin datos) se enseña como «—».
- Historial estrecho: «Campeones más jugados y modos» plegado tras un enlace (`folds.hist_more`); las partidas empiezan
  en la primera pantalla. En ancho no cambia.

Sin hacer:
- Escala de espaciado: definida (`SPACE` en `ui_kit.py`) pero el código existente usa 17 valores y no está migrado.

### Segunda pasada (12/11/2026): lo que faltaba por capturar

Revisado también: análisis de una partida guardada, subpestañas del inicio (Modos, Repertorio), «Contra rival»,
«Datos» desplegado, Ajustes entero, tema claro, interfaz al 130 %, modo compacto, looks Terminal y Papel, y 470 px.
Variantes: `LOLE_CONF='{"theme":"light","scale":1.3,"compact":true,"color_theme":"Terminal","style":"Brutal"}'`.

Corregido:
- Cabecera al 115–130 % o en ventana muy estrecha: «Conectado a LoL» salía cortado. Ahora se acorta a «Conectado» /
  «Sin cliente» y, por debajo de 460 px lógicos, queda solo el punto de color.
- «Restablecer filtros» cortado en estrecho → «Quitar filtros».
- Análisis: la quinta ficha de cifras («mitigaste…») se cortaba en estrecho.

Visto y sin defectos: tema claro, compacto, Terminal, Papel, Datos, Ajustes, Modos y Repertorio.

Pendiente de esta pasada:
- «Contra rival» sin datos repite dos frases que dicen lo mismo (es del punto 2, textos).
- Al 130 % en 560 px el deslizador de volumen queda reducido a su botón; funciona, pero es poco usable.

### Tercera pasada (12/11/2026)

Revisado: «Perfil completo» de un jugador (`LOLE_PERFIL=1`), Variantes y Situaciones de la build, Arena y Mayhem en
selección, ventana ancha con tema claro y con Terminal, análisis y build en ancho, y la escala 115 %.

Corregido:
- Build › Variantes: «Mayor % de victorias» se montaba sobre los iconos → «Más victorias»; en estrecho la tercera
  alternativa de cada objeto salía cortada (ahora se enseñan dos).
- Build › Situaciones: «1 tanques» → «1 tanque».
- Tablero ancho de jugadores: «Leyendo perfiles… 0 de 10» aunque ya hubiera perfiles leídos; ahora cuenta los que hay.

Sin defectos: perfil completo, Arena, Mayhem, claro y Terminal en ancho, 115 %, análisis en ancho.
Con esto la auditoría visual queda cerrada salvo las propuestas de estructura de arriba (decisión del usuario).
Nota de la herramienta: los pasos se ejecutan todos aunque `LOLE_SOLO` limite las capturas; en ancho «no encuentro el
botón Variantes» es esperado (ahí la build se ve en columnas, sin pestañas).

## Etapa 1 · Confianza en los datos (12/11/2026, publicada en la 1.22.4)

Hecho:
- Historial por cuenta: `history_<puuid>.json` y `games_<puuid>.json` (`history.hpath/gpath`, `history.ACCOUNT`).
  Los antiguos `history.json`/`games.json` se COPIAN (no se borran) a la primera cuenta cuyas partidas del cliente ya
  estén en ellos; queda anotado en `history_owner.json`. Otra cuenta empieza vacía. `account.json` recuerda la última
  cuenta para abrir sin cliente. Sin puuid no se guarda nada (antes iba al archivo común).
- Registro de diagnóstico `cache/diag.log` (`core.diag`): conexión, cuenta (8 caracteres), fases, selección, fin de
  partida, lecturas del historial y fallos del bucle. Se parte a ~400 KB. Sus últimas 30 líneas van en «Copiar informe
  de diagnóstico».
- Colas desconocidas: se apuntan una vez en el registro (`note_queue`).
- Cliente falso (`herramientas/cliente_falso.py`) y pruebas del bucle principal: cola → selección → partida → fin,
  arranque sin cuenta y dos cuentas en la misma carpeta. Las respuestas son inventadas con la forma del cliente
  real, no grabaciones.

Hecho después (13/11/2026, publicado en la 1.22.6):
- Los `except Exception: pass` de las lecturas del cliente en `lol_advisor.py` (11) y `players.py` (6) llaman ahora a
  `soft_fail(dónde)`: si el cliente no respondió, una línea en `diag.log`; si es un fallo del programa, la traza en
  `error.log`. Se dejaron tal cual los 7 que protegen al propio registro, la ventana única y la consola.
- Versión de los datos: `cache/schema.json` (`SCHEMA`, `MIGRATIONS`, `check_schema()` al arrancar). Es una versión de
  la carpeta entera, no un campo dentro de cada archivo: así una versión antigua de la app puede seguir leyéndolos.
- Cada arranque deja una línea «--- LOL-E x.y.z arranca ---» en `diag.log`.

Sin hacer de la etapa 1:
- (Descartado) Separar por cuenta los análisis guardados: van por identificador de partida, el historial ya es por
  cuenta y dos cuentas del mismo PC no pueden estar en la misma partida, así que no se pueden mezclar.
- El cliente falso usa respuestas inventadas; faltaría grabar las de una partida real.

Sin probar: la migración en la app instalada del usuario y el flujo con el cliente real. Antes de publicarlo conviene
que el usuario lo sepa: es la primera versión que cambia dónde se guarda su historial.

## Jugadores de la partida y punto 4 (12/11/2026, publicado en la 1.22.5)

Aclarado por el usuario: «la parte del profesor» es la sección tipo Porofessor, es decir, los perfiles de los 10
jugadores en la pestaña «Partida» (no el Asesor). Dos casos reales:
- En una partida suya (Flexible) faltaba un rival, el que llevaba Lee Sin. Causa probable, no confirmada con los datos
  de esa partida (el cliente ya no los daba al revisarlo): el tablero ancho repartía por línea en un diccionario y dos
  jugadores con la misma línea se pisaban. Arreglado con `ui_vs.lane_slots`: nadie se queda fuera.
- A un compañero «no le sale». Sin reproducir. Causas posibles que ya quedan cubiertas: jugaba ARAM u otro modo (ahí
  no se enseñaban jugadores: ahora salen en lista en todos los modos); o no los encontró, porque desde la 1.22.2 en
  ventana estrecha van al final (ahora hay un enlace «Ver los jugadores de la partida» que baja hasta ellos).
  Si sigue sin salirle, pedir su informe de diagnóstico: la línea «Jugadores de la partida …» dice cuántos se leyeron,
  cuántos con perfil oculto, sin campeón o sin línea, y si la cuenta era desconocida.

Punto 4:
- Etiquetas del tablero: «Primera vez con este campeón» solo si se leyeron sus maestrías y tiene 0 puntos (antes salía
  también cuando el cliente no daba la lista); «Le va bien/mal con él: 4V 1D» con 4 o más partidas recientes con ese
  campeón; «4 derrotas seguidas» en vez de «Racha -4»; «Juntos 3V 2D» en vez de «Juntos 5p · 3V».
- Análisis: una frase con la conclusión bajo la cabecera (`analysis.headline`), hecha con los mismos datos que los
  consejos.

Sin probar en una partida real.

## Rendimiento del pintado (12/11/2026, publicado en la 1.22.6)

Medir: `python herramientas/tiempos.py [ancho] [texto]` (mediana de 5 repintados por pantalla; con un texto, saca el
perfil de las acciones cuyo nombre lo contiene). Ventana de 560 px, sin partida en curso, en el PC del usuario:

| Acción | Antes | Después |
|---|---|---|
| Selección: repintar entera | 1360 ms | 1000 ms |
| Partida: repintar el plan | 1764 ms | 1316 ms |
| Partida: repintar el análisis | 1793 ms | 967 ms |
| Enfrentamiento: repintar con rival | 1836 ms | 1336 ms |
| Inicio, Historial, Datos, Ajustes | 60–420 ms | sin cambio apreciable |

Qué se quitó: recálculos completos de la ventana (`update_idletasks`) que no hacían falta.
- `Kit.reveal`: las secciones plegables que ya nacen abiertas no se animan ni miden su alto.
- `ui_kit.QuietMenu` y `calm()`: los menús desplegables y la barra de desplazamiento de CustomTkinter llamaban a
  `update_idletasks` en cada dibujo.

Lo que queda es el coste real de crear cientos de widgets de CustomTkinter (cada botón y marco dibuja sus formas en un
lienzo). Bajarlo más pide sustituirlos por widgets ligeros de Tk pantalla a pantalla, o no reconstruir lo que no cambia.
En la app real la selección se repinta sección a sección, así que el bloqueo percibido es menor que la cifra entera.
Las medidas son de la ventana de desarrollo, no de una partida real con LoL en marcha (ahí el PC va más justo).

## Prueba contra el cliente real (13/11/2026)

`python herramientas/prueba_cliente_real.py` con LoL abierto y fuera de partida: TODO BIEN. Cuenta reconocida, 200
partidas entregadas y reconocidas como suyas, historial antiguo (220) heredado sin pérdidas (233 al final), perfil,
182 maestrías y lectura de un jugador correctos, sin fallos registrados.

Hallazgo: al recién abrir el cliente, `owned-champions-minimal` contestó vacío en la primera lectura (0 campeones) y
después 257. Con la lista vacía la app trata todos los campeones como tuyos. Arreglado y publicado en la 1.22.7: se
apunta en el diagnóstico y el bucle reintenta cada 30 s hasta 12 veces mientras `owned` esté vacío.
Sigue sin probar el flujo de una partida completa con el cliente real.

## Pendiente inmediato

1. Rendimiento: repintar una sola sección pequeña cuesta ~300 ms aunque construirla sean 36 ms; el resto es el
   recálculo y redibujado de toda la página que hace Tk. Pide menos widgets por pantalla, no retoques.
   `python herramientas/tiempos.py 560 "solo"` da el desglose por sección.

## Líneas mal contadas: Renekton «de jungla» (13/11/2026, 1.22.8)

El usuario vio en el Historial y el Repertorio una partida de Renekton como jungla («estoy seguro de que no he jugado
Renekton jungla en mi vida»). Era una Solo/Dúo (8041219712). Lo que mostraron los datos reales del cliente:
- El cliente etiquetó `lane: JUNGLE` a los dos jugadores de ese equipo (Renekton y Master Yi) y a ninguno como TOP.
  Renekton llevaba Salto relámpago + Ignición; Master Yi, Aplastar + Salto.
- Cruzando las 55 partidas de Grieta del usuario (línea, Aplastar, objeto de rol): de 16 «JUNGLE» del cliente, 5
  llevaban Aplastar y 11 no. Las 11 llevaban el objeto de rol 1220/1221, el mismo que sus partidas de TOP SOLO.
- Todo lo que leía la etiqueta cruda lo heredaba: historial, estadísticas por línea (Repertorio), rival de línea
  (`find_opponent`) y la línea habitual de otros jugadores (`players._role`). `analysis.infer_roles` ya usaba Aplastar.

Arreglo: `history.role_of` como regla única, `"rv"` (versión de la regla) en cada registro y migración de esquema 1 → 2.
Con el cliente real: Renekton → TOP, 5 partidas de jungla (todas con Aplastar), ninguna jungla sin Aplastar.
Quedaron 40 entradas (en varios archivos) sin línea hasta que el cliente las vuelva a entregar; las anteriores a su
ventana de 200 partidas se quedan sin línea.
Incertidumbre: los valores de `roleBoundItem` son observados, no documentados; por eso se exige que la etiqueta sea
JUNGLE antes de reinterpretarla y, sin más pistas, la línea queda vacía.

# Sesión del 13/11/2026 (tarde y noche): detalle de lo hecho tras la 1.22.8

(Movido desde CONTINUAR.md el 13/11/2026 para que ese documento quede corto. Orden cronológico; lo vigente está resumido en CONTINUAR.md.)

### Hecho el 13/11 después de publicar la 1.22.8 (en `main`, sin publicar)

- **Rival elegido a mano**: antes solo cambiaba la build y la guía; las puntuaciones y el orden de las recomendaciones
  seguían calculándose contra el rival automático. Ahora `gui.set_opp` guarda la elección en `conf["_opp"]` (clave con
  «_»: no se escribe en config.json) y pide `recalc`; `_advise` la usa como `lane_opp` y conserva aparte
  `lane_opp_auto`. Comprobado con la app real contra el cliente falso (`LOLE_RIVAL=1 python herramientas/demo_falso.py 5 rival`):
  Malphite pasa de 9,09 a 10,89 puntos con el motivo «contra Tryndamere: 3/3»; 3 pruebas nuevas.
- **Privacidad de lo guardado** (esquema 2 → 3): `last_session.json` y `live_samples/` ya no llevan nombres ni
  identificadores (`core.scrub`), se limpian los existentes, las muestras caducan a 14 días y una prueba comprueba que la
  conexión sin verificar certificado solo va a 127.0.0.1. Queda a propósito el campo `p` (puuid de compañeros) de
  `games_<cuenta>.json`, que sostiene «Juntos 3V 2D». 4 pruebas nuevas.
- **Puerta previa a publicar** (`herramientas/comprobar_todo.py`): nació de un error real. Un cambio mío en `ui_build.py` pasaba
  las pruebas pero fallaba al pintar la build; solo lo vio una captura. Ahora el recorrido de pantallas es parte de la puerta
  (`capturas.py` devuelve código 1 si hay errores; `LOLE_SINFOTO=1` recorre sin guardar imágenes) y se comprobó que falla
  si se inyecta ese mismo error.
- **Certificados** (ver «Lo que se sabe del cliente»): arreglo de fondo, sin publicar. Lo ideal es que vaya en la 1.22.9: es el
  único cambio pendiente que puede arreglar fallos de red a otras personas. Comprobado: op.gg y GitHub fallaban y ahora van;
  el paquete construido incluye `certifi/cacert.pem`. Sin probar ejecutando el `.exe` construido.
- **Parche de la build**: `builds.patch_of` lee «Patch 16.22» de la página de Lolalytics (26.22 en numeración pública) y
  `builds.load` guarda `patch` y `read` con la build; la nota de fuente dice «parche 26.22, leída hoy» y avisa si el
  parche es anterior al del juego (`ui_build.source_note`). Las builds guardadas antes no lo traen: solo muestran la fuente.
  Error cazado por las capturas: en `ui_build.render()` el nombre `core` es una lista local, no el módulo; usar
  funciones de módulo (`current_patch()`).
- No se pudo ampliar la validación del objeto de rol: el cliente se cerró. `validar_lineas.py` queda listo para
  cuando esté abierto; solo con eso se podría usar el objeto de rol también en las partidas con línea «NONE»
  (8 de las 55 de Grieta del usuario quedan sin línea).

### Revisión con la 1.22.9 en el PC del usuario (13/11/2026, 17:20)

- Se actualizó sola de la 1.22.6 a la 1.22.9 (`diag.log`: «arranca» ×2) y aplicó las migraciones de esquema 1→2→3 y de
  privacidad; «Partida 8041219712: la línea pasa de ? a TOP» (Renekton) en la instalación real.
- Ventana real capturada con `PrintWindow` (la captura de pantalla normal sacaba lo que tapaba la ventana): nivel 901, los tres
  rangos con PL y V/D, maestría 1.307 y las últimas 5 partidas coinciden con el cliente.
- **Hallazgo**: el cliente entregó 20 partidas aunque se le pidieron 200 (antes daba 200), así que solo 13 de las 61 de Grieta
  se recalcularon con la regla de líneas; 48 quedaron pendientes. El detalle por id sí funciona para partidas antiguas.
  Arreglo en `main` (SIN publicar): `lol_advisor._refresh_old_games` las recalcula con su detalle (60 por lectura, las más
  recientes primero). Con el cliente real, sobre una copia: 46 de 46 recalculadas, 18 con otra línea, 0 pendientes.
  Hace falta publicarlo (1.22.10) para que llegue a la instalación del usuario; esperar a que no esté en cola ni en partida
  (la actualización automática instala en «Lobby»).
- **Partida real revisada (Flexible 440, 17:26–17:59)**: el `diag.log` de la instalación muestra el ciclo entero con el cliente real
  (Lobby → Matchmaking → ReadyCheck → selección → InProgress con «10 leídos, 0 con perfil oculto, 0 sin campeón, 0 sin línea» →
  PreEndOfGame → «Partida terminada» → EndOfGame → None). Quedó guardada una partida de apoyo; el análisis
  coincide con el historial; ningún error nuevo. En el momento de la partida el cliente sí entregó 200 partidas.
- **Hallazgo grande: la etiqueta de línea del cliente falla mucho.** En esa partida, 4 de 10 jugadores mal etiquetados (Jax
  «jungla», Fizz «top», Nami «bot», Jhin «mid»); `find_opponent` daba «nadie» para el apoyo. En 30 partidas / 60 equipos:
  solo 14 equipos con los cinco puestos distintos según el cliente (29 equipos con 2 junglas y 0 toplane). Se vio que el
  objeto de rol reparte bien: 1206 mid (44 casos), 1209 jungla con Aplastar (50), 1220/1221 top, 1208/2055 apoyo, y las botas
  (3006, 3008, 3009, 3020, 3047, 3158) el tirador (42 de 44). Con la regla nueva: **55 de 60 equipos completos**.
  `history.role_of` (objeto de rol > botas con etiqueta BOTTOM/MIDDLE > Aplastar > etiqueta) y `history.team_roles` (completa un
  equipo por eliminación); `find_opponent` las usa; `ROLE_V = 2`, así que las partidas guardadas con la regla v1 se recalculan
  (las que el cliente lista al conectar; el resto con `_refresh_old_games`). Comprobado con el cliente real: TODO BIEN, 0 pendientes.
  `python herramientas/validar_lineas.py 30` reproduce la medida (necesita el cliente abierto y en reposo).
- **Lo anterior se publicó en la 1.22.10** (recalcular partidas antiguas por su detalle + regla de líneas v2).
  Antes de publicar: `python herramientas/publicar.py --sin-probar "..."` y esperar a que el usuario no esté en cola ni en partida.
- Privacidad: desde mi vista no se puede verificar `last_session.json` ni parte de `live_samples/` (la carpeta de datos que ve
  la sesión mezcla copias antiguas); el usuario puede comprobarlo con el comando de PowerShell de abajo.
  `Select-String -Path "$env:LOCALAPPDATA\LOL-E\cache\live_samples\*","$env:LOCALAPPDATA\LOL-E\cache\last_session.json" -Pattern '"(summonerName|riotId|gameName|puuid)":\s*"[^"]+"' | Measure-Object`
  (debe dar Count 0).

### Interbloqueo de la ventana por el recolector de basura (13/11/2026, en `main`, SIN publicar → 1.22.11)

El recorrido de pantallas de `comprobar_todo.py` se colgó (3 de 3 veces con tuberías; con salida a archivo pasaba). El vigilante
(`LOLE_VIGILA=200` en `capturas.py` vuelca la pila de cada hilo tras N segundos) mostró la causa, que es un fallo REAL de la app:
el hilo de la ventana esperaba en `Thread.start()` (pedir la build de Mayhem) a que arrancase el hilo nuevo, y ese hilo, al arrancar,
disparó el recolector de basura, que ejecutó `tkinter.font.Font.__del__`: llamada a Tk desde otro hilo, que Tk deja esperando al hilo de
la ventana → interbloqueo, ventana congelada para siempre. Puede ocurrir en la app real siempre que la ventana arranque un hilo.
Arreglo: `GUI.__init__` hace `gc.disable()` y `GUI.gc_tick` recolecta en el hilo principal (generación joven cada 5 s, todo cada minuto).
Tras el arreglo: dos recorridos con tuberías en 170 s y la comprobación completa en verde. Lección: ante un cuelgue de Tk, volcar las pilas.

### Repertorio con pestaña propia (13/11/2026, en `main`, SIN publicar → 1.22.11)

El usuario dijo que el Repertorio le gustaba pero estaba «bastante oculto»: era un segmento de la tarjeta «Rango y logros · Modos ·
Repertorio» al final de la pantalla de inicio (hay que bajar, pulsar un segmento pequeño, y no existía durante la selección ni la
partida). Ahora es la pestaña **Repertorio** entre Enfrentamiento e Historial (`ui_pool.PoolView`, `gui.pool_view`); la tarjeta de
inicio conserva «Rango y logros» y «Modos». Ctrl+1…6 (Asesor, Partida, Enfrentamiento, Repertorio, Historial, Datos: el Historial
pasa de Ctrl+4 a Ctrl+5); «Al abrir» en Ajustes ofrece también Repertorio e Historial; LEEME actualizado. Comprobado a 470, 560 y
1340 px (caben las cinco pestañas; en ancho se ve la tabla con el detalle al lado, como estaba diseñado). No cambia el resto de
la navegación: el rediseño completo (`docs/rediseno/prototipo_v2.html`) sigue sin hacerse hasta que el usuario lo revise.
Al subir la versión, añadir la entrada en `novedades.py` y `NOTAS_DE_VERSION.txt`.

### Estado de lo pendiente (13/11/2026, tras publicar la 1.22.10)

Hecho y sin nada sin subir. Lo que queda NO se puede cerrar sin el usuario o sin otra partida:
1. **La instalación del usuario aún corre la 1.22.9** (el `diag.log` termina en la partida de las 17:59). La app mira
   actualizaciones al abrir y cada 3 h: basta con cerrarla y abrirla fuera de cola. Después comprobar en su `diag.log`:
   «--- LOL-E 1.22.10 arranca ---», «Partidas antiguas recalculadas con su detalle…» y que `games_<cuenta>.json` tiene todas las
   partidas de Grieta con `rv: 2` (el comando de la sesión del 13/11 lo cuenta). Y que el Historial/Repertorio ya no tienen toplanes como jungla.
2. **Selección de campeón y pestaña «Partida» con los 10 jugadores en directo** con el cliente real: solo se vieron en el registro
   y en los datos guardados, no en pantalla. Ver la ventana con `PrintWindow` (ver la sesión) mientras el usuario juega.
3. **Compañero a quien «no le salen» los jugadores**: sin reproducir; pedirle su informe de diagnóstico (Ajustes).
4. Decisiones del usuario: espaciado único; rendimiento del pintado (menos widgets por pantalla).
5. Etapa 3 que pide partidas: datos en vivo del puerto 2999, antigüedad de otros datos.
El cliente simulado ya devuelve el detalle de la Grieta con la forma real (etiquetas mal puestas, objetos de rol, Aplastar), así que las
pruebas del bucle cubren la línea y el rival de línea.

### Siguiente trabajo, por orden

1. **Publicar lo acumulado** (rival a mano, privacidad de lo guardado —esquema 3—, parche de la build) como 1.22.9 si el usuario lo
   confirma; al subir la versión, escribir las notas en `novedades.py` y `NOTAS_DE_VERSION.txt`. Que el usuario mire en su Historial y su Repertorio que
   ya no hay toplanes como jungla, y en su próxima partida que salen los 10 jugadores y que el Historial suma la nueva.
2. **Probar una partida completa con el cliente real** (lo único que queda sin ver): cola, selección, carga, partida
   y fin. Lo más útil: que el usuario juegue con LOL-E abierto y después pasar `prueba_cliente_real.py` y mirar
   `cache/diag.log` de su instalación (pedirle el informe de diagnóstico).
3. **Compañero a quien «no le salen» los jugadores de la partida**: sin reproducir. Pedirle el informe de diagnóstico
   con la 1.22.5 o posterior; la línea «Jugadores de la partida …» dice cuántos se leyeron y cuántos con perfil oculto.
4. **Rendimiento del pintado** (hecho en parte, ver el historial): repintar una sección cuesta ~300 ms por el
   recálculo de toda la página que hace Tk; bajarlo pide menos widgets por pantalla. `tiempos.py 560 "solo"`.
5. **Espaciado único**: `SPACE` está definido en `ui_kit.py` pero el código usa 17 valores distintos. Es una decisión
   estética: enseñar al usuario un antes/después antes de migrar.
6. **Cliente falso con respuestas grabadas de una partida real** en vez de inventadas.
7. **Etapa 3 de la hoja de ruta** (más valor en partida): datos en vivo del puerto 2999, resumen de una frase al terminar,
   recalcular recomendaciones al elegir rival a mano, antigüedad visible de los datos de build y meta.

### Noche del 13/11/2026: partida en vivo, contexto y fallos encontrados por escenarios

- **Repertorio con pestaña propia** y **interbloqueo por el recolector de basura** (ver CONTINUAR §2 y la sección anterior).
- **Partida en vivo** (`live.py`, `ui_live.py`): construida contra una muestra INVENTADA con la estructura real; se intentó usar una muestra real recortada
  de la carpeta del usuario y el sistema lo bloqueó (repositorio público): no se rodeó, se fabricó la muestra a mano (`cliente_falso.live_sample`).
  Error de herramienta aprendido: `
` en un script lanzado desde la línea de órdenes llega como salto de línea real.
- **Sistema de contexto**: `CONTINUAR.md` corto, `PLAN_DE_FUTURO.md`, `estado.py`, pruebas `Documentacion` que fallan si el documento no menciona la versión o si
  una herramienta falta en su tabla. `HOJA_DE_RUTA.md` y `ESTADO_Y_PENDIENTES.md` pasaron a ser punteros/obsoletos.
- **Bug real de esquivar** (descubierto por un escenario): ver CONTINUAR §2. Lección: cada rama del bucle principal merece un escenario del cliente simulado.
- **Medida honesta**: construir los controles de filtros solo al abrirlos ahorra ~30 ms (a/b alternado), no los ~200 que sugería el perfilador.

## Noche del 13/11/2026: partida en vivo y robustez (1.22.11 a 1.22.13)

Publicadas, cada una con el sí del usuario (1.22.11, 1.22.12 y 1.22.13). Detalle de lo que no está en `CONTINUAR.md`:
- **Partida en vivo** (`live.py`, `ui_live.py`, `augments.fetch_live`): marcador, objetivos y 10 jugadores desde la API local 2999; lectura de objetos
  rivales, rival directo (`live.duel`), siguiente compra (`shopping.py`, recetas de Data Dragon, `items.py` esquema 4) y un objeto contra los rivales
  (`shopping.counter_item`); aviso sonoro al poder comprar (`GUI.buy_alert`). Solo probado con datos inventados (`cliente_falso.live_sample`).
- **Gráfico de PL** (`analysis.lp_series`, ficha «Tus PL guardados») y **«Qué aprender»** (`learn.py`) en Repertorio: probados con datos de ejemplo.
- **Fuentes externas sin red**: build, meta, op.gg y tendencias usan lo guardado (campo `stale`); solo si encaja (mismo rango/región), con reintento
  de builds a los 5 min; validador de escala del meta; el puesto de op.gg no se borra.
- **Bucle**: remake sin esperas ni PL falsos (`history.is_remake`); tras esquivar no se da por terminada la partida anterior.
- **Revisión de código** (`code-review` alto, 9 hallazgos corregidos) antes de publicar la 1.22.13. Lección: los hallazgos útiles fueron de
  interacción entre piezas (estado fijado en sesión, reserva de otro rango o región), no de sintaxis; las pruebas con red simulada los habrían
  cazado antes si se hubieran escrito pensando en «qué pasa cuando vuelve la red».
- Medido: el modo rápido de capturas (`LOLE_SOLO`) da avisos «no encuentro el botón Situaciones/Variantes» porque no espera a que cargue la build;
  no es un fallo (la comprobación completa da 0 errores).


## Tarde y noche del 14/11/2026: gráfica de rango, Historial y coach (1.22.14 a 1.22.18, y 1.22.19 en `main` sin publicar)

Cada versión se publicó con el sí del usuario. Lo que no está en `CONTINUAR.md`:
- **Gráfica de rango** (`lpseries.py`, `ui_lp.py`): el tramo elegido manda en el eje; estimación hacia atrás (`lpseries.estimate`: mediana propia de PL por
  victoria/derrota, repartiendo el residuo entre puntos seguros; marcada como estimada y con interruptor «Solo reales»). Fuentes de historial
  revisadas: el cliente solo da el rango actual, op.gg ~10 días (se acumulan), League of Graphs bloquea (Cloudflare). No se probaron endpoints sin documentar
  de op.gg (el sistema lo bloqueó y no se insistió).
- **Historial**: franja y aro de color por resultado (se probó un degradado con el icono del campeón difuminado y el usuario lo rechazó: no repetir);
  sesión y forma tras derrotas (`sesion.py`) y patrón repetido en derrotas con objetivo y evaluación (`patrones.py`).
- **Rendimiento** (aviso de un compañero, causa sin confirmar): medido ~0 % de CPU; prioridad baja (`SetPriorityClass` necesita `argtypes`/`restype` o falla
  en silencio) y sin repintar el bloque en vivo minimizada; patrón cacheado 30 s.
- **En vivo**: aviso de picos del rival (`live.spikes`), temporizador del Barón y de las larvas (`live.timers`; larvas 8:00–14:45 confirmadas en la
  wiki oficial; dragón sin confirmar, no se puso).
- **Expertos** (subagentes de solo lectura, sonnet, de uno en uno): diseño (capturas viejas de la 1.22.1 → parte de su crítica ya estaba resuelta, mirar la
  fecha de las capturas antes de fiarse), coach (de ahí salieron sesión, patrones, picos, objetivo) y revisión de código (sin fallos serios; dos menores
  corregidos).
- **Pendiente de la realidad**: variación de PL de las dos últimas partidas Flexible (no salía en `diag.log`; la causa NO está confirmada y la versión
  1.22.18 ya apunta «Variación de PL…» en cada partida).

## Noche del 17/11/2026: pantalla «Parche» (en `main`, sin publicar)

- **Petición del usuario** (se fue varias horas y dejó trabajar): sección propia con las notas del parche de LoL en español y lo más oficial posible (sin traducir),
  más una parte de estadísticas del parche («subidas de pick, más winrate, campeón en otra posición, nueva build…»), muy cuidada visualmente, de solo lectura
  con filtros sobre datos DEL PARCHE, solo de modos que se juegan (nada de TFT). «Debe quedar perfecta».
- **Fuentes**: notas = `leagueoflegends.com/es-es/news/game-updates/league-of-legends-patch-26-NN-notes` (el JSON de `__NEXT_DATA__` trae el HTML de las notas;
  la lista está en `/es-es/news/tags/patch-notes/`). Estadísticas = Lolalytics, que sirve parches pasados con `patch=16.NN` (26.22 = 16.22), así que la
  comparación con el parche anterior funciona desde el primer día. «Nueva build» NO se hizo (habría que leer la página de builds de cada campeón en dos parches).
- **Hecho**: `parche.py`, `parche_stats.py`, `ui_patch.py`, barra lateral con punto de aviso, `GUI.patch_check`, lección de la demostración, preguntas de la Ayuda y
  aviso «Parche 26.22: ▲ Mejora» bajo el campeón elegido (selección y Partida; `parche.latest_effect`, sin red). Detalle técnico en `CONTINUAR.md`.
- **Revisión por un experto** (subagente sonnet de solo lectura, 25 hallazgos; casi todos válidos y corregidos): bucle de peticiones sin red, instantáneas
  de parches «abiertos» reutilizadas como cerrados, tendencia invertida en «recuperación de enfriamiento», sección Classic partida (nombres como h4),
  filtros aplicados después de recortar, `mine()` cacheada vacía, búsqueda de texto por nombre que arrastraba fichas ajenas (ahora «Ficha: X ✕»),
  callbacks sobre widgets destruidos, etc. **Error propio que se aprendió**: `label._w = …` pisa el nombre interno del widget en Tk (rompía `winfo_width` y
  daba «invalid command name "0"»): nunca usar `_w` como atributo propio.
- **Aprendido**: no enganchar `<Configure>` para ajustar saltos de línea cuando las columnas se reparten el ancho (oscila sin fin y cuelga `update_idletasks`);
  se usa `reg_wrap`/`settle`, una sola vez y tras forzar la geometría. En el parche 26.22 la estimación automática coincide con la introducción de Riot
  (Corki, Rumble, Mel suben; Locke, Yasuo bajan) y con lo que se ve en Lolalytics (Corki +1,4 pts y +2,4 de uso; Locke y Yasuo bajan).
- **Reserva (17/11, tarde)**: el usuario pide no publicar la pantalla «Parche» hasta tener un cambio de parche real para revisarla con calma. Se apaga con
  `parche.ACTIVO` (ver CONTINUAR); el resto de arreglos de las revisiones (plan colgado tras esquivar, línea habitual del rival, reintentos) sí se publicarán.

## 22/11/2026: «partida encontrada» que no vuelve a sonar (en `main`, sin publicar)

- **Aviso del usuario**: con una partida encontrada, si alguien no acepta y el cliente enseña otra, a veces no suena de nuevo.
- **Causa probable**: el sonido saltaba solo al CAMBIAR de fase a «ReadyCheck». Tras un rechazo el cliente pasa por «En cola» durante muy poco (a veces menos que el
  intervalo de lectura, 2 s en reposo) y la fase se veía como «ReadyCheck» seguida, sin cambio. Sin verificar con un cliente real (el cliente falso lo imita).
- **Arreglo**: `readycheck.py` lee `/lol-matchmaking/v1/ready-check` mientras dura la fase y detecta una ventana nueva (contador que salta, tu respuesta que se borra tras aceptar,
  o estado final → en curso); entonces suena «found» y se anota «Otra partida encontrada» en `diag.log`. Además se lee cada 1 s (no 2) en cola y al aceptar.
  Trampa: el sentido del contador del cliente (sube o baja) no está confirmado, por eso se compara con el reloj y no con el signo.

## 22/11/2026: la pantalla Parche contra el parche 26.23 real (17/11)

- Con `LOLE_PARCHE=1` se leyó el 26.23 de verdad (13 secciones, 14 campeones, 25 cambios numéricos). Dos fallos del lector, ya corregidos con prueba: la Q de Gnar
  (`Q - Bumerán` + párrafo `/Peñascazo`) creaba un «campeón» falso, y «Corrección de errores» en negrita al final de Classic se leía como un campeón.
  Trampa repetida: `` en una cadena de un script se convierte en el carácter 8 (backspace); y la «ó» no se puede escribir en una clase `[oó]` con seguridad: usar `.{1,2}`.
- Estadísticas con 5 días de datos (2,2 M de partidas, 30 % de un parche completo, avisa «datos provisionales»): los que suben en victorias (Galio, Annie) y en uso (Vi, Azir)
  son justo los mejorados en las notas, y bajan en uso Syndra (debilitada). Capturas en `herramientas/salida/parche_*.png`.
- **Auditoría del bucle (22/11)**: un revisor de solo lectura dio 10 hallazgos; se hicieron todos salvo `last = key` antes de pintar (reintentar cada segundo inundaría el registro).
  Ver la lista en `PLAN_DE_FUTURO.md` (Robustez del bucle principal).
- **Auditoría de persistencia (22/11)**: un revisor de solo lectura halló que `lp.json`, `games_*.json` y los ajustes se pisaban con uno vacío ante un archivo dañado, y que `history.json`
  podía pisar su propia copia buena. Se resolvió con `safeio.py` + 6 pruebas (`DatosDelUsuarioSeguros`). El actualizador y el instalador no tocan datos (comprobado por el revisor).

## 22/11/2026 tarde: LOL-E real en una selección (monitorizada) y CPU de la selección

- **Lo visto en una partida real** (1.22.27 instalada sola a las 17:32): cola con un rechazo (`ReadyCheck -> Matchmaking -> ReadyCheck`), `ReadyCheck -> ChampSelect` anotado (la
  fase ya llega), 10 jugadores leídos al empezar, bloque en vivo bien (captura de la ventana con `PrintWindow`), `live.summarize` sobre la respuesta real: «tú» 1 vez, 10 campeones, 0 objetos
  fuera del catálogo. `/lol-matchmaking/v1/ready-check` real: `{state: "Invalid" fuera de la ventana, playerResponse, timer 0.0, declinerIds, dodgeWarning}`. Sin errores nuevos.
- **CPU**: ~17 % de un núcleo durante la selección (≈15 s en 92 s), ~1,7 % en partida. Medido con `herramientas/hover_cpu.py` (nuevo): cada cambio de la selección cuesta 0,8–2,7 s de CPU
  de Tk. Dos causas arregladas: (1) cada imagen descargada mandaba un evento «assets» que subía `epoch` y repintaba TODO (1,5–2,7 s) — una ráfaga de N imágenes = N repintados; ahora
  `GUI.poll` junta la ráfaga en uno y deja pasar 0,8 s entre repintados; (2) `CounterPicks` (arreglo de baneados/elegidos) se repintaba con cada marca de un aliado o ban: su clave ahora
  es lo que va a enseñar (`shown`). Sigue costando ~1 s marcar un campeón nuevo (MyPick: build y runas) y una imagen nueva sigue repintando todo una vez; mejora posible: repintar solo
  las secciones que pidieron esa imagen.
- **Dos partidas reales más (diag.log del usuario, 22/11)**: al terminar, «Variación de PL (solo)» con «esperas 0» las dos veces (el cierre de partida funciona con el cliente real) y
  `PreEndOfGame -> EndOfGame -> Lobby` sin incidencias. En la segunda, «Jugadores de la partida: 9 leídos» (0 con perfil oculto, 0 sin campeón): el cliente dio 9 de 10 en la primera lectura
  y la pantalla de carga se lee una sola vez por partida. Causa sin confirmar (¿alguien sin conectar?); posible mejora: releer unos segundos si salen 9 y fusionar los nuevos.
- **Probado y descartado (22/11)**: sustituir las `CTkLabel` con imagen de las runas/hechizos por `tk.Label` ligeras: 14 etiquetas cuestan 60 ms frente a 19 ms (ganancia de ~40 ms por página de runas), pequeña para el riesgo visual; el coste de marcar un campeón (~1 s) está en el resto de la tarjeta (build, objetos). No se hizo.
- **Relectura de los 10 jugadores (22/11)**: si la primera lectura de `gameData.teamOne/teamTwo` da 9 jugadores (visto una vez en una partida real), el bucle relee cada 3 s (hasta 10 veces) y, si sale el décimo, vuelve a enseñar el tablero con los perfiles ya leídos más el nuevo (`players.fetch_roster(known=…)`). Prueba con el cliente falso (`sin_ultimo_hasta`).

## Registro por versiones hasta la 1.33.2 (movido de CONTINUAR.md el 29/11/2026)

**1.35.0 (30/11/2026, publicada a petición del usuario):** lo de la tarde más cuatro arreglos vistos en una flexible; comprobación completa en verde.

**30/11/2026 (tarde), antes de publicar:** capturas de todas las pantallas a 560, 760 y 960 sin errores; arreglos en estrecho; práctica fuera del cierre de partida y de «Modos»; salto visual aprobado y aplicado (`line_art.py`, iconos de un agente especialista; atajos, equipos en casillas, botones de envío) y runas en columnas.

**1.34.1 (30/11/2026, publicada a petición del usuario):** arreglos de dos partidas observadas con la 1.34.0 (práctica en el historial, oro en objetos sin datos del rival, perfil estrecho, recomendación fuera de la vista). Sin ver en real. Durante la vigilancia se confirmaron en real los hechizos, la apertura sola de la selección, el rival «Probable», «Más ideas», los baneos sin los campeones del dúo y «Tu dúo» compacto. Para vigilar: el Monitor caduca a los 30 min (relanzar con la fase en curso).

**1.34.0 (29/11/2026, publicada a petición del usuario):** botón «Enviar hechizos» (A2), la selección se abre sola desde otra pestaña y los prototipos ya no llevan el nombre de invocador (sigue en el historial de git). Sin ver en real.

**1.33.1 (29/11/2026, publicada a petición del usuario).** Arreglos de dos partidas reales observadas ese día (detalle en `NOTAS_DE_VERSION.txt`) y botón «Enviar runas» arriba en la selección. Confirmado en real con la 1.33.0: envío automático de objetos, runas con el botón (reutiliza la página «LOL-E…»), PL con ascenso y bajada en flexible. **1.33.1 vista en real (29/11, flexible en grupo de 3, Gragas jungla):** botón «Enviar runas» de arriba (página enviada 8 s tras bloquear), oro en objetos correcto al minuto 1 y 8, sin «Tu dúo» en grupo, recomendaciones a la vista en tu turno, sin objetivo de súbditos en jungla, rango sin repetir al bajar de división (bajada de PL). Sin probar en real: baneos descartados por el dúo, «Tu dúo» compacto, corrección del rival, envío automático de runas y «‹ Volver al resumen». Visto: el conjunto de objetos se reenvía varias veces en una selección porque cambian sus bloques con los rivales (correcto). **1.33.2 (29/11/2026, publicada a petición del usuario):** «Más ideas» en recomendaciones, rival probable, objetivo según campeón y línea (con objetivos de jungla y apoyo), guía de jungla sin texto de línea y arreglos menores; sin ver en partida real. Ideas sin decidir: que la selección se abra sola si estás en otra pestaña. Ideas sin decidir: que la selección se abra sola si estás en otra pestaña (en la flexible el usuario tardó en ir); registro en Riot (`docs/RIOT_REGISTRO.md`). Al retomar: preguntar cómo fue.

**1.33.0 (27/11/2026, publicada a petición del usuario).** Incluye lo siguiente; nada visto en partida real. Al retomar: preguntar cómo fue. La norma de agrupar sin subir sigue para tandas futuras. Pedido por el usuario el 27/11: tarjeta «Tu dúo» en la selección antes de elegir (`DuoCard`, `duo.detail`: campeones de cada uno juntos, mejores parejas, su momento; compacta al bloquear), envío automático de runas opcional y apagado de serie (`auto_runes`, `ui_build.auto_send`, `gui.watch_auto_runes`; el botón sigue valiendo para una sola partida) y «‹ Volver al resumen» en el análisis. Ya respondido que vio la info del dúo y le gusta. Sin ver en partida real ni probado el envío automático contra el cliente real. Añadido mientras el usuario estaba fuera: el envío automático de objetos tampoco depende ya de la pantalla (`ui_build.auto_items`) y los envíos van de uno en uno; si empieza otra partida con la anterior sin cerrar, los PL se miden desde el rango leído al encontrarla (`rank_next`); un análisis guardado por otra cuenta se rehace (`owner`); registro en Riot en `docs/RIOT_REGISTRO.md`. `updater.clean_old` borra los instaladores antiguos de la carpeta temporal al bajar uno nuevo (había 322 MB). El repositorio es público y `docs/rediseno/prototipo_v1.html` y `v2.html` llevan el nombre de invocador del usuario: pendiente de que decida. De su primera partida real con la 1.32.0 (27/11/2026): el cierre de partida ya no duerme el bucle 8 s por intento (`retry_at` y `_Later` en `lol_advisor.run`: la siguiente cola se atiende igual); jugando de apoyo no se compara el farmeo con tu media; el registro anota historial de rival y dúo (`diag_once`), envío de runas y jugadores completados con la partida en vivo. Pendiente de preguntar al usuario: si vio la línea del dúo y la del rival, y si quiere envío automático de runas (en su segunda partida usó la página del cliente, no la de LOL-E).

**Sin publicar tras la 1.31.0 (agrupar hasta que el usuario pida subir).** Aviso bajo el botón de runas cuando cambias de rival o de página después de enviar (`ui_build.rune_note`); paso de captura 03c (bans propios más meta, visto bien). Análisis de mejoras futuras al principio de `docs/PLAN_DE_FUTURO.md`. **A1 hecho** (`backfill.py`, 27/11/2026): fuera de cola y partida analiza las 20 últimas de la Grieta que falten, una cada 4 s, 30 s después de conectar y luego cada 5 min; solo lee. Probado con pruebas y cliente falso (arranca en reposo tras la partida y se pausa en cola); probado después contra el cliente real en carpeta temporal: 200 partidas, 20 analizadas en 31 s con 1 s de pausa (en la app, 4 s), 420 KB, y salió patrón y objetivo. Al abrir, el cliente entrega pocas partidas un rato (2 de 200): el repaso de cada 5 min las recoge. Falta verlo dentro de la app instalada. **1.32.0 (27/11/2026, publicada a petición del usuario):** incluye todo lo que abajo figura como «sin publicar». Al retomar: preguntar cómo fue en partida real. **Estimación de PL retirada (27/11/2026, a petición del usuario):** solo datos reales; con menos de 20 partidas con PL se añaden los resultados reales del historial (`lpseries.ranked_results`). El cliente entrega como máximo 200 partidas e ignora la paginación (comprobado), y no da PL antiguos: la única historia real anterior son las fotos diarias de op.gg (unos 10 días). No volver a añadir estimaciones.

**Tanda del 27/11/2026 «sigue hasta gastar el límite» (sin publicar):** unas 55 correcciones de textos (corrector); revisión visual a 560 y 1340 (cabecera de selección, chips estrechos, runas, análisis, franja «Ir a la selección», pliegues alineados, fichas parejas; quedan: columna «Campeón» de Campeones en estrecho, pastillas de Parche, «Ir a» en 3 por fila); fallos entre partidas arreglados (plan de otra partida al abrir a mitad, envío automático de objetos, análisis perdido por un corte, fase congelada al cerrar el cliente, selección abandonada como «Última partida», recomendaciones heredadas). Ninguno visto en una partida real. Al publicar: entrada 1.32.0 en `novedades.py` y `NOTAS_DE_VERSION.txt` (aún sin escribir). **Revisión de un especialista (27/11/2026):** 9 fallos corregidos (aviso de error de runas, colas de la Grieta en dúo y rival, «contra X» inventado, repaso atascado…). Límite previo sin tocar: `cache/analysis` es común a las cuentas (si dos cuentas tuyas coinciden en una partida, la segunda ve la perspectiva de la primera). Por confirmar en real: que salgan las líneas del dúo en clasificatoria. **A6 hecho** (`duo.py`): bajo la cabecera de la selección, con quien va en tu grupo: victorias juntos, sin esa persona y mejor pareja (mínimo 3). Visto en captura con datos inventados. **A5 hecho, combinada** (elegida por el usuario: tres columnas desde 760 de ancho, franja y frases por debajo; maquetas en `docs/rediseno/cierre/`): resumen corto en tu partida de la Grieta más reciente, con «Ver el análisis completo» (`ui_analysis.summary`). **A4 hecho** (`rivals.py`): «Tu historial contra X» bajo el rival en la selección y en «Tu enfrentamiento»; el rival sale del archivo `games_*.json` (el historial no lo guarda).

**1.31.0 (26/11/2026, publicada a petición del usuario).** Arreglado: el desplegable de «Análisis» podía nombrar otra partida si mirabas una anterior a las 15 últimas (`ui_analysis.menu_games`). `capturas.py` gana los pasos 03b (planificación y bans), 11c (análisis de la Grieta) y 11d (plan terminado): lo nuevo de la 1.30.0 se ve bien. Las fichas de jugador se revisaron a 960, 1340 y al 130 %: sin apreturas, se quita de pendientes. **Enviar runas al cliente: hecho (el usuario pidió «con botón»), incluido en la 1.31.0.** `runesend.py`: botón en la selección; usa una sola página «LOL-E…» (la modifica con PUT y la selecciona), la crea si hay hueco y si no, no toca nada y lo dice; nunca borra. En la demostración no escribe (también arreglado en objetos). El cliente del usuario tiene las 16 páginas ocupadas (comprobado solo leyendo): tendrá que borrar una o renombrar la que ceda a «LOL-E». **Probado contra el cliente real fuera de partida (26/11/2026, a petición del usuario):** modificó su página «LOL-E» (renombrada por él), quedó válida y seleccionada, sin borrar, crear ni cambiar otras. El caso sin página «LOL-E» y con hueco también probado en real: crea «LOL-E · Garen», válida y seleccionada; un segundo envío reutiliza la misma. Falta pulsar el botón en una selección real. Sin texto oficial de Riot que lo apruebe o prohíba: revisar el portal de desarrolladores antes de que lo use más gente.

**1.30.0 (26/11/2026).** Primera clasificatoria real observada (victoria; consejos al instante, orden por fases y conjunto de objetos en la tienda confirmados). Arreglados los fallos vistos; sin ver aún en una partida real: jugador completado con la API en vivo, bloque en vivo oculto al acabar, objetivo que caduca, recomendaciones plegadas. «Enviar objetos al cliente» no envía runas ni hechizos (enviarlos sigue pendiente de revisar la política de Riot). Observar una partida: script pasivo de captura de la ventana + `cache\diag.log`.

**1.26.0 (26/11/2026, trabajo autónomo pedido por el usuario).** Publicadas 1.25.1, 1.26.0, 1.27.0, 1.28.0, 1.29.0 y 1.29.1 (guía de pruebas en `docs/GUIA_PRUEBAS.md`; «Tu última partida» en Inicio y reconexión sin releer el historial). El usuario la probará en clasificatorias y un compañero la instalará: al retomar, preguntar cómo les fue y mirar `%LOCALAPPDATA%\\LOL-E\\diag.log` y `error.log`. Qué vigilar: que los consejos salgan al empezar la selección, marcado vs «Sin confirmar», intercambios, reconexión si se reinicia el cliente, ventana con escala de Windows. **Pendiente (propuestas no hechas):** revisión visual: etiquetas que aprietan la tarjeta de jugador; conclusión primero en Análisis, enviar runas al cliente (revisar política de Riot).

**Orden del usuario (26/11/2026 tarde): trabajar solo el resto de la ventana de 5 h en mejoras notables y SUBIRLAS aunque no confirme (probará en clasificatorias y un compañero también).** Primero 1.25.1 (texto cortado en Novedades con escala > 100 % y ~40 correcciones de redacción).

**Publicado en GitHub: 1.25.0** (26/11/2026; verificada con `--verificar`). **El usuario la probará con el cliente real más tarde**: Normal de reclutamiento (marcado vs «Sin confirmar», intercambios, orden por fase, barra «Ir a», «Tu partida» compacta, sin avisos del rival) y ARAM (una build, banquillo). Al retomar, preguntar cómo le fue y mirar `diag.log` / `error.log` de `%LOCALAPPDATA%\LOL-E`. Las tandas de más abajo que dicen «SIN commit» ya están publicadas en esta versión.

**26/11/2026, orden del usuario: revisar, probar todo y subir una versión nueva (la 1.25.0), aun sin probarla él con un cliente real (lo hará más tarde).** La norma de agrupar sin subir sigue para tandas futuras.

**NORMA (26/11/2026): las mejoras se AGRUPAN en local. No subir a GitHub, no preparar versión ni publicar hasta que el usuario lo pida expresamente.** Se pueden usar subagentes especialistas (pocos a la vez).

**Tercera tanda (26/11/2026, SIN commit):** ARAM/Mayhem enseñan una sola build y «▸ Otras N builds» (la nota larga solo en Mayhem; `ui_mayhem.build_block`); en partida hay barra «Ir a» fija (Build · Los 10 · Jugadores · Claves · Enfrentamiento · Consejos; `GameView.mark/anchors`, `GUI.paint_game_jump/go_to`, `jump_host` compartido con la selección). `comprobar_todo.py` completo en verde ANTES de la barra de partida (pruebas, pantallas a 560 y 1340, cliente falso y ARAM, lecciones); después: 251 pruebas y capturas `gjump`/`gjump_estrecha`.

**«Tu partida» en vivo: variante C elegida por el usuario (26/11/2026, SIN commit), ya es el comportamiento único:** cabecera de una fila en partida (`ui_game`), tira en vivo compacta (`LiveView(compact=True)`; barras lado a lado solo si caben), objetos primero y «▸ Runas, hechizos e inicio (ya elegidos)» plegado (`ui_build.render`, que registra `build.runas`/`build.hechizos` en ese enlace para la visita guiada). Capturas `final_c` y `final_c_estrecha` sin errores. Comparativa de las variantes en `docs/rediseno/partida/`. HECHO (26/11/2026, pedido del usuario): quitados los avisos en vivo de «picos del rival» (nivel 6/11/16 y compra grande; `live.spikes` ya no existe), que Overwolf lista como prohibidos; siguen la línea fija del rival y los tiempos estimados de objetivos.

**Segunda tanda (26/11/2026, con dos especialistas de solo lectura; SIN commit):** corregido: tras un intercambio manda el `championId` actual (`pick_state`, `my_champion`); lo marcado por un aliado no se sugiere banear y se avisa «un aliado lo está marcando»; al cambiar tema/tamaño en selección se recoloca el orden; al cambiar de fase se mira desde arriba; `MyPick.opened` se vacía por selección; «Ir a» en dos filas en ventana estrecha; la tira de candidatos ya no baja al cambiar de filtro; paso de la visita guiada «Tu rival de línea» en partida; en selección la build va antes que las claves; en partida «Jugadores», «Claves» y «Tu duelo» salen cerrados y SIN enfriamientos ni habilidades del rival (prudencia con Riot). 253 pruebas; capturas `mejoras4` y `estrecha4` sin errores. **Pendiente de decidir (propuestas del especialista de diseño):** cabecera de una fila en partida, tira en vivo compacta, objetos principales primero (pedir variantes con captura), barra «Ir a» también en partida, ARAM con una sola build visible.

**En curso, SIN subir (25/11/2026, tanda de mejoras de selección y partida; el usuario quiere juntar varias antes de publicar):** (1) campeones SIN BLOQUEAR: `lol_advisor.pick_state` separa marcado/bloqueado; los aliados solo marcados ya no cuentan en recomendaciones, sinergias ni «ya elegidos» y salen con aro naranja y la etiqueta «Sin confirmar» (`ally_cells[].hover`; Tu equipo, Draft); tu propio campeón marcado dice «SIN CONFIRMAR · LO ESTÁS MARCANDO» y su build queda plegada (`MyPick.opened`); (2) barra «Ir a» (`ui_sections.JumpBar`, se repinta la última) con atajos a Tu campeón / Recomendaciones / Contrarrestos / Tu equipo / Rivales; (2b) la barra «Ir a» es FIJA (`GUI.jump_host`, encima del cuerpo con desplazamiento, solo en la selección) y los bloques se recolocan según la fase (`GUI.ORDERS`/`order_select`: bans → ideas primero; eligiendo → recomendaciones; bloqueado → tu build); en partida el selector de rival va plegado con resumen; (3) en PARTIDA (`build_panel(..., in_game=True)`) las runas van al final y plegadas («▸ Runas (ya elegidas): ver») y se quita «Enviar al cliente» (el juego lee los conjuntos al empezar). Pruebas `PickSinConfirmar` (251 en total); capturas en `herramientas/salida/mejoras2`. Sin ver con un cliente real (el marcado/bloqueado se dedujo de las acciones del cliente: comprobar que `actions[].completed` y `championPickIntent` se comportan así en una selección real).

**Informes para próximas sesiones (23/11/2026):** `docs/INFORME_IDIOMAS.md` (español+inglés, opciones técnicas y fases), `docs/INFORME_COMERCIALIZACION.md` (condiciones de Riot, riesgos, monetización y anuncio estático bajo «Parche» solo en reposo, fondos/degradados con maquetas en `docs/rediseno/fondos/`). **Publicado en GitHub: 1.24.2** (23/11/2026): tema oscuro predeterminado en azul medianoche (variante A de `docs/rediseno/fondos/`; sin degradado real: Tk no tiene widgets transparentes, ver informe de comercialización §7). **Antes, 1.24.1** (23/11/2026; la 1.24.0 fue la anterior): ventana de permiso del contador reformulada («Sí, ayudar» / «Ahora no» hasta 3 veces / «No volver a preguntar»), copia diaria `.bak` con recuperación, fotos de op.gg con fecha local, precarga de patrones. Verificado con `--verificar`.

**Sin publicar (22/11/2026): ventana de permiso reformulada** (`ui_stats.py`, `stats.should_ask`): explica para qué sirve y qué no se envía; botones «Sí, ayudar» / «Ahora no» / «No volver a preguntar»; «Ahora no» (o cerrar) la repite como mucho 2 veces más con una semana de por medio, la tercera ya es «No, gracias»; conf `stats_asked`, `stats_ask_t`. Sigue sin enviarse nada sin el sí. Más: copia diaria `.bak` (`safeio`), fecha local en fotos op.gg.

**Pendiente de subir al Worker (22/11/2026):** el mapa del panel salía sin mosaicos porque la CSP `https://*.tile.openstreetmap.org` no cubre `tile.openstreetmap.org` (el comodín exige subdominio). Causa real: OpenStreetMap bloqueaba las teselas (403, política de uso: exige Referer y el panel usa no-referrer); CARTO ya pide clave; se usan las teselas grises de Esri (sin clave). Corregido en `servidor/worker.js` (+ prueba en `prueba.html` y aviso si el mapa base no carga). El panel ahora incluye historia de 120 días con selector 30/60/todo, instalaciones acumuladas, activas/nuevas por día, media por día de la semana, antigüedad, retención 7/30 días, % con la última versión, versiones, países y regiones; el usuario debe pegar el `worker.js` nuevo en Cloudflare (Edit code › Deploy). No toca la app ni requiere versión nueva.

**Publicado en GitHub: 1.24.0** (22/11/2026; la 1.23.0 fue la anterior): cuenta anónima de instalaciones OPT-IN (ventana de permiso única, Ajustes › Privacidad, servidor propio en Cloudflare `https://lole-stats.aprietob04.workers.dev`, panel con mapa y sección Administrador con `admin_token`). **Antes, 1.23.0** (22/11/2026; la 1.22.27 fue la anterior): pantalla «Parche» ENCENDIDA (notas oficiales y estadísticas), relectura de jugadores si faltaba uno, temporizadores del Heraldo e inhibidores, menos CPU en la selección. **Antes, 1.22.27** (22/11/2026; la 1.22.26 fue la anterior). Cola, partida en vivo, datos del usuario, recomendaciones y actualización más robustos; la autoprueba del exe (`--autotest`) pasó en `publicar.py`. La pantalla «Parche» va APAGADA (`parche.ACTIVO`), pendiente de decidir cuándo encenderla (ya se revisó con el 26.23 real).

**En `main` sin publicar** (17/11/2026 noche, candidata a 1.22.26 o 1.23.0; versión y notas SIN preparar; NO publicar sin el sí del usuario):
- **Pantalla «Parche»** (petición del usuario del 17/11, «muy importante, debe quedar perfecta»: notas oficiales en español sin traducir + estadísticas del parche, de solo lectura con filtros, muy cuidada estéticamente, solo modos que se juegan: nada de TFT). 6.º elemento de la barra lateral (icono «doc», punto de aviso con parche nuevo, Ctrl+6; Datos pasa a Ctrl+7), página `parche`, vista `patch`.
  - `parche.py` (sin ventana): lee las notas oficiales de `leagueoflegends.com/es-es/news/game-updates/league-of-legends-patch-26-NN-notes` (JSON `__NEXT_DATA__` de la página → bloque `patchNotesRichText` con HTML; lista de versiones en `/es-es/news/tags/patch-notes/`) y las convierte en secciones → grupos → fichas (campeón/objeto/aumento) → bloques de habilidad → líneas «antes ⇒ después». `trend()` estima mejora/debilitación comparando las cifras (bajar enfriamiento/coste = mejora; textos no comparables = 0); `verdict()` por ficha (buff/nerf/mixed/new/adjust). Probado a mano con los 19 parches de 2026 (26.4 a 26.22) sin errores; caché en `cache/parche/` (notas_26.NN.json, lista.json; el último parche se relee cada 6 h). Casos raros resueltos: `⇒` partido en dos `<li>`, etiqueta NOVEDAD con o sin guion, habilidades como párrafo en negrita, h2 vacío `patch-top`, aumentos como párrafo-título. Si la web de Riot cambia y no se reconoce nada, la pantalla lo dice y enlaza a la oficial.
  - `parche_stats.py` (puro): instantáneas de Lolalytics por parche y elo (`cache/parche/stats_16.NN_<elo>.json`, una por parche; el en curso con foto diaria `dias_…`), comparación con el parche anterior (Lolalytics sirve parches pasados con `patch=16.21`), listas de victorias (solo cambios que superan el margen de error z ≥ 1,8 y uso ≥ 0,3 %), uso, baneos (una fila por campeón), cambios de línea (`pctLane`), efecto de las notas (veredicto estimado vs variación real de su línea principal) y evolución dentro del parche (`movers`, necesita ≥ 2 días guardados). Aviso de «datos provisionales» si el parche lleva < 35 % de la muestra del anterior. Numeración: público 26.22 = Data Dragon/Lolalytics 16.22.
  - `ui_patch.PatchView`: cabecera con el banner oficial a todo el ancho, selector de parche, pestañas Notas / Estadísticas; Notas = nota de los diseñadores, fichas de recuento (clicables), «De un vistazo» (retratos de quien sube/baja; raya del acento = es tuyo), filtros por sección/veredicto/«solo mis campeones»/buscador, fichas en 1 o 2 columnas con franja de color, de 10 en 10 (chunks con `after`) y «Mostrar más»; Estadísticas = 6 tarjetas + cambios de línea + efecto de las notas + evolución, con filtro por línea. Lección «El parche» en la demostración y 2 preguntas en la Ayuda. NO se usó `Configure` para los saltos de línea (oscilaba sin fin con columnas): `reg_wrap`/`settle` ajustan una vez.
  - `GUI.patch_check` (cada 3 h, tras 9 s; espera si hay partida) apunta `parche_visto` (conf) y, si sale uno nuevo, pone el punto en la barra y precarga sus notas; abrir «Parche» lo quita.
  - Pruebas nuevas: `NotasDelParche`, `EstadisticasDelParche` (HTML y datos sintéticos). Visto en la demo con red real, no con una partida; la banda ámbar no cambia.

- **PANTALLA PARCHE ENCENDIDA en la 1.23.0 (22/11/2026)**: el usuario la reservó el 17/11 hasta revisarla con un parche real y el 22/11 pidió publicarla; se revisó con el 26.23
  (arreglos en el lector). El interruptor es `parche.ACTIVO` (True; `LOLE_PARCHE=0` la apaga: útil si Riot cambia su web y `parche_vivo.py` falla). Sin ella no hay botón en la
  barra, ni Ctrl+n, ni aviso bajo el campeón, ni comprobación de parches, ni lección ni preguntas de la Ayuda (`ui_rail`, `gui`, `ui_patch.patch_chip`, `tour`, `ayuda`;
  pruebas `ParcheEncendida` y `ParcheReservada`). Primera vez: no avisa del parche que ya existía (solo apunta cuál es); el punto aparece con el siguiente (26.24). Aviso de parche
  nuevo con «tus campeones» tocados en el pie (`PatchView.touched_mine`). Sin ver con un parche NUEVO saliendo de verdad.

- **Revisión de la pantalla Parche (17/11 noche)**: un experto de solo lectura dio 25 hallazgos y se corrigieron casi todos: sin red ya no se repite la petición
  en bucle (como mucho 1/min), las instantáneas guardadas siendo el parche actual se vuelven a leer al cerrarse (`final`), «Recuperación de enfriamiento» ya no se
  invierte, la sección Classic (h4 con el nombre) se lee bien, los filtros de línea y «solo mis campeones» se aplican ANTES de recortar las listas, el baneo con una línea
  elegida exige jugarse allí (≥ 10 %), el uso ignora picks marginales, ✔/✖ solo con muestra y margen de error, «Ficha: X ✕» en vez de buscar el nombre como texto,
  «Mostrar más» no salta, tarjeta «Tus campeones en este parche» y tus campeones primero (solo con historial real: `played()`), pastillas y línea «antes → después»
  que se adaptan a ventanas estrechas, banner solo en Notas. Aviso «Parche 26.22: ▲ Mejora» bajo el campeón elegido (`ui_patch.patch_chip`, `parche.latest_effect`).
  Trampa: no usar `_w` como atributo de un widget Tk. Pendiente: probarlo con un parche nuevo de verdad (26.23) y con una selección real.

- **Segunda revisión (17/11 noche, de lo publicado en 1.22.24-25)**, corregido en `main`: (1) una selección abandonada (esquive, cola cancelada) dejaba el plan en «select» y `new_cycle` no lo limpiaba: `on_phase` lo pasa a «done» al ver Lobby/Matchmaking/ReadyCheck/None; (2) `CounterPicks` tomaba `pos[0]` como línea habitual, pero `pos` (Meraki) va en orden alfabético: ahora sale del reparto del meta (`metamod.lane_shares`) y, sin meta, solo con una única posición; (3) un fallo de red en `CounterPicks` se reintenta solo a los 95 s y el mensaje es fijo en español; `key()` usa el número de campeones tuyos; (4) el aviso de parche nuevo se dice una vez y `parche_visto` se escribe desde el hilo de Tk (`parche_seen`); (5) pulsar la versión varias veces no lanza varias búsquedas (`_checking`). Más: tu historial antes/después del parche en «Tus campeones» y `herramientas/parche_vivo.py` (en `comprobar_todo`).

- **Sin publicar (22/11)**: `readycheck.py` + bucle principal: el sonido de «partida encontrada» vuelve a sonar si alguien no acepta y sale otra enseguida (ver HISTORIAL).
  Falta verlo con un cliente real: tras publicarlo, mirar en `diag.log` las líneas «Otra partida encontrada».

- **Publicar ahora incluye el paso 4b** (22/11): `publicar.py` ejecuta `LOL-E.exe --autotest` del paquete recién construido y para si falla; si un módulo o recurso falta solo en el
  ejecutable, se verá ahí y no en los PC de la gente. Primera vez sin probar con un exe real: si falla por algo del propio autotest, revisar `%TEMP%\lole_autotest.txt`.

- **Cuenta anónima de instalaciones (22/11/2026, PUBLICADA en la 1.24.0; el Worker ya está desplegado)**: `stats.py` + `ui_stats.py` + `servidor/` (Cloudflare Worker con KV y panel de administrador con mapa). Voluntaria y apagada
  de fábrica: solo envía `{id aleatorio, versión}` una vez al día y solo si el usuario dijo «sí» en la ventana de permiso (una sola vez) o en Ajustes › Privacidad; al apagarla se borra su
  registro en el servidor (`POST /olvidar`). La zona (país, región y coordenadas a medio grado) la deduce el Worker de la conexión y NO guarda la IP. Mientras `stats.STATS_URL` esté vacío no se
  pregunta ni se envía nada (así se publicó el código: no pasa nada hasta desplegar). Para activarla: seguir `servidor/LEEME_DESPLIEGUE.md` (cuenta de Cloudflare del usuario, `wrangler deploy`),
  poner la URL en `stats.STATS_URL` (YA PUESTA: https://lole-stats.aprietob04.workers.dev) y publicar (1.24.0). Administrador: `admin_token` en `config.json` → Ajustes › Administrador (resumen + botón al panel). Pruebas: `CuentaAnonimaDeInstalaciones`
  (Python) y `servidor/prueba.html` (el Worker, sin Node: `python -m http.server 8123` en `servidor/` y abrir la página; debe acabar en «TODO BIEN»); vista previa del panel con datos inventados:
  `servidor/panel_demo.html`. Texto de privacidad: `docs/PRIVACIDAD.md` (mantenerlo cierto: no ampliar lo que se envía sin volver a pedir permiso).

**Ya publicado en la 1.22.25:**
- **Siguiente objeto en vivo con la familia de la Lágrima** (`shopping.py`): Muramana, Abrazo del serafín, El gran invierno y Diadema melodiosa no tienen receta en Data Dragon (se obtienen al transformarse Manamune, Bastón del arcángel, Llegada del invierno y Diadema susurrante), así que se proponía «comprar» Muramana teniendo Manamune o Manamune teniendo ya Muramana. Tabla `EVOLVES` + `base()`: lo que llevas y lo que trae la build se comparan en forma comprable. También: no se propone un segundo par de botas si ya llevas unas de nivel 2+, ni los objetos de misión del apoyo (Atlas/Brújula/Botín y sus mejoras), y «objeto contra los rivales» no repite una forma que ya llevas. 8 pruebas nuevas (`ObjetosQueSeTransforman`). Ampliado el 17/11: `shopping.norm` también reduce las variantes de modo (ids con prefijo: Arena 22xxxx, ARAM/Enjambre 32xxxx y 77xxxx…) al objeto base del mismo nombre, y `GUI.note_unknown_items` anota en el registro (diag.log) los ids de objetos de la partida que no están en el catálogo (parche 26.22 = Data Dragon 16.22.1, catálogo al día). **Mejoras de Ornn**: desde el 14.11 el objeto mejorado conserva el nombre y lleva una etiqueta «Obra maestra»; NO se sabe qué id da la API en vivo (el catálogo no trae variantes de Ornn). Si en una partida con Ornn sale la línea «Objetos en la partida que no están en el catálogo», ahí está el id para enseñárselo. NO visto en una partida real.

**Ya publicado en la 1.22.24** (pedido tras la 1.22.23):
- **Reinicio de «Partida» entre partidas**: `GUI.new_cycle()` (gui.py) se llama al empezar cola (Matchmaking/ReadyCheck/ChampSelect) y en la primera selección; borra plan, marcador en vivo (`live`, `live_at`, `live_aug`), jugadores, rival elegido a mano, avisos de compra, pestaña «Análisis» y `last_plan.json`, salvo que ya haya un plan de esta selección/partida. Antes cada cosa se reiniciaba en un sitio distinto y quedaban sueltas las mejoras de Mayhem y la pestaña Análisis. NO verificado en una partida real.
- **«Mejores campeones contra tus rivales»** (`ui_sections.CounterPicks`, entre Recomendado y Jugadores): rival de línea (5) y resto de rivales elegidos (3, por su línea habitual), con % y partidas del cruce (mínimo 200; si hay menos de 3, baja a 50 y avisa), marca «lo tienes» y «el mejor que tienes». Comparte la caché `Recs.COUNTERS` con la lista «Contra tu rival». Visto en la demo, no con una selección real.
- **Buscar actualizaciones sin cerrar**: pulsar el número de versión de la cabecera (`GUI.ver_note`) enseña «buscando… / al día ✓ / hay una nueva: X / sin conexión». Dos preguntas nuevas en la Ayuda (`contra_rivales`, `actualizar`).

**Ya publicado en la 1.22.23:**
- **Guía interactiva, capa A hecha** (petición del usuario del 15/11: un tour real que sirva también para preguntas concretas; decisiones: demostración en VENTANA APARTE, capas A y luego B, tras la revisión de un experto de onboarding): `ayuda.py` (qué es cada pantalla, cuándo la verás y de dónde sale; 14 preguntas con respuesta de una línea y buscador sin acentos) + `ui_help.py` (ventana «Ayuda de LOL-E», botón «?» en la cabecera y F1; «Enséñamelo» lleva a la pantalla). Pruebas: cada pregunta apunta a una página real y cada página de la barra tiene ayuda. **Capa B pendiente (el tour real)**: modo demostración en ventana aparte con cliente simulado y datos de ejemplo (franja fija «DATOS DE EJEMPLO», carpeta temporal, nunca escribe en la real), lecciones sobre la app real con tarjeta de narración (Anterior/Siguiente/Salir, teclado, «Paso n de N», borde ámbar + contorno discontinuo), pasos que apuntan a ids semánticos (`tour_id`) y comprobación que reproduce todas las lecciones antes de publicar; recorrido completo de 6 lecciones (~3:30: qué es y qué lee/seguridad; antes de jugar y buscar partida; selección, runas y builds; en partida; al terminar y revisar; de dónde sale y cuánto fiarme) y lecciones sueltas (enfrentamiento, aprender, personalizar, no veo datos). Capa C: oferta de 1 minuto en el primer arranque (tarjeta no modal en Inicio, una vez, nunca con partida en curso ni con historial ya existente) y contadores locales opcionales. Prioridad del experto: «no veo datos» y «no me fío» primero. Sin publicar.
- **Guía capa B, etapas 1-2 hechas (EN CURSO; el usuario pidió el 15/11 NO publicar nada hasta que esté completa y enseñarle avances y dudas)**: `demo_data.py` (historial, PL, análisis y equipos INVENTADOS, deterministas), `demo_mode.py` (`Demo`: carpeta temporal con la caché no personal + datos de ejemplo, la app real sin bucle de cliente, franja fija «DEMOSTRACIÓN», título «LOL-E · Demostración», escenas idle/queue/select/locked/game/end; se lanza con `LOL-E --demo` o `LOLE_DEMO_SCENE=game`), `demo_cliente.py` (antes herramientas/cliente_falso.py, que queda como atajo), `herramientas/demo_capturas.py` (recorre las escenas y captura). HECHO además: `tour.py` (lecciones como datos: 6 del recorrido, 19 pasos, ~4 min; tarjeta con Anterior/Siguiente/Salir/Saltar lección, «Más», teclado, borde ámbar + etiqueta «AQUÍ», desplaza hasta el elemento y la tarjeta se pone arriba si lo señalado está abajo), ids de elementos anotados con `kit.reg(id, widget)` en las pantallas (lista en `tour.REGISTRADOS`, comprobada por una prueba), botón «Ver la demostración guiada» y «Verlo en la demostración» en la Ayuda (`GUI.launch_demo`, proceso aparte con `--demo [--leccion=id,id]`), paso «La demostración guiada» en comprobar_todo (`LOLE_TOUR=1 demo_capturas.py`). También hecho: lecciones sueltas `OTRAS` (no veo datos, comparar enfrentamiento, qué campeón aprender, personalizar; `tour.py` admite `act` para acciones de la demo), enlazadas desde las preguntas de la Ayuda, y la oferta de primer arranque (`ui_sections.TourOffer`, tarjeta en Inicio, una vez, solo sin historial y nunca en la demo; ajuste `tour_offered`). `comprobar_todo` reproduce TODAS las lecciones (`LOLE_TOUR=todo`). AMPLIADO el 15/11 por petición del usuario («si tenías más ideas»: eligió las cuatro ideas): ahora son 17 lecciones (6 del recorrido + 11 sueltas: primera partida, no veo datos, afinidad, los 10 jugadores, sesión y patrón, ARAM/Arena/otros modos, compartir, enfrentamiento, qué aprender, personalizar, atajos y accesibilidad), 7 preguntas nuevas en la Ayuda, escenas `aram`/`arena`, un análisis de ejemplo por partida con patrón de derrotas para que salga el objetivo, **glosario** (`ayuda.GLOSARIO`, globos al pasar el ratón en KDA, Racha, PL, Mi rol…, solo en el Historial y los filtros de la selección) y **«Pruébalo tú»** (línea opcional `try_it` en algunos pasos; nada espera a que lo hagas). Nota de capturas: `demo_capturas.py` con PrintWindow puede salir con restos de pintado; `LOLE_PANTALLA=1` hace foto de la pantalla real y sale bien. Para revisar un recorrido: `LOLE_TOUR=<id de lección|todo>`. FALTA (decisiones del usuario del 15/11: oferta = tarjeta en Inicio): comprobar el empaquetado (`LOL-E.exe --demo` en el instalado), contadores locales opcionales (aún sin hacer), preguntar al usuario qué era su «otra cosa» en las lecciones, y su revisión final del tour completo antes de publicar. NO publicar hasta que el usuario lo diga (pidió que esté completo). Sin publicar.

**Incluido en la 1.22.22** (publicada):
- **«Tu año en LoL» rehecho** (feedback del usuario del 15/11: formato feo, datos anecdóticos mezclados con útiles, sin muestra ni fechas, y el bloque cambiaba de sitio al recargar): ahora dos secciones en fichas, «LO ÚTIL PARA MEJORAR» (victorias con el periodo, último mes frente a lo anterior, mejor campeón y «campeón a revisar», mejor/peor línea, mejor/peor franja, qué pasa tras perder 2 seguidas, KDA) y «CURIOSIDADES» (estilo, rachas con inicio y fin, día más intenso, partida más larga con fecha, más bajas, **con el que más mueres** —antes «el que más te mata», que confundía: es TU campeón—, horas). Cada dato dice sobre cuántas partidas y, si es una partida, cuándo. La imagen sale en dos columnas con el periodo. El bloque se coloca `after=head` (antes iba al final del resumen al desplegarlo). Sin publicar.

**Incluido en la 1.22.21** (publicada):
- **Tarjeta de la partida y estilo de juego** (`wrapped.render_game`, `wrapped.style`, `ui_analysis.share_button`; «sorpréndeme» del usuario el 15/11): botón en el análisis que guarda una imagen sobria de esa partida; y en «Tu año en LoL» un estilo de juego con nombre (kamikaze ≥0,42 muertes/min, superviviente ≤0,22, granjero ≥7 cs/min, vigía ≥1,5 visión/min, asistente ≥2,4 asistencias por baja, todoterreno) — guiño con umbrales aproximados.
- **Navegación lateral** (`ui_rail.RailNav`, banda ámbar `GUI.update_band`; el usuario pidió «Implementa la navegación» el 15/11 tras el prototipo v3): barra con iconos dibujados (`ui_rail.icon`) en lugar de las pestañas; ancho ≥900 muestra nombres; «Partida» se llama «En vivo» y se tiñe de ámbar con cola/selección/partida; banda ámbar con fase+campeón y botón Consultar/Volver a la partida. Las claves de página (Asesor, Partida, Enfrentamiento, Repertorio, Historial, Datos) y Ctrl+1…6 no cambian. Ajustes pedidos el 15/11 y hechos: **Datos dentro de Ajustes** (botón «Datos y fuentes de información ›» arriba del panel, que ahora se titula «Ajustes y datos»; ya no hay botón Datos en la cabecera), **reloj en la banda** (turno en la selección, reloj de la partida avanzado con el local desde la última lectura `live_at`) y **Repertorio se muestra como «Campeones»** en la barra (la clave de página sigue siendo Repertorio). Ajuste «Barra lateral» (Automática / Con nombres / Solo iconos; `rail_mode`) en Ajustes › Apariencia, y la «Pestaña inicial» usa los nombres de la barra. NO hecho: fundir las recomendaciones de la selección en esa página (necesitan el contexto de la selección en curso, así que siguen en el Asesor durante la selección). `herramientas/capturas.py` usa ahora PrintWindow (antes salía la ventana de quien miraba si otra tapaba la del monitor secundario).
**Incluido en la 1.22.20** (publicada):
- **«Tu año en LoL»** (`wrapped.py`, `ui_history.wrapped_block`; decisión del usuario del 14/11): pliegue en el resumen del Historial con cifras de «Este año» o «Todo el historial» (partidas, victorias, horas, KDA, mejor/peor racha, día más intenso, mejor franja, mejor campeón, el que más te mata, partida más larga) y botón «Guardar como imagen» (PNG 1080×1350, sobrio, `wrapped.render`). Necesita 10 partidas. Probado con datos de ejemplo y con el historial del proyecto; falta que el usuario vea la imagen con SUS datos y diga si quiere otros datos o diseño.
- **Espaciado único** (decisión del usuario del 14/11): `herramientas/espaciado.py` pasó los `padx/pady` de `ui*.py` y `gui.py` a la escala 0/2/4/8/12/16/24 (340 cambios, al valor más cercano y en empate al mayor; idempotente: se puede volver a ejecutar). Capturas antes/después en `herramientas/salida/espaciado_antes_*`, `espaciado_despues_*` y `espaciado_comparacion/`; sin errores a 560 y 1340. PENDIENTE: que el usuario apruebe el aspecto antes de publicar (queda algo más aireado: 6→8, 10→12). Tamaños fijos (`height=`, `width=`, `wraplength`) no se tocaron.


**Incluido en la 1.22.19** (publicada):
- **Temporizador del Barón** (`live.timers`, `LiveView.timer`): «El Barón aparece/reaparece en m:ss (estimado)» el último minuto antes de salir (20:00; 6 min tras caer; muertes de `BaronKill.EventTime`), solo CLASSIC. Larvas del Vacío: confirmado en la wiki oficial (aparecen a las 8:00, una sola vez, y se van a las 14:45; cambio del parche 25.09), así que `timers` avisa un minuto antes y mientras siguen sin matar. Dragón elemental: wiki oficial («Dragon pit», texto literal): aparece a los 5:00 y reaparece 5 min tras caer; `timers` lo avisa un minuto antes (muertes de `DragonKill.EventTime`) y deja de avisar con 4 dragones o un Ancestral (tiempos no confirmados). Heraldo de la Grieta (22/11, sin publicar): aparece a los 15:00, una sola vez, y se va a los 19:45 (wiki oficial: infobox y parche 25.09; una partida real tuvo `HeraldKill` a los 15:41); `timers` avisa el último minuto y «sigue en la Grieta hasta el 19:45» hasta que lo matan. Inhibidores (22/11, sin publicar): `timers` dice «Tu inhibidor / Un inhibidor rival reaparece en m:ss (estimado)» durante los 5 minutos que están caídos (wiki: reaparecen a los 5 min, sin cambios desde la V4.20; el evento `InhibKilled` trae el equipo DUEÑO de la estructura). La ficha final de las tarjetas de Inicio, si queda sola, ocupa todo el ancho (como en Historial).
- **Aviso de sesión antes de entrar en cola**: la tarjeta «Esperando la selección» de Inicio (`WaitCard.tilt`) repite la frase de `sesion.tilt_note` (2+ derrotas seguidas, con tu dato si hay muestra) cuando el cliente está conectado.
- **Dónde mueres** (`patrones.zone/death_spots/death_map/death_sentence`, línea tenue en el resumen del Historial): posición APROXIMADA de cada muerte (fotograma de minuto más cercano, error de hasta 30 s) clasificada en río / línea / jungla propia / jungla rival por geometría del mapa (la orientación azul abajo-izquierda es la de la Grieta; sin ver con una partida real). Solo con 12+ muertes localizadas y si una zona que no es tu línea concentra ≥40 %. Los límites de zona son una estimación: ajustar mirando muertes reales.

**Incluido en la 1.22.18** (publicada):
- **Tu sesión y tu forma** (`sesion.py`, `ui_history.session_lines`; propuesta del experto coach): en el resumen del Historial, si llevas 2+ derrotas seguidas lo dice con TU dato (victorias tras 2+ derrotas frente a normales, solo con 8+ partidas y diferencia ≥ 8 puntos) y tu mejor franja horaria (diferencia ≥ 12 puntos). Sin conclusiones con muestras pequeñas.
- **Registro de PL**: `diag.log` apunta ahora «Variación de PL (cola): +x PL, ahora …» o «no se pudo calcular (antes…, después…)» para cazar por qué falta el PL de algunas partidas reales (sin confirmar la causa).
- **Menos coste para el juego** (aviso de un compañero: tirones de fps aparentes; al usuario no le pasa): medido con el cliente falso, LOL-E gasta ~0 % de CPU en reposo y en partida (picos cortos de 15-45 % de un núcleo solo al cambiar de fase/pintar; 74-89 MB, 8-11 hilos). La causa NO está confirmada (puede ser otra cosa del PC). Medidas baratas: `gui.lower_priority` (prioridad «por debajo de lo normal» con `SetPriorityClass` y tipos explícitos; sin ellos fallaba en silencio), y con la ventana minimizada o oculta el bloque en vivo no se repinta (`GUI.hidden`, `on_map` pinta al volver). Ya estaba bien: la actualización automática espera a que no haya cola/selección/partida; la ventana solo es «siempre visible» en la selección por defecto (con «siempre» y el juego en pantalla sin bordes puede forzar la composición de Windows: preguntar al compañero qué ajuste usa y si tapa el juego). Si vuelve a pasar: pedir el registro y la hora exacta del tirón para cruzarlo con `diag.log`.
- (Retirado el 26/11/2026) El aviso en vivo de pico del rival directo se quitó a petición del usuario por las normas de terceros; no reintroducirlo.
- **Patrón repetido en tus derrotas** (`patrones.py`, línea naranja en el resumen del Historial; propuesta del coach): con los análisis guardados (`cache/analysis`, solo Grieta), si en ≥60 % de tus derrotas se da algo que en victorias es 25+ puntos menos (2+ muertes antes del min 15, 10+ CS por detrás en el 10, 1.000+ de oro por detrás en el 15), lo dice con las cuentas. Mínimos: 8 partidas, 4 derrotas, 3 victorias. Depende de que haya análisis guardados (solo se guardan los de partidas vistas/terminadas con la app); si salen pocos, plantear analizar el historial en segundo plano. **Objetivo de la partida**: con ese patrón, la pestaña Partida (en selección y en partida, solo Grieta) muestra una frase «Tu objetivo: …» (`patrones.goal`, `ui_game.goal_text`). **Evaluación al acabar** (`patrones.result`, cabecera de «Análisis»): «Objetivo cumplido / no cumplido: …» según el patrón vigente. (Sin publicar: candidata a 1.22.19.)
- Ideas de los expertos aún sin hacer: temporizador del heraldo y de los inhibidores, mapa visual de muertes (la frase de zonas ya está); de diseño: compactar el resumen del Historial en estrecho, ficha «Racha» sola, controles de Selección en una barra, pie de op.gg más tenue.


**Incluido en la 1.22.17** (publicada): Historial: el resultado se ve sin mirar al chip de la derecha (franja gruesa a la izquierda y aro de color en la foto, fondo liso; `ui_history.row`). La actualización automática funciona (el usuario pasó solo de 1.22.5 a 1.22.9).

**Incluido en la 1.22.11** (publicada; `python herramientas/estado.py` muestra si hay algo nuevo sin publicar):
- **Pestaña Repertorio propia**, entre Enfrentamiento e Historial (antes estaba escondida en la tarjeta de logros del inicio). Ctrl+1…6;
  el Historial pasa de Ctrl+4 a Ctrl+5.
- **Corrección de un interbloqueo real de la ventana**: un finalizador de Tkinter ejecutado por el recolector de basura desde otro
  hilo dejaba la ventana congelada para siempre. Ahora el recolector solo corre en el hilo principal (`GUI.gc_tick`).
- **Partida en vivo** (`live.py`, `ui_live.py`, `augments.fetch_live`): en «Partida», durante la partida, marcador, objetivos y los 10
  jugadores con nivel, bajas, farmeo, objetos y oro en objetos, más una lectura de los objetos rivales (tipo de daño y defensas).
  Se repinta solo ese bloque cada ~10 s. Interruptor en Ajustes (`live_enabled`). **Probado con datos inventados y con el bucle contra el
  cliente simulado; NO visto aún con una partida real** (los nombres de los eventos de dragón/barón/heraldo y quién los mata son según la
  documentación de la API; las muestras reales que tenía el usuario eran de Mayhem y no los traen).

- **«Siguiente objeto de tu build» en el bloque en vivo** (`shopping.py`, `ui_live.buy_hint`): con tu oro y lo que llevas, cuál es el siguiente objeto de tu
  build de la web y cuánto te falta restando los componentes que ya tienes (recetas de Data Dragon: `items.py` pasa al esquema 4 y añade `from`; sin red conserva el
  esquema anterior y esta frase no sale). Probado con la build real de Lolalytics y el catálogo real; solo con datos en vivo inventados.
- **El pie de la ventana** ya no se queda en «Conectado. Cargando tus datos…» una vez cargados los datos.
- **Corrección del cierre de partidas tras ESQUIVAR** (hallazgo de un escenario nuevo del cliente simulado): al acabar una selección sin que
  empezara partida, el motor daba por terminada la partida ANTERIOR (decía «Partida terminada», la reanalizaba, esperaba hasta 8 veces si
  el rango no se había movido y guardaba «0 PL» para ella, pudiendo pisar su variación real). Ahora `played` distingue esquivar de jugar, el
  motor espera si la fase sigue en «ChampSelect» y `analysis.save_lp` no sustituye una variación real por un 0.
- **Tu partida frente a tu media** (`analysis.vs_average`, `average_lines`): bajo el titular del análisis, tu KDA y farmeo frente a tu media con ese
  campeón (o en el modo si hay menos de 3 partidas); marca bueno/malo solo si se aleja un 25 %.
- **Tu rival directo en el bloque en vivo** (`live.duel`, `duel_line`): nivel, objetos y marcador frente a él, con «va por delante» solo si la
  diferencia es clara (≥ 15 % y ≥ 500 de oro).
- **Pruebas del bucle ampliadas** con el cliente simulado: esquivar, caída del cliente a mitad de selección, ARAM y Arena, reconexión, cuenta
  desconocida que luego aparece (el reloj del test avanza ~40 s por paso), y las sesiones raras que antes comprobaba `test_modes.py` (que
  necesitaba el cliente real). Construcción diferida de los controles de filtros (ahorra ~30 ms por repintado de la selección, medido a/b).

**Incluido en la 1.22.12** (publicada):
- **Fuentes externas más robustas**: si Lolalytics no responde, la build y el meta usan lo último guardado y lo dicen («No se pudo actualizar ahora…»); si la página cambió de formato, el mensaje lo explica en vez de decir que no hay build. Lo mismo para las builds de op.gg y las tendencias. Además: el meta rechaza tasas de victoria fuera de escala y el puesto de op.gg no se borra si la página lo pierde. Pruebas con red simulada (`BuildSinRed`, `MetaSinRed`, `MetaFormato`, `Op_ggSinRed`, `PuestoOpgg`).
- **«Qué aprender» en Repertorio** (`learn.py`): si una línea que juegas mucho depende de un solo campeón, propone un segundo de los que tienes con buena tasa en el parche. Solo sale con 8+ partidas en la línea; probado con datos de ejemplo (captura 18).
- **Ficha «Tus PL guardados»** en Rango y logros del inicio: línea de PL acumulados por partida clasificatoria (`analysis.lp_series` sobre `lp.json`); solo se ve con 3+ partidas con dato. Probado con una serie de ejemplo (captura 17b).

**Incluido en la 1.22.13** (publicada):
- **Remake en el bucle** (`history.is_remake`, escenario `remake` del cliente simulado): al acabar una partida anulada no se espera hasta 64 s a un cambio de PL que no llegará ni se guarda una variación de 0.
- **Tu partida frente a tu media, con daño y visión por minuto** (`analysis.vs_average`: `dpm`, `vpm`; la visión solo en la Grieta).
- **Revisión del código** (`code-review` alto sobre lo acumulado tras la 1.22.12): corregidos 9 hallazgos. La reserva sin red solo se usa si encaja (misma región en tendencias, mismo rango en el meta); una build obsoleta se reintenta cada 5 min; la marca «últimos datos guardados» se ve en la build de ARAM y en las botas de op.gg (las tendencias obsoletas no avisan en pantalla); las medias por minuto cuentan los ceros reales.
- **Aviso sonoro al poder comprar** el siguiente objeto de tu build (`GUI.buy_alert`, ajuste `buy_alert`, una vez por objeto; usa «Avisos sonoros»). Nota del botón de diagnóstico con la guía de qué enviar.
- **Objeto contra los rivales** en el bloque en vivo (`shopping.counter_item`, `ui_live.counter_hint`): un solo objeto de tu cantera (penetración si acumulan defensa; si no, armadura o RM contra su daño dominante). Solo datos en vivo inventados; captura 10d.
- **Informe de diagnóstico más completo** (`health_lines` y los ajustes relevantes en `copy_diagnostics`): esquema de datos, partidas de la Grieta con línea de regla antigua o sin línea, PL guardados, edad del meta y de las builds.

**Incluido en la 1.22.14** (publicada), hallado con una partida real el 14/11/2026:
**Incluido en la 1.22.16** (publicada):
- **Rango estimado hacia atrás** (`lpseries.estimate`, `ui_lp`): las partidas sin PL guardado se estiman con las medianas propias de PL por victoria/derrota, ancladas en los puntos reales y las fotos de op.gg; a trazos, interruptor «Solo reales». Fuentes revisadas: LCU solo rango actual, op.gg ~10 días (se acumulan), League of Graphs bloqueado; no se probaron endpoints no documentados de op.gg.

**Incluido en la 1.22.15** (publicada):
- **Gráfica de rango: el tramo no cambiaba nada** (aviso del usuario con su historial real: solo 6 puntos de Solo/Dúo, todos entre el 09 y el 11/11, así que 7, 30, 90 días, año y todo contenían lo mismo). Ahora el eje es el tramo elegido aunque el historial sea más corto, y una nota dice desde cuándo hay datos guardados. Idea pendiente: reconstruir hacia atrás una estimación de PL con las victorias y derrotas del historial (225 partidas) marcada como estimada; no se ha hecho por la imprecisión (LP por partida varía ~14 a 26).

- **Gráfica «Tu rango en el tiempo»** (`lpseries.py` + `ui_lp.py`; sustituye a la ficha «Tus PL guardados» y a `analysis.lp_series`): visible siempre en Inicio › Rango y logros, con eje de fechas, rango real (divisiones marcadas), filtros 20 partidas / 7 / 30 / 90 días / este año / todo, cola Solo-Dúo o Flexible, y al pasar el ratón un cuadro con el icono del campeón, resultado y PL de la partida (no se dibujan iconos por partida: no cabrían). Dos fuentes: `lp.json` (partidas vistas por LOL-E) y las FOTOS DIARIAS de rango del perfil de op.gg (`lpHistories`, solo trae ~10 jornadas; `save_lp_snapshots` las acumula en `opgg_lp.json` cada vez que se actualiza op.gg). Líneas de referencia del cliente (pico de la temporada y fin de la anterior) si caen dentro del tramo. **Rango de todas las temporadas: no hay fuente viable** (League of Graphs está tras Cloudflare y se apunta solo mientras sigue la cuenta; el cliente solo da la temporada actual y la anterior; op.gg ~10 jornadas; la API de Riot no tiene historial de PL). Pendiente de ver con datos reales; el formato de la etiqueta de división de op.gg en rangos no apex (`label`) no se ha visto (solo Maestro+ en la muestra pública).
- **Rediseño del «en vivo»** (opinión del usuario tras su partida real: recargaba mucho, era largo y tapaba la build y las runas): `ui_live.LiveView` se construye UNA vez y `update()` solo cambia lo que cambió (sin repintar); tira compacta arriba (reloj, barras de bajas y de oro en objetos, objetivos con color de quién va por delante, siguiente compra, objeto contra rivales, rival directo) y los diez jugadores en un pliegue («Los 10 jugadores en directo», emparejados por línea en ancho, apilados en estrecho), colocado DEBAJO de la build y las runas. Orden de la pestaña Plan: tira, campeón y rival, build/runas, pliegue de jugadores, tablero, claves, duelo, guía.
- **Runas con opciones**: `builds.parse_rune_pages` / `fetch_rune_pages` (endpoint `ep=rune` de Lolalytics): «Más usada» y «Mayor % de victorias» con su % de victorias, uso y partidas; selector en la fila Runas.
- **Pantalla en blanco al acabar la partida** (vista en la partida real del 14/11): al terminar, la pestaña pasa sola a «Análisis» y, si estabas desplazado abajo en el bloque en vivo, el desplazamiento quedaba fuera del contenido. `GameView.refresh` vuelve arriba al cambiar de pestaña o de partida (captura `10e_fin_con_scroll`).
- **Variación de PL no guardada** en esa partida (`lp.json` sin entrada nueva; «esperas 0»): `rank_before` salía vacío. Ahora el rango previo se lee al encontrar partida (`rank_snapshot`, se reintenta en cada fase hasta empezar) y el registro dice «Rango antes de la partida…» o «Sin el rango de antes…». **Causa exacta no confirmada**: mirar el `diag.log` de la próxima partida clasificatoria.
- **Torres e inhibidores contaban 0 en partidas reales**: el código real es `Turret_TOrder_…` / `Inhib_TChaos_…` y `live._side` esperaba `_T1_/_T2_`. Corregido (acepta ambos formatos), con la muestra real: 3 y 7 torres, 2 inhibidores. Los eventos `DragonKill`, `HeraldKill` y `BaronKill` SÍ eran correctos (nombre y equipo por `KillerName`); además existe `HordeKill` (larvas del vacío), ahora se cuenta («Larvas»).

***Pendiente de ver en la realidad*** (no se puede cerrar sin el usuario o sin otra partida):
1. La instalación del usuario corría la 1.22.9 el 13/11 a las 17:59: basta con cerrar y abrir LOL-E fuera de cola para pasar a la
   1.22.10. Después, en su `diag.log` debe aparecer «Partidas antiguas recalculadas con su detalle…», y su Historial/Repertorio no deben
   tener toplanes como jungla.
2. La selección de campeón y «Partida» (incluido el bloque en vivo) en pantalla durante una partida real. Capturar la ventana del usuario
   con `PrintWindow` (la captura normal sale con lo que tape la ventana).
3. El compañero a quien «no le salen» los jugadores de la partida: sin reproducir. Pedirle el informe de diagnóstico (Ajustes).
4. **Decisiones del usuario del 14/11/2026** (las pidió una por una): (a) **espaciado único: SÍ, en todo**, con una escala corta (4/8/12/16/24) y capturas de
   antes y después que él apruebe antes de publicar; (b) **rediseño de navegación: PROTOTIPO PRIMERO**: hecho `docs/rediseno/prototipo_v3.html` (14/11/2026, ábrelo en el navegador; simula las fases); falta que el usuario lo revise; NO tocar código hasta que lo apruebe; (c) **instalador firmado: DEJARLO PARA MÁS ADELANTE** (solo lo usan él y compañeros de
   confianza; se retoma si quiere compartir LOL-E con más gente); (d) **«Wrapped» de fin de temporada: HACERLO AHORA**, sobrio (prefiere diseños limpios), con captura
   para que lo apruebe y exportable como imagen. Pendiente aparte: el rendimiento del pintado (pide menos elementos por pantalla).

**Borrador de las notas de la 1.22.11** (pegar en `novedades.py` y `NOTAS_DE_VERSION.txt` al subir la versión):
- nuevo: «La pestaña Repertorio tiene ya su propio sitio en la barra, entre Enfrentamiento e Historial (antes estaba al final de la
  pantalla de inicio). Atajos: Ctrl+1…6.»
- nuevo: «En directo, en Partida: marcador, torres, dragones y heraldos, y los cinco rivales con su nivel, bajas, farmeo, objetos y oro en
  objetos, con una lectura de qué daño llevan y cuánta defensa acumulan. Se puede desactivar en Ajustes.»
- nuevo: «En el bloque en vivo, tu siguiente objeto de la build con lo que te falta de oro (restando los componentes que ya llevas) y cómo vas frente a tu rival directo.»
- nuevo: «Al terminar la partida, tu KDA y tu farmeo frente a tu media con ese campeón.»
- arreglo: «Si esquivabas una partida, LOL-E daba por terminada la anterior (la reanalizaba, esperaba y podía borrar su variación de PL). Ya no.»
- arreglo: «Corregido un fallo raro que podía dejar la ventana congelada para siempre (un objeto de la interfaz se destruía desde otro
  hilo mientras la ventana esperaba a ese hilo).»

## Desde la 1.34.0 (nota añadida el 09/12/2026)

Este archivo dejó de recibir entradas por sesión tras la 1.33.2. Lo posterior está en: `novedades.py` y `docs/NOTAS_DE_VERSION.txt` (qué cambia en
cada versión, 1.34.0 a 1.38.0), `docs/CONTINUAR.md` §9 (registro de actualizaciones con el porqué y lo visto en real) y `docs/GRANDES_CAMBIOS.md`
(el plan escalable: reparto de módulos, migraciones, comprobación del proceso). Para saber qué pasó en una fecha concreta, `git log`.

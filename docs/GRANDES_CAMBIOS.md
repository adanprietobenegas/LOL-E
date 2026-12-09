# LOL-E · Grandes cambios para las próximas versiones

Preparado el 06/12/2026 (código en 1.37.1; lo marcado «en local» no está publicado ni en un commit). Complementa a `PLAN_DE_FUTURO.md`, que en varios puntos va por detrás de lo
que ya existe (el resumen «Tu año en LoL», el antes y después del parche, «Dónde mueres» en frase… están hechos).

## Ya preparado en local (candidato a 1.38.0)

| Qué | Dónde | Estado |
|---|---|---|
| **Mapa de tus muertes**: cada muerte se guarda con su punto exacto (el cliente lo da en todas) y el Historial enseña un mapa plegable «Dónde mueres» con filtro por momento (antes del 15, 15 a 25, después del 25), frases solo con 12+ muertes y el aviso de cuántas son exactas y cuántas aproximadas | `muertes.py`, `ui_history.deaths_block`, `analysis.compute` | Probado con pruebas y capturas con datos inventados; revisado por expertos y corregido (ver `CONTINUAR.md`, sección 8, punto 7); falta verlo con tus muertes reales |
| **Muertes marcadas en «Ruta en el mapa»** del análisis (triángulos en el punto exacto) | `ui_analysis.path` | Probado: 12 triángulos para 12 muertes |
| Arreglos de la 1.37.1 vista en partida: aviso viejo en Inicio, tiempos «en 45 s», aviso de carga de la selección, «podría ser X o Y» en el selector de rival | `gui`, `live`, `ui_opp` | Probados; falta verlos en partida |

**Hecho en local (propuesta 1):** `backfill.py` ya rehace en segundo plano los análisis antiguos sin punto de muerte (`stale`, solo en reposo, una cada 4 s, máx. 3 intentos por partida).

## Propuestas grandes, por orden de lo que recomiendo

| # | Cambio | Por qué | Esfuerzo | Riesgo | Decide el usuario |
|---|---|---|---|---|---|
| 1 | **Rehacer los análisis antiguos en segundo plano** (para el mapa de muertes y para que los patrones tengan más partidas) | Sin esto el mapa tarda semanas en llenarse; el cliente solo guarda las líneas de tiempo de las últimas partidas, así que cuanto antes mejor | S | b (solo lee) | No |
| 2 | **Rendimiento del pintado de la selección**: hoy 1,2 s en total (0,7 s las recomendaciones), con LoL abierto más. El 80 % es Tk creando y destruyendo widgets (`tkapp.call`, 1,06 s de 1,32); `clear` solo cuesta 0,3 s. La vía es reutilizar los widgets de una tarjeta cuando solo cambian los datos, en vez de reconstruirla | Es lo que ve el usuario en cada selección. **08/12/2026:** medido de nuevo (1,0 s entera; recomendaciones 0,6 s, sin cambios 1 ms); ya se pinta tarjeta a tarjeta y ahora en el orden de pantalla, así que esto NO explica por sí solo los ~26 s en blanco vistos con la 1.37.1. Antes de reutilizar widgets, mirar los tiempos que ahora deja `diag.log` en partida real | L | m | No, pero con capturas antes y después |
| 3 | **Plan de entrenamiento semanal**: con tus patrones (muertes tempranas, farmeo, visión) propone UNA cosa por semana y dice al final si se cumplió, con tus partidas | Cierra el círculo objetivo → análisis → progreso; hoy el objetivo es de una partida a otra | M | b | Sí: qué quiere medir |
| 4 | **Varias cuentas** con selector y comparación | El historial ya es por cuenta; falta la pantalla | M | b | Sí |
| 5 | **Coaching con IA** sobre tu partida o tu semana | El mayor salto de valor, pero implica clave de API o coste y sacar datos del PC | L | a (privacidad) | Sí, y con consentimiento claro |
| 6 | **Instalador firmado** y reputación en SmartScreen | Quita avisos de antivirus a quien lo instale. **Mirado el 08/12/2026:** gratis con SignPath Foundation (vale la licencia MIT; pide construir en CI, dos pasos, política de firma en la portada, aprobar cada versión; la admisión es discrecional y no dice si vale un solo mantenedor; figura su nombre, no el del autor); de pago, Certum para código abierto (unos 50-70 €, sale el nombre real); Azure no admite particulares de Europa. Firmado puede seguir avisando hasta ganar reputación | M | b | Sí |
| 7 | **Orden en la arquitectura** (ver sección siguiente): `nucleo.py`, pruebas de imports y de tamaño, partir `ui_sections`, sacar el asesor y el cliente de `lol_advisor`, diccionarios de eventos y vistas, máquina de estados del bucle | Hace seguros los cambios grandes futuros | S a L por pasos | b a m | No |
| 8 | **Otros idiomas y regiones** | Solo si se abre a más gente | L | m | Sí |

Recomendación: 1 ahora (es pequeño y alimenta lo ya hecho), después 2 (lo que más se nota) y 3 (lo que más aporta a mejorar). 5 y 6 solo si quiere abrir LOL-E a más gente.

## Lo que se midió hoy (06/12/2026, sin cliente de LoL abierto)

Mediana de pintado (ms): inicio 840 · selección entera 1.200 (Recs 700, Turno 320, contrarrestos 360, rivales 300) · partida/plan 1.090 · enfrentamiento con rival 1.240 ·
historial entero 650 · datos 200 · ajustes 390. Un cambio sin novedad en la selección cuesta 1 ms.

## Arquitectura: diagnóstico (revisión de un arquitecto, 06/12/2026, solo lectura y medido con `ast`)

**Qué hay:** 88 módulos planos en la raíz, ~29 000 líneas. Sin ciclos en los imports de arriba, pero **85 imports perezosos** (gui 15, ui_sections 14, demo_mode 12, ui_game 10) y,
contándolos, **un único ciclo de 48 módulos** (casi toda la UI más analysis, patrones, backfill…). Tiene una sola causa: `lol_advisor.py` hace dos papeles, biblioteca básica
(29 módulos le piden 49 nombres: `CACHE` ×79, `log_exc` ×60, `name` ×42, `DD_VERSION`, `save_conf`…) y programa principal (importa `gui`, `ui_kit`, `demo_mode`). Quitadas las
aristas hacia él solo queda `temas ↔ ui_kit`.

**Grandes de verdad:** `ui_sections` (2973 líneas) son 23 clases de tarjeta independientes en un archivo (partirlo es fácil; `Recs` sola son 812 líneas y es delicada: 700 ms de pintado);
`gui.GUI` (2317 líneas, 124 métodos); `lol_advisor` mezcla cliente LCU, op.gg, puntuación del asesor (~600 líneas), configuración, registros, consola y autotest. Funciones de más de
100 líneas: `lol_advisor.run` 381, `gui.build_dock` 275, `analysis.advice` 188, `ui_build.render` 151, `gui.handle_event` 138, `ui_game.plan_tab` 128, `load_player_data` 127.
Módulos de datos que importan Tk: `novedades`, `pistas`, `wrapped`, `demo_mode`. Ya hay un bus de eventos informal (el hilo manda `(kind, …)` y `handle_event` lo reparte) y la prueba
del empaquetado ya compara `AUTOTEST_MODULES` con la carpeta. Los 457 tests están en un solo archivo de ~5 500 líneas.

**Qué NO hacer:** reescribirlo todo (se pierde lo aprendido del cliente y no se puede probar en partida cada vez), frameworks nuevos (Qt, asyncio, inyección de dependencias: no arreglan
la mezcla de responsabilidades y añaden riesgo al empaquetado), pasar a paquetes de carpetas antes de romper el ciclo (solo mueve archivos).

**Hecho el 06/12/2026 en local (sin commit; 465 pruebas; recorrido completo de capturas sin errores; falta verlo en una partida real):**
- `nucleo.py` (rutas, ajustes, registros, JSON, `scrub`), `cliente_lcu.py` (`find_client`, `LCU`, `CTX`), `asesor.py` (puntuación y recomendación, `META`) y `arranque.py` (`main`, autoprueba, consola) salen de `lol_advisor.py` (de 2 198 a ~1 070 líneas). El ciclo de 48 módulos ya no existe: solo queda `temas ↔ ui_kit` (los dos son de pantalla).
- `ui_sections.py` (2 973 líneas) se parte en `ui_section` (base y ayudas), `ui_inicio`, `ui_seleccion`, `ui_recs`, `ui_parche_tarjetas`; el archivo antiguo solo reexporta.
- `GUI` se reparte en `gui_dock`, `gui_eventos` (un método `_ev_<tipo>` por evento en vez de 25 `elif`), `gui_updates`, `gui_sonido` y `gui_vivo` (de 2 413 a ~1 390 líneas); una sola lista de pantallas (`view_boxes`, `PAGE_VIEW`).
- Pruebas que lo protegen (`EstructuraDelCodigo`): los módulos de datos no importan la ventana, no hay ciclos nuevos (cuentan los imports dentro de funciones) y ningún módulo crece sin control (800 líneas, o su límite si ya era mayor).
- Regla nueva: lo que `nucleo` guarda y cambia (`CACHE`, `DD_VERSION`, `CONF_FILE`…) se lee siempre como `nucleo.X`; las pruebas lo cambian ahí. Al parchear una tarjeta en pruebas, se hace en el módulo que la define, no en `ui_sections`.

**Decidido NO hacer ahora, con el motivo:** (6) máquina de estados de `lol_advisor.run`: son ~380 líneas con unas 25 variables compartidas en un solo `while`; hacerlo bien exige un objeto de estado y solo se comprueba de verdad en partida, así que debe hacerse con el usuario presente y sin partida en curso; (8) paquetes de carpetas: solo mueven archivos y obligan a cambiar PyInstaller y todas las herramientas, sin quitar ningún acoplamiento más; (2) quitar Tk de `novedades`, `pistas`, `wrapped`: son módulos de pantalla con nombre de datos, no hay ganancia real (y `temas ↔ ui_kit` comparte estado de paleta por diseño).

**Orden recomendado, cada paso un commit que se puede revertir y se prueba con las pruebas, `capturas.py` y `comprobar_todo.py`:**

| Paso | Qué | Esfuerzo | Riesgo |
|---|---|---|---|
| 1 | `nucleo.py` (rutas, `CACHE`, configuración, registros, `name`, `DD_VERSION`) con `lol_advisor` reexportándolo; después cambiar los 29 módulos. Quita el ciclo de 48 módulos. Ojo: `DD_VERSION` se reasigna con `global`, leerlo siempre como `nucleo.DD_VERSION` | S | b |
| 1b | Dos pruebas que protegen lo hecho: «los módulos de datos no importan Tk ni `ui_*`, y no hay ciclos contando los imports perezosos»; y «ningún archivo crece más de lo que es hoy (lista congelada) y los nuevos no pasan de 800 líneas» | S | b |
| 2 | Sacar la parte de Tk de `novedades`, `pistas` y `wrapped`; romper `temas ↔ ui_kit` | S | b |
| 3 | Diccionarios `{evento: método}` en `handle_event` y un único `VIEWS` para `show_view`/`effective_view` | S | b |
| 4 | Partir `ui_sections` en `tarjetas/inicio`, `seleccion`, `recs`, `parche`; `ui_sections` queda de fachada (los tests lo importan 12 veces) | M | b |
| 5 | Sacar `asesor.py` y `cliente_lcu.py` de `lol_advisor` con reexportación; partir los tests por módulo a la vez | M | m |
| 6 | Máquina de estados para `run` (tabla fase → manejador, probada con `cliente_falso`). Solo se ve de verdad en partida: hacerlo con el usuario jugando a mano, nunca durante una partida | M | m |
| 7 | Mixins de `GUI` (`dock`, `eventos`, `navegacion`, `banda`) | M | m |
| 8 | Paquetes de carpetas (`nucleo/`, `datos/`, `cliente/`, `ui/`, `app/`) con los módulos de la raíz como fachada una versión | L | m |

**Qué se rompe al mover:** PyInstaller (comprobar con `--autotest` en el ejecutable; los paquetes necesitan `__init__.py`), rutas con `__file__`/`_MEIPASS` (`lol_advisor`, `claves`,
`ui_kit`; centralizar en `nucleo`), las herramientas que insertan la raíz en `sys.path`, y 123 pruebas que reasignan atributos de módulos (hay que parchear el módulo de destino, no la
fachada); `gui.py:259` relanza la app con `core.__file__`.

**Trampas:** mover a paquetes antes de quitar el ciclo; tocar `run` sin poder probarlo en partida real; mezclarlo con la mejora de rendimiento de la propuesta 2; partir `Recs` por dentro.
**Antes de añadir más funciones:** pasos 1 y 1b (menos de un día, sin cambiar el comportamiento).

## Hacia algo escalable: auditoría de pruebas, publicación y estructura (07/12/2026, solo lectura, medido con `ast`/`grep`/`wc`)

Dos revisiones independientes (calidad/release y arquitectura) sobre 102 módulos y 29,6 k líneas. Nada de esto está hecho todavía; el orden es una propuesta. Cada paso, un commit
reversible, con pruebas + `capturas.py` verdes antes de seguir, y nunca tocando `run` ni abriendo ventanas con partida en curso.

### Lo que más pesa hoy

1. **Pruebas no herméticas** (el mayor): 69 de 460 tests leen `cache/` real y hacen red (`load_champions`); en una máquina limpia darían verde falso o abortarían. Escriben en el `cache/` real;
   hay 31 parcheos manuales de `nucleo.CACHE` y 43 `mkdtemp` sin limpiar. Todo en un solo archivo de 5 600 líneas, con clases por fecha («VistoEnLaPartidaDel29») y no por módulo.
2. **Registros escritos a mano**: una pantalla nueva toca `gui.py` en 7 sitios y otros 7 archivos; una tarjeta, 5; un modo, ~24 módulos comparan `mode["kind"]` y la cola 2400 (Mayhem) está
   escrita a mano en 8 sitios (ARAM = {450, 720, 2400} duplicado en 3 módulos). Cada página tiene tres identificadores (etiqueta, clave, vista) y las etiquetas en español hacen de claves.
3. **Patrón de datos asíncronos copiado 9 veces** («cargando» + error con hora + hilo + `notify`, TTL distintos) y «leer JSON con `ts` y TTL, si no descargar» reimplementado ~17 veces.
4. **`lol_advisor.run`**: 381 líneas, 75 locales, 17 `getattr(ui, "x", noop)` (contrato implícito). Ya hay 25 pruebas de flujo con `ClienteFalso`, que es la red para tocarlo.
5. **El «plan» de la partida lo construye y guarda la ventana** (34 accesos a `ctx["plan"]` en 5 archivos), cuando es lógica pura.
6. **Sin contrato con el cliente**: `demo_cliente.py` está escrito a mano; si Riot cambia un campo, el falso sigue en verde. **Sin regresión visual** (solo «errores: 0»).
7. **Release**: la versión se escribe a mano en 4 sitios; 6 contadores de versión de datos sueltos y `config.json` sin versión; sin copia previa al migrar historiales; `comprobar_todo` es
   100 % secuencial (7-16 min según el documento) y las demos avanzan por reloj (~50 s fijos cada una); sin CI, sin linter, `requirements.txt` sin versiones.
8. **Diagnóstico sin telemetría mejorable**: `error.log` sin versión, sin `faulthandler`, sin marca de «cierre limpio», 377 `except Exception` (muchos silenciosos).
9. **Higiene**: 7 `import lol_advisor as core` muertos; 10 claves de `conf` usadas pero no declaradas; herramientas obsoletas (`demo_live`, `shots2`, `test_modes`); la lista de archivos personales
   a excluir existe 3 veces y no coincide; `herramientas/salida/` pesa ~400 MB (ignorada por git); `draft5.py` va en el .exe pero no en `AUTOTEST_MODULES`.

### Plan por fases (S = horas, M = un día, L = varios)

**Hecho el 07/12/2026 en local (sin commit): A1-A4, B1, B2 (`contratos.py`), B4 (trazas del bucle), C1 (parcial: `_comun.py`), C2 (workflow y requisitos fijados), D1 (`recurso.py`, 5 de 9 sitios) y D2 (`cliente_lcu.escribir`).** **Y el 08/12/2026, también en local: C1 (en lo importante; sin el lanzador `python -m herramientas` ni `limpiar`), B3, C3 (sin pasar las demos a eventos), D3-D6 y E1-E3.** **Y el 09/12/2026 (D6 en lo grande, sin commit): `ui_inicio`, `ui_seleccion`, `ui_patch` y `ui_analysis` partidos en módulos nuevos (ver CONTINUAR §9), comprobado con capturas antes/después.** Falta E4 (firma de actualizaciones: necesita una decisión del usuario), el registro de tarjetas de D4 y verlo en partida real. Detalle en `CONTINUAR.md` §8 punto 9.

| Fase | Paso | Esf. | Riesgo | Qué desbloquea |
|---|---|---|---|---|
| **A. Base segura** | A1 `LOLE_DATA_DIR` en `nucleo` + `nucleo.datos_en(tmp)` (context manager) + datos mínimos inventados en `tests/fixtures/` + prueba base que no toque `cache/` ni la red; los `skipTest` por falta de `cache/` pasan a fallar | S | b | Todo lo demás (CI, paralelo, no ensuciar datos reales) |
| | A2 Quitar los 7 imports muertos de `core`; `modos.py` con las colas y la familia de modo (sustituye constantes duplicadas y `kind ==`); declarar las 10 claves de `conf` + prueba ast que prohíba claves sin declarar; `nucleo.ruta(*partes)` | S | b | Menos acoplamiento a lo pesado |
| | A3 `ruff` solo reglas `F` y `E9` (nombres sin definir, imports sin uso, sintaxis) + hook local `.githooks/` con una comprobación de datos personales sobre `git ls-files`; `.gitattributes` para acabar con el EOL mixto; arreglar el `SyntaxWarning` y recortar §2 de `CONTINUAR.md` | S | b | Habría cazado los fallos de la migración |
| | A4 Prueba de capas por prefijo en `EstructuraDelCodigo` (0 `nucleo`/`safeio` · 1 cliente y fuentes · 2 lógica · 3 `ui_*` · 4 `gui*` · 5 `arranque`/`app`/`demo_mode`; un nivel solo importa de menores; excepciones de hoy congeladas) | S | b | El 90 % del valor de los paquetes de carpetas, sin moverlos |
| **B. Pruebas** | B1 Partir `tests_unitarios.py` por área en `tests/test_<módulo>.py` con un script ast (cada clase al módulo que más cita), `tests/base.py` común, y `herramientas/tests_unitarios.py` como atajo; separar las de proceso (docs, publicación) y marcar rápidas/lentas/ventana | M | b | `--rapidas` en 1-2 min por cambio |
| | B2 `contratos.py`: por endpoint, campos y tipos que LOL-E lee de verdad; se aplica a `demo_cliente` y a `prueba_cliente_real.py` (avisa de qué campo cambió Riot). Sin grabaciones reales en el repo público | M | b | Único test que detecta cambios de Riot antes que el usuario |
| | B3 Regresión visual en dos capas: volcado de textos y nº de hijos por tarjeta a JSON y comparación con una base (estable, sirve en CI); y `capturas.py --comparar <carpeta>` por píxeles solo local | M | b | Necesario antes de la mejora de rendimiento del pintado |
| | B4 Pruebas de huecos del bucle (disco lleno, selección que se confirma con segunda lectura, sonda en vivo de Mayhem, partida nueva con la anterior sin cerrar) + **prueba de traza** (eventos a la ventana + líneas de `diag` por escenario, idéntica antes y después de refactorizar) | S | b | Red para tocar `run` |
| **C. Herramientas y CI** | C1 `herramientas/_comun.py` (raíz, `partida_en_curso()`, posición de ventana configurable por entorno y neutra por defecto, `PrintWindow`, una sola lista de personales) y `python -m herramientas <cmd>` con registro (descripción, ¿necesita cliente?, ¿abre ventana?); todas las que abren ventana o construyen pasan por `partida_en_curso()`; borrar las obsoletas; `limpiar` de `salida/` | M | b | Tabla de herramientas generada, no a mano |
| | C2 CI en GitHub Actions (`windows-latest`, Python 3.12): pruebas sin cliente ni red + `arranque.autotest()`; no publica ni compila. Requisitos fijados (`requirements.txt` y `-dev`) | S | b | Detecta roturas sin depender del PC del usuario |
| | C3 `comprobar_todo` en tres carriles paralelos (pruebas · capturas · demos) con su propio `LOLE_DATA_DIR`, perfil `--rapido`, salida en vivo a un log y tiempos por paso; guiones de demo por eventos en vez de por reloj | M | m (depende de A1) | De ~10-16 min a ~5-7 (estimado, sin medir) |
| **D. Estructura** | D1 `recurso.py` (`Recurso(clave, cargador, ttl_ok, ttl_error, evento)` + un `ThreadPoolExecutor` único) y `fuentes.cached_json(path, ttl, fetch, validar)`; migrar los 9 sitios uno por commit | M | b | Una fuente de datos nueva = un módulo con `load()` |
| | D2 `LCU.escribir(método, ruta, cuerpo)` con lista blanca (runas, objetos, hechizos), sin DELETE y con el guard de demo dentro; una prueba comprueba en un solo sitio «nunca borra runas» y «la demo no escribe» | S | b | Las reglas del usuario, en un solo punto |
| | D3 `plan.py` puro (`nuevo`, `con_rival_real`, `cerrar`, `guardar/leer`) y `EstadoVentana` como dataclass; extraer las ~7 funciones «de líneas» puras de `ui_*` (`MyPick.lines`, `badges`, `build_blocks`, `list_items`, `events`…) | M | m | Lógica probable sin Tk |
| | D4 Registro de pantallas (`pantallas.py`: id, etiqueta, icono, cabecera, factoría, ayuda, visibilidad) y de tarjetas (`@tarjeta("recs", vista=…, orden=…)`); la etiqueta pasa a ser solo texto. **Imports estáticos explícitos** (PyInstaller no ve los dinámicos); `AUTOTEST_MODULES` se queda | M | b-m | Añadir pantalla = 1 archivo + 1 línea |
| | D5 `motor.py`: mover `run` tal cual (reexportando), dataclasses de estado (`Conexion`, `Jugador`, `Ciclo`, `Roster`, `EnVivo`), trocear en métodos, tabla de tareas periódicas, `Servicios` y `VentanaMotor` (clase base, sin `getattr`). Sin `asyncio` ni librería de máquinas de estados; sin reescribir la lógica de cierre | M-L | m | `run` de 380 líneas → ~30 |
| | D6 Partir `ui_views` (→ `ui_matchup` + `ui_data`), `ui_kit` (→ `imagenes.py`, con delegados), `ui_patch` (datos aparte), y lo que queda de `lol_advisor` (`jugador.py`, op.gg, `migraciones.py`) | M | b-m | Ningún módulo > ~800 líneas |
| **E. Release y datos** | E1 `version.py` como única fuente de `APP_VERSION` (+ `herramientas/subir_version.py X.Y.Z` para `novedades` y `NOTAS_DE_VERSION` + recurso de versión del .exe); `draft5` dentro del autotest | M | m-b | Una versión = un cambio |
| | E2 `conf_v` en `config.json` con migraciones numeradas (sustituyen los parches de `load_conf`), registro único de los 6 contadores de esquema, **copia previa** de `history*`/`games*`/`config.json` antes de migrar (conservar 2), y pruebas con archivos «guardados por la versión anterior» inventados | M | m | Actualizar sin miedo a perder datos |
| | E3 Diagnóstico: versión en cada línea de `error.log`/`diag.log`, `faulthandler` a un archivo, marca de cierre limpio, `diag.log` pasado por `~`, y `except Exception` silenciosos de las rutas críticas → `log_exc` | S | b | Mejor informe sin telemetría |
| | E4 Actualización: firma ed25519 desprendida de `latest.json` (clave pública en la app, sin certificado de pago), `min_version`/retirada, `publicar.py --parche-rapido`, canal beta con `latest-beta.json` | M | m | La huella ya no depende solo de la cuenta de GitHub |

**Orden recomendado:** A1-A4 → B1 → C2 → B2-B4 → C1/C3 → D1-D2 → D3-D4 → D5 → D6 → E. Entre A y B no hay riesgo de comportamiento. D5 debe ir después de B4 y con el usuario presente, sin partida.

**Se deja para más adelante, con el motivo:** paquetes de carpetas (la prueba de capas da el 90 % del valor; solo compensa con un segundo colaborador o más de ~130 módulos, y entonces
de uno en uno desde las hojas de datos, con alias en la raíz como `herramientas/cliente_falso.py`); i18n (~1 960 cadenas en español, y los obstáculos reales son que las etiquetas hacen de claves,
las frases dinámicas con plurales y que el idioma de los datos va pegado al parser: se empieza solo por D4 y un `textos.py` para lo nuevo, y solo si hay un segundo idioma real);
`Config` inyectable en todas partes (tocaría >200 sitios; ya se inyecta `cache_dir` en los módulos de datos); `mypy` global (solo, si acaso, en `nucleo`, `updater`, `safeio`, `cliente_lcu`, `contratos`);
separar `estado.json` de `config.json` (solo si se quiere exportar o restaurar ajustes).

**Qué NO hacer:** reescribir todo, otro marco de pruebas (pytest solo como herramienta de desarrollo, ejecuta lo mismo), `asyncio`, comparar píxeles en CI, CI que publique sola, telemetría.

**Riesgos de hilos a vigilar (de la auditoría, ninguno es un fallo hoy):** eventos como tuplas posicionales (un tipo sin manejador no hace nada: avisar con `diag_once` y prueba ast de que
cada tipo enviado tiene su `_ev_*`); 37 hilos sueltos sin límite; el motor lee `ui.kit.items` por `getattr` mientras otro hilo lo reasigna; diccionarios compartidos (`Recs.COUNTERS`,
`PatchView.stats`) mutados desde hilos y que podrían fallar con «cambió de tamaño» con la red lenta.

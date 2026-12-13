"""Novedades de la aplicación, estilo nota de parche. Se muestran una vez al abrir una versión nueva y se pueden volver a consultar
desde Ajustes. Para añadir una versión: pon una entrada nueva ARRIBA de NOTES (las más recientes primero).

Cada punto es (tipo, texto). Tipos: "nuevo", "mejora", "arreglo".
"""
import customtkinter as ctk

from ui_kit import PAL

TIPOS = {"nuevo": ("NUEVO", "good"), "mejora": ("MEJORA", "info"), "arreglo": ("ARREGLO", "warn")}

NOTES = [
    {"v": "1.42.0", "fecha": "13 de diciembre de 2026", "titulo": 'Ficha de campeón, recomendados más quietos y PL más fiables', "items": [
        ('nuevo', 'Ficha de campeón: pulsa un campeón en «Parche» (o búscalo en «Campeones») y verás en qué líneas se juega y cuánto, si su build es de daño físico o mágico en cada una, la build completa de la línea que elijas y sus habilidades.'),
        ('nuevo', 'Si no te llega para tu siguiente objeto, ahora se te propone (y avisa) la pieza de su receta que ya puedes comprar.'),
        ('mejora', 'La lista de recomendados ya no cambia de sitio entre campeones casi empatados mientras los demás eligen.'),
        ('mejora', 'Al terminar la partida la ventana responde antes, y un corte puntual del cliente durante la selección ya no la reinicia.'),
        ('arreglo', 'PL más fiables: un 0 de verdad se anota, dos partidas seguidas ya no se suman en una, y al bajar de división la cifra se marca como aproximada («≈»).'),
        ('arreglo', 'Sin conexión: mensajes más claros, y abrir LOL-E dos veces mientras arranca avisa en vez de no hacer nada.'),
    ]},
    {"v": "1.41.1", "fecha": "12 de diciembre de 2026", "titulo": 'Ventana mínima ajustada a pantallas pequeñas y modo observador', "items": [
        ("arreglo", 'La ventana ya no puede tener un tamaño mínimo mayor que tu pantalla: en pantallas pequeñas o con la escala de Windows alta, el pie con los avisos quedaba fuera y no se podía achicar.'),
    ]},
    {"v": "1.41.0", "fecha": "11 de diciembre de 2026", "titulo": 'Siguiente objeto con builds parecidas y arreglos de primera experiencia', "items": [
        ("nuevo", 'Siguiente objeto con builds parecidas: si un hueco de la build tiene varias opciones casi igual de buenas, la ventana te las ofrece en «O también» con su porcentaje y partidas. Si compras una de ellas, cuenta como el hueco cubierto, y un objeto que fijaste caduca al terminar otro distinto.'),
        ("mejora", 'Tras la partida: el reparto de bajas y la participación cuentan solo bajas a rivales, ARAM Mayhem tiene su propio recuento y una partida rehecha (remake) ya no genera consejos.'),
        ("mejora", 'Primera experiencia: el historial se sigue pidiendo si el cliente tarda en iniciar sesión, al cambiar de cuenta con el cliente abierto se recargan tus datos, los avisos largos del pie ya no se cortan, y una instalación nueva no recibe las novedades encima de la oferta del recorrido. Inicio sin cliente lo dice en vez de mostrar rangos vacíos, y sin conexión el meta explica el motivo.'),
        ("arreglo", 'Más seguridad con tu cliente: si el cliente falla al devolver tus conjuntos de objetos, LOL-E no escribe (antes podía sustituirlos por el suyo); solo se toca una página de runas llamada «LOL-E» exacta o «LOL-E …» (no «LOL-Evelynn»); y el cambio de hechizos nunca puede elegir campeón.'),
    ]},
    {"v": "1.40.3", "fecha": "11 de diciembre de 2026", "titulo": 'Recomendaciones más prudentes con los malos cruces y datos más seguros', "items": [
        ("mejora", 'Recomendaciones más prudentes: un mal cruce claro contra tu rival de línea (−3 puntos o más) pesa más que antes, el primer pick a ciegas tiene en cuenta el peor rival que ya tengas guardado, una línea alternativa pide 6 partidas (antes 3), la primera línea de un tanque no se cuenta una vez por cada aliado y el peso del meta ya no «salta» al cruzar las 1.000 partidas.'),
        ("mejora", 'Ajustes › Mantenimiento: «Elegir la carpeta de LoL» para instalaciones fuera de la ruta normal; el aviso de «No encuentro el cliente» explica qué hacer, y el primer arranque sin conexión ofrece «Reintentar».'),
        ("mejora", 'Actualizaciones más seguras: solo se aceptan las publicaciones de este proyecto, no se sigue ninguna redirección a otros servidores y el instalador se vuelve a comprobar justo antes de lanzarlo. El informe de diagnóstico también oculta tu nombre de usuario de Windows.'),
        ("mejora", 'Lolalytics y op.gg: si Lolalytics cambia el formato de su página lo dice en vez de «no hay datos», se descartan cruces con valores imposibles, las runas que llegaron vacías se piden de nuevo a la media hora y las builds de op.gg se refrescan durante la sesión.'),
        ("arreglo", 'Datos más seguros: copia diaria de las partidas con rival y aliados, un historial antiguo no pasa a otra cuenta por una sola partida en común, una configuración editada a mano con valores raros ya no impide abrir la app, y se evitan varias carreras entre hilos (iconos que quedaban en blanco, registros que perdían líneas, perfiles de jugadores).'),
        ("arreglo", 'Si la ventana no se abre, LOL-E lo explica y se cierra en vez de quedarse como un proceso invisible que impedía abrir otro.'),
        ("arreglo", 'En Arena ya no sale «Vais por delante / por detrás» ni el objetivo de la Grieta en el resumen.'),
        ("mejora", 'Ayuda y guía más fieles a lo que hace la app («Mis campeones», «Meta fuerte», qué escribe en tu cliente), con «pantalla» para las de la barra lateral y «pestaña» solo dentro de una tarjeta.'),
    ]},
    {"v": "1.40.2", "fecha": "11 de diciembre de 2026", "titulo": 'El botón Actualizar avisa cuando ya está en marcha', "items": [
        ("arreglo", "Al pulsar «Actualizar» cuando la descarga ya está en marcha o esperando a que acabe la cola, la selección o la partida, la app lo dice en el pie («La actualización ya está en marcha: se instalará en cuanto no haya cola, selección ni partida en curso») en vez de no hacer nada."),
    ]},
    {"v": "1.40.1", "fecha": "10 de diciembre de 2026", "titulo": 'Margen de afinidad tambien en la lista y estado de partida con ventaja de oro grande', "items": [
        ('arreglo', 'En la vista Lista, la mejor opción también dice «+N sobre la 2.ª» o «empate técnico: elige por comodidad» (solo salía en el carrusel).'),
        ('arreglo', '«Vais por delante / por detrás» cuenta doble una ventaja grande de oro en objetos (3.000 y un 12 % o más del total): con +7.000 de oro y las bajas igualadas salía «Igualada».'),
    ]},
    {"v": "1.40.0", "fecha": "10 de diciembre de 2026", "titulo": 'Avisos de partida mas sensatos, sonidos uno a uno y resumen mas agil', "items": [
        ('nuevo', 'Aviso de mal cruce al elegir: si el campeón que marcas suele perder contra alguno de los rivales que podrían tocarte en tu línea, sale un «Ojo» con el porcentaje y las partidas, y las recomendaciones lo tienen en cuenta.'),
        ('nuevo', 'Ajustes › «Sonido de los avisos de la partida»: Barón, Dragón, Larvas del Vacío, Heraldo, objeto completado y «puedes comprar» se activan por separado, cada uno con su botón ▶ para escucharlo. Quien tenía los avisos de objetivos apagados los conserva apagados.'),
        ('nuevo', 'Aviso sonoro opcional «Te quedas sin tiempo», 5 segundos antes de que acabe tu turno de banear o elegir. Viene apagado: se activa en Ajustes eligiendo un sonido.'),
        ('nuevo', 'Al empezar la partida, «Empieza con tu objeto de salida» antes del primer objeto grande; en el resumen, «Preparando el resumen de la partida…» mientras se construye.'),
        ('mejora', '«Vais por delante / Igualada / Vais por detrás» ya cuenta también los objetivos (dragón, heraldo, larvas, Barón), pide diferencias claras de oro y de bajas, y lleva ▲ = ▼ además del color.'),
        ('mejora', 'La «ventana para presionar» cuenta hasta que revive el primer rival muerto (antes el último) y ya no sale en un 2-2; el consejo de objeto contra el daño rival espera al minuto 12 salvo que haya mucho oro ofensivo.'),
        ('mejora', 'Resumen de la partida: «Remontada» solo si ganaste (en derrota, «Casi la remontáis»), «Perdisteis una ventaja» solo en derrota, «Para pulir» en vez de «A mejorar» tras una victoria, y el objetivo de muertes dice cuántas veces moriste antes del 15.'),
        ('mejora', 'El resumen tarda menos al acabar la partida: los repintados seguidos se juntan en uno, y el Historial oculto ya no se reconstruye.'),
        ('mejora', 'Recomendaciones: bajo el campeón se lee «+N sobre la 2.ª» o «empate técnico: elige por comodidad»; las sugerencias de baneo no se dejan desplazar por una sola derrota de dos; el repertorio por cola ignora las colas que no son de selección.'),
        ('mejora', 'Un apoyo ve Visión y Asistencias en vez de Nivel y Súbditos; tu historial contra un rival con menos de 3 partidas sale tenue; la racha del perfil cuenta tus derrotas reales; la barra inferior junta «actualizado hace…» con el recuento de op.gg.'),
        ('arreglo', 'Si el antivirus o OneDrive bloquean un instante un archivo de tus datos, el guardado se reintenta en vez de perderse; si el análisis de una partida falla a la primera, se reintenta una vez.'),
    ]},
    {"v": "1.39.0", "fecha": "9 de diciembre de 2026", "titulo": 'Recomendaciones que miran lo que de verdad falta, cruces más honestos y una ficha piloto', "items": [
        ('nuevo', '«Según tu equipo» bajo las recomendaciones: solo aparece si a tu equipo le falta de verdad daño mágico, daño físico o un tanque (o si los rivales casi no hacen un tipo de daño); pulsa un campeón y el carrusel salta a él.'),
        ('mejora', 'Las recomendaciones ya no empujan a otro mago porque falte uno: con una sola fuente de daño mágico en tu equipo basta (el resto se arregla con objetos); solo empuja si no hay ninguna.'),
        ('mejora', 'Con pocos datos de la partida (por ejemplo, si eres el primero en elegir) pesan más tu maestría y el meta del parche, y menos lo que le falta al equipo.'),
        ('mejora', 'Un campeón que apenas has jugado ya no sube a lo alto solo por lo que le falta al equipo o por el meta: cuenta menos cuanto menos lo conoces.'),
        ('mejora', 'En los cruces, el porcentaje va en verde o rojo solo si la diferencia con el 50 % no puede ser ruido (con pocas partidas sale en gris); «Mejores campeones contra tus rivales» ordena sin dejarse llevar por muestras pequeñas, y si el rango por defecto trae pocas partidas se miran todos los rangos.'),
        ('nuevo', 'Primera ficha de campeón escrita a mano (Urgot), con runas y objetos con su porqué, orden de habilidades, plan por fases y consejos; es un borrador y no lleva puntuaciones de opinión. Sale al bloquear el campeón.'),
        ('arreglo', 'Al acabar una partida, la variación de PL se anota cuando el cliente ya ha movido el rango (antes podía quedar como +0 PL).'),
        ('arreglo', 'Textos cortados: «Ventana de intercambio» en la guía de la partida, y avisos repetidos de volver a base.'),
    ]},
    {"v": "1.38.0", "fecha": "9 de diciembre de 2026", "titulo": 'Aspecto a tu gusto, objetivo semanal y una selección más completa', "items": [
        ("nuevo", 'Cambia el aspecto a un clic: el botón ◐ de la cabecera enseña 17 temas con su muestra de color y el modo claro u oscuro, y se aplica al instante.'),
        ("nuevo", 'Cuatro temas nuevos: Escarcha (el de las instalaciones nuevas), Ciruela, Grafito y Salvia. Si ya tenías la app, tu aspecto no cambia: Escarcha se te ofrece una vez en Inicio.'),
        ("nuevo", 'Objetivo de la semana: eliges uno (por ejemplo, morir como mucho una vez antes del 15) y «Tu última partida» te dice en una línea cómo vas.'),
        ("nuevo", 'Sonidos distintos para Barón, dragón, larvas y Heraldo, y para tus compras, más un aviso al completar un objeto. En Ajustes puedes escucharlos.'),
        ("nuevo", 'Mapa «Dónde mueres» en el Historial, y tus muertes también en «Ruta en el mapa» de cada análisis.'),
        ("mejora", 'Al acabar la partida el análisis sale al momento, sin esperar a los PL, y si buscas otra partida «En vivo» conserva el resumen.'),
        ("mejora", 'En la selección, la barra «Tu equipo» cuenta tu propio pick, el daño de cada campeón es el medido (con «mezclado» para los que hacen de los dos) y salen los 10 jugadores aunque el cliente dé 8.'),
        ("mejora", 'El día que sale un parche se usa el de tu cliente y, mientras no haya cifras de él, las del anterior.'),
        ("arreglo", 'Los avisos de objetivos ya suenan también desde la segunda partida, y se arreglan varios textos cortados en ventana estrecha.'),
    ]},
    {"v": "1.37.1", "fecha": "6 de diciembre de 2026", "titulo": "Una app con más carácter: barra lateral, cabeceras y tarjetas destacadas", "items": [
        ("mejora", 'Barra lateral con fondo propio y una franja de acento en la pantalla activa; iconos nuevos para «Partida» (una mira) e «Historial» (un reloj).'),
        ("mejora", 'Cada pantalla de consulta (Enfrentamiento, Campeones, Historial, Parche y Datos) abre con un título grande y una línea que dice para qué sirve.'),
        ("mejora", 'Las tarjetas tienen sombra visible, y la principal de Inicio y de la selección lleva borde de acento.'),
        ("mejora", 'Las listas del historial y del ranking de la partida alternan de color y resaltan la fila bajo el ratón.'),
        ("nuevo", 'Nuevo estilo de tarjeta «Sobrio» en Ajustes: esquinas contenidas, borde fino y casi sin sombra.'),
        ("mejora", 'Los estados vacíos llevan un dibujo y una frase que dice qué hacer, y «Con X contra Y» tiene tarjeta propia en la build.'),
        ("arreglo", 'Fichas del análisis sin palabras sueltas ni huecos, fichas del historial sin texto cortado, tarjetas de Parche alineadas y filtros de Enfrentamiento con sus etiquetas completas.'),
    ]},
    {"v": "1.37.0", "fecha": "6 de diciembre de 2026", "titulo": "Cómo se decidió la partida, estilo de recomendación y un aspecto más claro", "items": [
        ("nuevo", 'En el análisis de una partida, «Cómo se decidió»: un relato corto con el vuelco de oro, la pelea que lo causó, los objetivos épicos y la primera torre o inhibidor.'),
        ("nuevo", 'Ajuste «Estilo de recomendación»: inclina la puntuación hacia lo tuyo (maestría y victorias) o hacia el meta del parche. En 0 se usan los pesos del preajuste.'),
        ("nuevo", 'Herramienta `calibrar.py`: con 300 selecciones registradas, te dice qué factores se asocian con tus victorias. Solo lee; no cambia ningún peso.'),
        ("mejora", 'Aspecto: títulos de tarjeta más grandes, paleta con más capas, esquinas más sobrias, textos secundarios más legibles y menos hueco bajo los títulos.'),
        ("mejora", 'Pantalla Datos con título y la primera sección abierta; el aleatorizador ya no recorta sus selectores en ventanas estrechas; el anillo de afinidad no se corta.'),
        ("mejora", 'Los campeones de la rotación gratuita cuentan como elegibles, y el modo ARAM con aumentos se reconoce también en cola normal.'),
        ("arreglo", 'Draft de 5: el turno propio con baneos simultáneos y el aviso de la 2.ª tanda de baneos eran incorrectos; tu campeón marcado ya no se sugiere banear.'),
        ("arreglo", 'Escrituras de datos atómicas y protegidas contra archivos bloqueados o disco lleno; varios fallos raros al leer el historial, el registro de uso y la configuración.'),
        ("arreglo", 'El texto del control «Estilo» estaba invertido, y la cola de grupos de 5 deja de mostrar su fecha tope una vez pasada.'),
    ]},
    {"v": "1.36.16", "fecha": "5 de diciembre de 2026", "titulo": "ARAM sin objetivos de la Grieta y todas las líneas de «Suben este parche»", "items": [
        ("arreglo", 'En ARAM la barra de «En vivo» solo cuenta torres e inhibidores (sin dragón, Heraldo, larvas ni Barón) y ya no sale el aviso de visión baja.'),
        ("arreglo", '«Sin línea asignada» ya no aparece en tus partidas de ARAM.'),
        ("mejora", '«Suben este parche» deja elegir la línea (la tuya habitual va marcada con un punto), no solo la que te toca.'),
    ]},
    {"v": "1.36.15", "fecha": "5 de diciembre de 2026", "titulo": "Botas que se compran y globos de objetos iguales", "items": [
        ("arreglo", 'Las botas que se proponen son siempre las que se compran en la tienda (nivel 2): la mejora de la misión ya no se mezcla en la build, en el orden de compra ni en el Aleatorizador, y solo se enseña en la línea cuya misión las mejora (central).'),
        ("mejora", 'Todos los objetos enseñan el mismo globo en cualquier pantalla: precio, estadísticas y qué hace cada pasiva o activa. Antes unos no tenían descripción y otros mostraban el texto entero.'),
        ("arreglo", 'El Aleatorizador enseña el icono del campeón (fallaba al dibujar su borde).'),
    ]},
    {"v": "1.36.14", "fecha": "5 de diciembre de 2026", "titulo": "Ventanas de uso y vista rápida arregladas", "items": [
        ("arreglo", 'El mapa de uso y la vista rápida se abrían en blanco: arreglado de verdad (el color se pedía a quien no sabía resolverlo).'),
        ("arreglo", 'El Aleatorizador repinta la tarjeta cuando llega el icono del campeón, y las clases salen en español («Tirador», no «Marksman»).'),
        ("arreglo", 'El texto del Aleatorizador dice «ni el meta».'),
    ]},
    {"v": "1.36.13", "fecha": "5 de diciembre de 2026", "titulo": "Recomendaciones más finas y tu mapa de uso", "items": [
        ("mejora", 'Las recomendaciones se han recalibrado con matemáticas: un 2-0 con un campeón nuevo ya no supera a tu main con 150 partidas, una sola partida contra el rival pesa poco, el meta de campeones poco jugados se contrae lo justo y el tanque y el daño del equipo suben de forma gradual.'),
        ("nuevo", 'LOL-E apunta en tu PC qué recomendó al bloquear campeón y, con el historial, te dice si seguir sus recomendaciones te sale mejor (en Historial, con al menos 10 selecciones con resultado). Nada sale de tu ordenador.'),
        ("nuevo", 'Mapa de uso en Ajustes: cuánto miras cada pantalla y en qué momento (cola, selección, partida…). Solo en tu PC; puedes copiar el resumen o borrarlo.'),
        ("arreglo", 'La vista rápida para el segundo monitor no se abría (error de colores): arreglado.'),
        ("arreglo", 'El Aleatorizador enseña el icono de cualquier campeón y solo sortea objetos que se venden en la Grieta.'),
        ("arreglo", 'En «Suben este parche» los nombres salen enteros hasta 12 letras, y el atajo «Tu dúo» pasa a «Tu trío» o «Tu grupo» cuando sois más de dos.'),
    ]},
    {"v": "1.36.12", "fecha": "5 de diciembre de 2026", "titulo": "Pistas sin estorbar y compras de apoyo", "items": [
        ("arreglo", 'Las pistas de la primera vez solo salen en reposo (nunca en cola, selección ni partida) y solo si el elemento se ve en la página actual.'),
        ("arreglo", 'La siguiente compra de un apoyo ya no se queda en las botas: la mejora del objeto de misión no encabeza la build y unas botas básicas no frenan el objeto que ya estás construyendo.'),
        ("mejora", 'En tu turno de elegir, las recomendaciones salen justo debajo del turno, sin desplazarte. Con el campeón bloqueado, los botones de enviar objetos, runas y hechizos suben antes de «Tu plan».'),
        ("nuevo", 'Grupos de 3 a 5 en Flexible: una tarjeta compacta con una fila por compañero (campeón que lleva, partidas juntos y vuestra mejor pareja). Con los cinco en grupo lo dice.'),
        ("nuevo", 'Más aciertos reconocidos: sin morir antes del minuto 15, ganks tempranos y presencia en objetivos de la jungla, jugar para tu tirador (apoyo), mejor visión de la partida, farmeo constante y oro gastado a tiempo.'),
        ("nuevo", '«Tu forma reciente» enseña también lo que ha mejorado aunque otra cosa haya empeorado («A tu favor») y tu campeón de confianza, solo si su diferencia supera el azar.'),
        ("mejora", 'Tras jugar, Inicio enseña «Tu última partida» antes que el perfil, y en «En vivo» la siguiente compra y los avisos van arriba del marcador.'),
        ("arreglo", '«Suben este parche» en la selección ya no corta los nombres: enseña los que caben.'),
    ]},
    {"v": "1.36.11", "fecha": "5 de diciembre de 2026", "titulo": "Avisos de ventana y de compra", "items": [
        ("nuevo", 'En partida, «En vivo» avisa cuando hay dos o más rivales muertos con reaparición larga: es una ventana para presionar torre u objetivo.'),
        ("nuevo", 'Si un objetivo sale en uno o dos minutos y ya te llega el oro de tu siguiente compra, te sugiere volver a base antes.'),
        ("nuevo", 'Pistas pequeñas la primera vez que ves cada elemento con tus datos (con «Entendido»); se pueden desactivar o volver a ver en Ajustes.'),
        ("nuevo", 'Vista rápida para un segundo monitor (Ajustes): reloj, siguiente compra y el aviso que toca, en letra grande.'),
        ("nuevo", 'El resumen de la partida avisa si pasaste muchos minutos con más de 1.300 de oro sin gastar o moriste con más de 1.000 encima (en partidas nuevas).'),
        ("nuevo", '«Tu plan» dice si con tu campeón ganas más en partidas cortas o largas, solo con muestra suficiente de tu historial.'),
    ]},
    {"v": "1.36.10", "fecha": "4 de diciembre de 2026", "titulo": "Consejos más justos y partida más clara", "items": [
        ("nuevo", 'En partida, la banda de arriba muestra también cómo va la partida («Vais por delante», «Igualada» o «Vais por detrás») desde cualquier pantalla.'),
        ("mejora", 'En partida, la pantalla «En vivo» queda con lo esencial: ya no lleva el tablero de los diez jugadores en la Grieta. Tu siguiente compra sale en verde cuando ya te llega el oro.'),
        ("mejora", 'Consejos más justos: el apoyo se reconoce por su objeto de misión (también en partidas ya guardadas), el aviso de poco daño no se lo da a los tanques, la visión se compara sin contar al apoyo y los objetivos épicos pesan por tipo (el Barón más, las larvas menos).'),
        ("mejora", 'Avisos en partida más afinados: la definitiva a nivel 11 y 16 habla de su mejora, la jungla solo avisa con una diferencia grande de farmeo y con menos visión de la que se pide al resto.'),
        ("mejora", 'El veredicto de «cruce favorable o difícil» solo se da con muchas partidas; con pocas dice que es orientativo. Un 49,9 % ya no sale en rojo.'),
        ("mejora", '«Tu forma reciente» sin línea elegida ya no cuenta los súbditos de tus partidas de apoyo, y su selector de línea cabe en ventana estrecha.'),
        ("arreglo", 'La banda de arriba ya no se solapa con el botón en ventana estrecha con la escala de Windows alta, y Ajustes no se descoloca al minimizar.'),
    ]},
    {"v": "1.36.9", "fecha": "4 de diciembre de 2026", "titulo": "Un vistazo a la partida y arreglos de ventana", "items": [
        ("nuevo", 'En vivo: junto al reloj, cómo va la partida de un vistazo («Vais por delante», «Igualada» o «Vais por detrás») y, en cada barra, la cifra del que va ganando con el color de su lado.'),
        ("nuevo", 'Inicio: «Esta sesión» con tus victorias, derrotas y PL de hoy; «Tu forma reciente» con selector de línea; nota de rango (serie, descenso o cerca del límite de división).'),
        ("nuevo", 'En partida: aviso de la definitiva frente a tu rival de línea (niveles 6, 11 y 16) y «Con tu campeón» en «Tu plan» con tus últimas partidas con él.'),
        ("mejora", '«Tu plan» y «Tu forma reciente» tienen en cuenta tu línea: de apoyo ya no se habla de súbditos, y el resumen compara con tu media de esa misma línea.'),
        ("arreglo", 'El botón amarillo de actualizar ya no queda oculto con la ventana pequeña, y la ventana ya no se queda a medio ancho tras abrir Ajustes.'),
        ("arreglo", 'Ventana estrecha: «Selección en curso» y las cifras de las barras de «En vivo» ya no salen cortadas.'),
    ]},
    {"v": "1.36.8", "fecha": "3 de diciembre de 2026", "titulo": "Tu plan, avisos de objetivos y buscador de ajustes", "items": [
        ("nuevo", 'Selección: «Tu plan para esta partida» con el campeón bloqueado: tu objetivo de línea, tu objetivo personal (de «Tu forma reciente») y cómo te va contra tu rival, con una frase clara.'),
        ("nuevo", 'En partida, un aviso sonoro (una sola vez) cuando el Barón, el dragón, el Heraldo o las larvas están a 30 segundos de salir. Se activa en Ajustes › «Ventana y partida».'),
        ("nuevo", 'Ajustes: un buscador arriba. Escribe una palabra y quedan solo las secciones que la mencionan, ya desplegadas.'),
    ]},
    {"v": "1.36.7", "fecha": "3 de diciembre de 2026", "titulo": "Tu forma reciente y avisos en partida", "items": [
        ("nuevo", 'Inicio: «Tu forma reciente». Compara tus últimas 10 partidas de la Grieta con las 20 anteriores (visión, muertes, súbditos y daño por minuto), con una frase de lo que más ha cambiado y un objetivo para la siguiente partida.'),
        ("nuevo", 'En partida, avisos a tiempo: visión baja (minutos 8 a 30) y súbditos por detrás de tu rival antes del minuto 10. El tablero de los diez muestra ahora la visión de cada jugador.'),
        ("nuevo", 'El resumen de fin de partida añade a «A mejorar» cuándo tu visión fue menos de la mitad de tu media.'),
        ("mejora", 'La franja de enfrentamientos dice con claridad qué mide («contra quién ganas más o menos con tu campeón», con tu porcentaje contra tu rival actual) y queda plegada durante la partida.'),
        ("arreglo", 'Al empezar la partida la ventana vuelve arriba en vez de quedarse a media altura donde estabas en la selección.'),
        ("arreglo", 'Las runas se reintentan una vez si el cliente da un error momentáneo (5xx) al enviarlas.'),
    ]},
    {"v": "1.36.6", "fecha": "3 de diciembre de 2026", "titulo": "Sin tarjetas vacías", "items": [
        ("arreglo", 'En la selección, «Mejores contra tu rival de línea» ya no aparece vacía cuando ninguno de los rivales visibles puede ser el de tu línea.'),
    ]},
    {"v": "1.36.5", "fecha": "2 de diciembre de 2026", "titulo": "Ajustes más fáciles, quién sube y Arena más clara", "items": [
        ("nuevo", 'Ajustes en secciones plegables, con una barra lateral más ancha y una sección nueva «Ventana y partida»: se ve el índice entero y se abre solo lo que buscas (se recuerda lo abierto).'),
        ("nuevo", 'En la selección de campeón, una franja «Suben este parche» con los campeones que más suben en victorias en tu línea (la de Inicio sigue donde estaba).'),
        ("arreglo", 'El clic en «Filtros» ya no falla si la barra aún no estaba construida.'),
        ("arreglo", 'En Arena, el pliegue de jugadores dice «Todos los jugadores en directo» (no «Los 10») y la barra «Ir a» lo llama «En directo».'),
        ("nuevo", 'Las capturas de prueba incluyen ahora la selección y la partida de Arena, para no volver a perder los arreglos de ese modo.'),
    ]},
    {"v": "1.36.4", "fecha": "2 de diciembre de 2026", "titulo": "Aleatorizador, Arena y mejores contra tu rival", "items": [
        ("nuevo", 'Inicio: «Aleatorizador», que sortea campeón, runas, hechizos, objetos y orden de habilidades (con opciones de línea y tipo de objetos). Solo propone; las runas y los objetos se envían con su botón.'),
        ("nuevo", 'En la selección, y también en modo compacto, «Mejores contra tu rival de línea»: los cinco campeones que mejor le van contra el rival (o los posibles rivales) con su % de victorias; con borde verde los que tienes.'),
        ("arreglo", 'Arena (equipos de tres): ya no sale «Tu equipo» con 17 aliados, ni el tablero de la Grieta con líneas, ni se inventan jugadores (contaba 27 y 30); sin torres, dragones ni barón.'),
    ]},
    {"v": "1.36.3", "fecha": "2 de diciembre de 2026", "titulo": "Peores enfrentamientos y builds poco comunes", "items": [
        ("nuevo", 'En el panel de build, los 5 rivales contra los que peor y mejor le va a tu campeón en su línea, con nombre y % de victorias.'),
        ("nuevo", 'Las builds de op.gg llevan etiqueta (AP, AD, Tanque o Mixta), avisan si son distintas de la habitual y marcan las que suben en uso.'),
        ("nuevo", 'Inicio: tarjeta «Suben este parche» con los campeones que más suben en victorias en tu línea.'),
        ("arreglo", 'Las builds de op.gg volvían a salir: la web cambió su formato y fallaban con «no tiene todavía esta build».'),
        ("arreglo", '«Cuidado con» ya no repite a tu rival de línea, y los objetos «contra X» no se sustituyen por los genéricos.'),
    ]},
    {"v": "1.36.2", "fecha": "1 de diciembre de 2026", "titulo": "Tu rival y los más peligrosos", "items": [
        ("nuevo", 'En partida, una barra de súbditos entre tú y tu rival de línea, junto a las de nivel y oro en objetos (las tres en una fila).'),
        ("nuevo", '«Cuidado con»: los rivales que van muy por delante (al menos 4 bajas y 3 más que muertes), con su icono y marcador.'),
        ("arreglo", 'El borde de tu tarjeta y el de tu rival de línea ya no se recortan en la lista de los diez jugadores.'),
    ]},
    {"v": "1.36.1", "fecha": "1 de diciembre de 2026", "titulo": "En partida, sin tocar nada", "items": [
        ("nuevo", 'Al cargar la partida salen solos los diez jugadores; a los 20 segundos de juego vuelve arriba, a lo que va en vivo. Con la ventana ancha.'),
        ("mejora", 'Si la pantalla en partida se queda desplazada y el ratón no está encima, vuelve arriba sola.'),
        ("mejora", 'En partida, los diez jugadores caben en una pantalla: tarjetas compactas y la comparación de equipos en una línea.'),
        ("arreglo", 'La compra sugerida y el objeto contra los rivales ya no proponen lo que el juego no deja tener junto a algo que llevas (dos de penetración, dos hojas encantadas, dos salvavidas…).'),
        ("arreglo", 'La compra sugerida ya no dice que llevas piezas que están dentro de un objeto terminado.'),
        ("arreglo", 'Si el rival de línea vuelve a estar en duda, no se pisa el conjunto de objetos «contra X» ya enviado.'),
        ("mejora", 'La barra de daño rival queda alineada y el consejo contra su daño no repite el porcentaje ni tu siguiente compra.'),
    ]},
    {"v": "1.36.0", "fecha": "1 de diciembre de 2026", "titulo": "La partida de un vistazo", "items": [
        ("nuevo", 'En partida, «Tú contra» tu rival de línea: su icono y marcador, y dos barras de nivel y oro en objetos.'),
        ("mejora", 'El daño del equipo rival, según sus objetos, es ahora una barra de físico y mágico.'),
        ("nuevo", 'El resumen de fin de partida incluye tus barras frente a tu media, sin abrir el análisis completo.'),
    ]},
    {"v": "1.35.1", "fecha": "30 de noviembre de 2026", "titulo": "Botones a mano y tu partida en barras", "items": [
        ("mejora", 'En la selección, los botones de «Enviar al cliente» van antes de tu historial contra el rival.'),
        ("mejora", 'Al analizar una partida, la comparación con tu media se ve en barras, con una marca donde está tu media.'),
        ("mejora", 'En los baneos, un rival con una sola derrota ya no ocupa el sitio de lo más fuerte del parche.'),
    ]},
    {"v": "1.35.0", "fecha": "30 de noviembre de 2026", "titulo": "Selección más clara y compras que te siguen", "items": [
        ("nuevo", 'En partida, bajo la compra sugerida: «Después» con los siguientes objetos (pulsa uno para ir a por él), «Saltar este» y «Volver al orden».'),
        ("nuevo", 'Si compras componentes caros de otro objeto, la sugerencia lo sigue. La anticuración y otras piezas que se aparcan no la cambian: salen en «A medias» con lo que falta.'),
        ("mejora", 'Nuevo icono de tu línea con una breve animación, y tu línea escrita en grande.'),
        ("mejora", 'La composición de los equipos se ve en cinco casillas: daño físico y mágico, de un vistazo.'),
        ("mejora", 'Los botones de envío van agrupados en «Enviar al cliente», los atajos tienen borde y las runas salen en columnas.'),
        ("mejora", 'Con la ventana estrecha encajan mejor Campeones y Parche.'),
        ("arreglo", 'La herramienta de práctica ya no se analiza al acabar ni cuenta en «Modos».'),
        ("arreglo", 'El aviso sonoro de «ya puedes comprar» no llegaba a sonar: arreglado.'),
        ("arreglo", 'La tarjeta de baneos ya no sale vacía: completa con contra quién peor te va y con lo fuerte del parche, o explica por qué no hay propuestas.'),
        ("arreglo", 'En partida, la penetración solo se aconseja si frena tu tipo de daño.'),
        ("mejora", 'Al empezar la selección se pinta sin transición.'),
    ]},
    {"v": "1.34.1", "fecha": "30 de noviembre de 2026", "titulo": "Arreglos vistos jugando", "items": [
        ("mejora", 'Cuando te toca elegir, las recomendaciones van antes que «Tu dúo».'),
        ("arreglo", 'La herramienta de práctica ya no sale en el historial ni cuenta como derrota.'),
        ("arreglo", 'Si aún no se han visto los objetos de algún rival, el oro en objetos ya no te da una ventaja que no es real.'),
        ("arreglo", 'Con la ventana estrecha, tu perfil en Inicio ya no se corta.'),
    ]},
    {"v": "1.34.0", "fecha": "29 de noviembre de 2026", "titulo": "Hechizos con un botón", "items": [
        ("nuevo", '«Enviar hechizos» en la selección: pone los de la build y deja Destello en la tecla en la que lo llevas.'),
        ("mejora", 'Al empezar la selección, LOL-E la abre aunque estés en otra pestaña.'),
        ("mejora", 'El botón de objetos se llama «Enviar objetos» y los tres caben en una fila.'),
    ]},
    {"v": "1.33.2", "fecha": "29 de noviembre de 2026", "titulo": "Consejos según tu línea y más campeones", "items": [
        ("nuevo", '«Más ideas» bajo las recomendaciones: las siguientes con su nombre y afinidad, y «Ver más en la lista».'),
        ("nuevo", 'En clasificatorias sin posiciones, si solo un rival suele jugar en tu línea aparece como «Probable». En partida manda el real.'),
        ("mejora", 'Tu objetivo sale de tus partidas con ese campeón o en esa línea (y dice de cuáles), con objetivos propios de jungla y de apoyo.'),
        ("arreglo", 'La guía de duelo en jungla ya no habla de oleadas ni de tu torre.'),
        ("arreglo", 'El aviso de las runas enviadas ya no lo pisa el de los objetos, y «Tu dúo» no deja una tarjeta vacía delante de las recomendaciones.'),
        ("mejora", 'Las versiones nuevas se buscan cada hora.'),
    ]},
    {"v": "1.33.1", "fecha": "29 de noviembre de 2026", "titulo": "Arreglos vistos jugando", "items": [
        ("mejora", 'En la selección, «Enviar runas» también arriba, junto al botón de objetos.'),
        ("mejora", 'No se propone banear los campeones que juega quien va contigo, y se dice cuáles se han descartado.'),
        ("mejora", '«Tu dúo» queda en resumen mientras eliges, para ver las recomendaciones, y solo sale si vas con una persona.'),
        ("arreglo", 'El oro en objetos en partida cuenta el coste completo de cada objeto: antes salía muy por debajo del real y podía dar ventaja a quien no la tenía.'),
        ("arreglo", 'En partida, tu rival de línea es el que de verdad está en tu línea, aunque en la selección hubieras elegido otro.'),
        ("arreglo", 'El nombre de tu dúo sale desde el principio de la selección.'),
        ("arreglo", 'El objetivo de súbditos ya no aparece jugando de jungla o de apoyo.'),
        ("arreglo", 'Al cambiar de división, el resumen ya no repite el rango.'),
    ]},
    {"v": "1.33.0", "fecha": "27 de noviembre de 2026", "titulo": "Tu dúo, antes de elegir", "items": [
        ("nuevo", 'En la selección, «Tu dúo»: cómo os va juntos, sus campeones contigo, los tuyos a su lado, las mejores parejas y su momento.'),
        ("nuevo", 'Interruptor «Enviar las runas solas al bloquear campeón», apagado de serie. Sin activarlo, el botón sigue enviándolas solo para esa partida.'),
        ("nuevo", '«‹ Volver al resumen» en el análisis de tu última partida.'),
        ("mejora", 'Jugando de apoyo, el análisis ya no compara tu farmeo con tu media.'),
        ("arreglo", 'El envío automático de objetos funciona también si estás en otra pestaña o con la ventana minimizada.'),
        ("arreglo", 'Si el cliente tarda en registrar una partida, LOL-E ya no se queda parado: la siguiente cola y selección se siguen viendo.'),
        ("arreglo", 'Si empiezas otra partida antes de que se registre la anterior, ya no se suman los puntos de liga de las dos.'),
        ("arreglo", 'Si usas varias cuentas, el análisis de una partida en la que coincidieron se muestra desde la cuenta con la que estás.'),
        ("arreglo", 'Las actualizaciones ya no dejan los instaladores antiguos acumulados en la carpeta temporal.'),
    ]},
    {"v": "1.32.0", "fecha": "27 de noviembre de 2026", "titulo": "Lo que ya sabes de tus partidas, a la vista", "items": [
        ("nuevo", 'Al acabar una partida de la Grieta, «Análisis» empieza con un resumen: resultado y puntos de liga, tu objetivo y una sola cosa a mejorar. «Ver el análisis completo» abre lo demás.'),
        ("nuevo", 'Bajo el rival de línea ves tu historial contra ese campeón: partidas, victorias y cómo ibas en el minuto 10.'),
        ("nuevo", 'Si juegas en dúo o en grupo, en la selección aparece cómo os va juntos, cómo te va sin esa persona y la pareja de campeones que mejor os ha salido.'),
        ("nuevo", 'LOL-E analiza en segundo plano tus últimas partidas de la Grieta, solo fuera de cola y de partida: el objetivo ya no depende de haber jugado con la app abierta.'),
        ("mejora", 'La gráfica de rango ya no estima nada: solo enseña tus PL reales y las fotos de op.gg. Si acabas de instalar LOL-E, ves además tus victorias y derrotas reales de las clasificatorias que guarda el cliente.'),
        ("mejora", 'Bajo «Enviar runas al cliente» se avisa si lo que ves ya no es lo que enviaste.'),
        ("mejora", 'Repasados los textos de toda la aplicación y muchos detalles visuales, sobre todo con la ventana estrecha.'),
        ("arreglo", 'Si abres LOL-E con otra partida ya empezada, ya no enseña la build de la anterior.'),
        ("arreglo", 'El envío automático de objetos ya no deja en el cliente una build antigua.'),
        ("arreglo", 'Un corte del juego al terminar ya no pierde el análisis, y al cerrarlo la franja deja de decir que estás en partida.'),
        ("arreglo", 'Una selección abandonada ya no aparece como «Última partida», y cada selección empieza por la mejor recomendación.'),
    ]},
    {"v": "1.31.0", "fecha": "26 de noviembre de 2026", "titulo": "Envía tus runas al cliente", "items": [
        ("nuevo", "En la selección, bajo las runas, el botón «Enviar runas al cliente» las escribe en una página llamada «LOL-E · (tu campeón)» y la deja seleccionada. Si ya tienes una página que empiece por «LOL-E», la actualiza; si no y te queda hueco, la crea."),
        ("nuevo", "LOL-E nunca borra páginas de runas. Si no te queda ningún hueco, te lo dice: borra una en el cliente o ponle de nombre «LOL-E» a la que quieras ceder. En esta versión los hechizos no se enviaban (hoy sí: «Enviar hechizos»)."),
        ("arreglo", "En «Análisis», al mirar una partida antigua, el menú ya no muestra el nombre de otra."),
        ("arreglo", "En la demostración guiada, los botones de envío ya no pueden escribir en tu cliente."),
    ]},
    {"v": "1.30.0", "fecha": "26 de noviembre de 2026", "titulo": "Mejoras tras la primera partida clasificatoria", "items": [
        ("mejora", "Bajo las runas aparecen sus nombres (principal, secundaria y fragmentos), para ponerlas en el cliente sin pasar el ratón por cada icono. El botón se llama ahora «Enviar objetos al cliente»: en esta versión no se enviaban las runas ni los hechizos (hoy se envían ambos)."),
        ("mejora", "En los baneos, si en tus partidas destacan menos de tres rivales, la lista se completa con lo que más está ganando en tu línea este parche, marcado aparte."),
        ("mejora", "En el análisis, la conclusión de la partida aparece justo debajo del resultado."),
        ("mejora", "Con tu campeón ya bloqueado, las recomendaciones quedan plegadas y se abren con un clic. Durante la selección, la primera pestaña se llama «Selección»."),
        ("arreglo", "Al terminar una partida desaparece el marcador en vivo, con su siguiente compra y sus temporizadores."),
        ("arreglo", "Si el cliente solo entrega 9 de los 10 jugadores, el que falta se completa con los datos de la partida en curso (sin su rango ni su historial)."),
        ("arreglo", "Durante la planificación ya no pone «Te toca banear» ni suena antes de tiempo el aviso de baneo."),
        ("arreglo", "El objetivo de la partida se quita al pasar su minuto límite."),
        ("arreglo", "Textos y detalles: el tipo de daño rival ya no se dice dos veces, el control del equipo solo aparece con tres campeones o más, en cola la tarjeta de Inicio dice que está buscando partida, y se corrigen la ficha «Auto» del rival, el botón mientras envía y un hueco vacío en partida."),
    ]},
    {"v": "1.29.1", "fecha": "26 de noviembre de 2026", "titulo": "Ajustes tras la última revisión", "items": [
        ("arreglo", "Las ideas de baneo del meta solo proponen campeones que de verdad se juegan en tu línea."),
        ("arreglo", "Si pulsas «Ver análisis» sin el juego abierto, el análisis se carga en cuanto lo abras."),
        ("arreglo", "Los puntos de liga aparecen en «Tu última partida» en cuanto llegan, y tras un corte largo del juego se vuelve a leer tu historial."),
    ]},
    {"v": "1.29.0", "fecha": "26 de noviembre de 2026", "titulo": "Ideas de baneo desde el primer día", "items": [
        ("nuevo", "Si en tus partidas ningún rival destaca todavía, en la fase de baneos ves los campeones más jugados que más están ganando en tu línea este parche, con su porcentaje de victorias."),
        ("arreglo", "Al terminar una partida ya no aparece el botón «Enviar al cliente», porque entonces no sirve."),
        ("arreglo", "En Campeones, la columna «Forma» solo aparece si cabe. En el Historial, los títulos de las columnas están justo encima de las filas."),
    ]},
    {"v": "1.28.0", "fecha": "26 de noviembre de 2026", "titulo": "Más cómoda en la selección y en ventanas estrechas", "items": [
        ("mejora", "En la selección, el botón «Enviar al cliente» está arriba de la build. La explicación aparece al pasar el ratón por encima."),
        ("arreglo", "Con la ventana estrecha ya no se cortan textos en «Tu partida», el equipo rival, las recomendaciones, las mejoras de Mayhem, el parche y «Qué aprender»."),
        ("arreglo", "En el análisis de una partida y en los premios de ARAM, las cifras se colocan en dos o tres columnas cuando la ventana es estrecha."),
    ]},
    {"v": "1.27.0", "fecha": "26 de noviembre de 2026", "titulo": "Tu última partida, a la vista", "items": [
        ("nuevo", "En Inicio aparece «Tu última partida»: si ganaste o perdiste, los puntos de liga, tu campeón, tus asesinatos, muertes y asistencias, y tu objetivo para la siguiente. El botón «Ver análisis» abre el análisis completo."),
        ("arreglo", "Si el juego se corta un momento durante la selección, la aplicación sigue con lo que ya tenía cargado y los consejos vuelven enseguida."),
    ]},
    {"v": "1.26.0", "fecha": "26 de noviembre de 2026", "titulo": "Más rápida y más fiable", "items": [
        ("arreglo", "Los consejos de la selección de campeón aparecen al momento. Antes la aplicación volvía a leer todo tu historial al empezar cada selección y podían tardar más de diez segundos."),
        ("arreglo", "Con la escala de Windows distinta del 100 %, la ventana ya no se hace más pequeña cada vez que la abres, y las ventanas de aviso ya no se salen de la pantalla."),
        ("arreglo", "Si cierras el juego a mitad de una selección, LOL-E deja de mostrarla como si siguiera."),
        ("arreglo", "La aplicación se abre antes, aunque la red vaya lenta. Y si en una instalación nueva tu cuenta aún no había cargado, se detecta después."),
        ("mejora", "La ventana se repinta menos durante la selección y la partida, y no trabaja mientras está minimizada."),
        ("nuevo", "En la selección, bajo «Te toca elegir», ves de un vistazo el tipo de daño, los tanques y el control de los rivales y de tu equipo. En partida, el de los rivales."),
        ("nuevo", "En el Historial, botones para ver solo Solo/Dúo, Flexible o ARAM."),
        ("mejora", "Los campeones recomendados muestran su nombre debajo. El cálculo de la afinidad queda plegado y se abre con un clic."),
        ("mejora", "El botón de la franja naranja dice a dónde te lleva: «Ver mi plan», «Volver a la selección» o «Ir a Inicio»."),
        ("mejora", "En partida, tu build aparece antes que el selector de rival. Quien instala LOL-E por primera vez ve la oferta del recorrido guiado."),
    ]},
    {"v": "1.25.1", "fecha": "26 de noviembre de 2026", "titulo": "Textos más claros y completos", "items": [
        ("arreglo", "Con la escala de Windows o el tamaño de interfaz por encima del 100 %, el texto de esta ventana (y el de la pregunta del contador) salía cortado por la derecha. Ya se ve entero."),
        ("mejora", "Repasada la redacción de toda la aplicación: frases más claras, singulares y plurales correctos y menciones a botones que ya no existían."),
    ]},
    {"v": "1.25.0", "fecha": "26 de noviembre de 2026", "titulo": "Selección y partida más claras", "items": [
        ("nuevo", "Atajos «Ir a»: en la selección de campeón y durante la partida hay una fila de botones fija arriba. Con un clic vas a tu build, las recomendaciones, tu equipo, los rivales o los consejos."),
        ("mejora", "En partida se ve más sin desplazarte: la cabecera ocupa una línea, el marcador es más pequeño y los objetos de tu build salen primero."),
        ("mejora", "Durante la partida, las runas, los hechizos y el objeto inicial (que ya has elegido) quedan plegados tras el enlace «Runas, hechizos e inicio»: púlsalo para verlos."),
        ("mejora", "En la selección, los bloques cambian de orden según el momento. En los baneos van primero las ideas de baneo; al elegir, las recomendaciones; y con tu campeón bloqueado, su build."),
        ("mejora", "Un campeón marcado pero sin bloquear aparece como «Sin confirmar», en naranja. No cuenta para las recomendaciones, y no se te sugiere banear el que está marcando un aliado."),
        ("mejora", "En ARAM y Mayhem se muestra una sola build para que veas antes el banquillo. Las demás se abren con un clic."),
        ("arreglo", "Después de un intercambio de campeones ahora se ven los correctos, también el tuyo."),
        ("arreglo", "Al cambiar los filtros, la fila de campeones recomendados se queda en su sitio."),
        ("mejora", "Durante la partida ya no se avisa cuando tu rival sube de nivel o compra un objeto, ni se muestran sus tiempos de recarga. Es por precaución con las normas de Riot."),
    ]},
    {"v": "1.24.2", "fecha": "23 de noviembre de 2026", "titulo": "Un fondo azul medianoche", "items": [
        ("mejora", "El tema oscuro predeterminado cambia el casi negro por un azul medianoche algo más cálido y con más profundidad; las tarjetas mantienen su contraste. Si prefieres otro tono, puedes elegirlo en Ajustes › Apariencia."),
    ]},
    {"v": "1.24.1", "fecha": "22 de noviembre de 2026", "titulo": "La pregunta de «contar tu instalación», más clara", "items": [
        ("mejora", "La ventana que pregunta si quieres contar tu instalación ahora explica para qué sirve (saber cuánta gente usa LOL-E y dónde seguir mejorándola) y deja aceptar con un botón, sin ir a Ajustes. Sigue siendo anónimo y opcional: solo se envía un número aleatorio y la versión, y la IP no se guarda."),
        ("mejora", "«Ahora no» (o cerrar la ventana) te lo vuelve a preguntar como mucho dos veces más, con una semana de por medio; «No volver a preguntar» lo cierra para siempre. Nunca se envía nada sin tu sí, y puedes cambiarlo en Ajustes › Privacidad."),
        ("mejora", "Más seguridad para tus datos: copia diaria automática de tus puntos de liga, tus ajustes y las fotos de rango, con recuperación sola si un archivo se dañara."),
        ("mejora", "Al abrir el Plan por primera vez ya no hay un parón: tus análisis guardados se leen en segundo plano al arrancar."),
        ("arreglo", "Las fotos de rango de op.gg se guardan con tu fecha local (antes con la de Corea), para que cuadren con tus partidas."),
    ]},
    {"v": "1.24.0", "fecha": "22 de noviembre de 2026", "titulo": "Ayúdame a contar cuánta gente usa LOL-E (opcional y anónimo)", "items": [
        ("nuevo", "Una pregunta, una sola vez: si quieres «contar tu instalación». Es opcional y está apagado hasta que digas que sí; «No, gracias» es la opción destacada y cerrar la ventana equivale a no. Si aceptas, una vez al día se envía solo un número aleatorio de tu instalación y la versión de LOL-E. Nunca tu nombre, tu cuenta de LoL, tus partidas ni tus ajustes, y la dirección IP no se guarda: el servidor solo deduce una zona aproximada (comunidad autónoma) y después descarta la dirección."),
        ("nuevo", "Ajustes › Privacidad: el interruptor para cambiar de opinión cuando quieras (al apagarlo se borra el registro de tu instalación en el servidor) y «Ver exactamente qué se envía»."),
    ]},
    {"v": "1.23.0", "fecha": "22 de noviembre de 2026", "titulo": "Nueva pantalla «Parche»: las notas oficiales y cómo cambia el juego", "items": [
        ("nuevo", "Pantalla «Parche» en la barra lateral: las notas oficiales de Riot en español, tal como las publica (sin traducir ni resumir), con fichas «antes → después», la nota de los diseñadores y una marca de mejora, ajuste o debilitación calculada de los números. Filtra por sección, por tipo de cambio, por «solo mis campeones» o con el buscador. Solo modos que se juegan (sin TFT, aspectos ni pase)."),
        ("nuevo", "En «Estadísticas» del parche: cómo se mueven victorias, uso y baneos frente al parche anterior (Lolalytics, tu elo y superiores), quién cambia de línea y qué pasó con los campeones tocados en las notas. Solo cuenta cambios que superan el margen de error y avisa de «datos provisionales» los primeros días."),
        ("nuevo", "«Tus campeones en este parche»: cuáles de los que juegas tocan las notas y cómo te iba antes y desde el parche. Bajo el campeón que eliges en la selección y en Partida sale una línea «Parche 26.23: ▲ Mejora» si lo tocaron. Cuando sale un parche nuevo, la barra lo avisa con un punto y el pie dice cuáles de tus campeones toca."),
        ("mejora", "La Ayuda y la demostración guiada tienen una lección y preguntas nuevas sobre el parche."),
        ("mejora", "Si el cliente da 9 de los 10 jugadores de la partida, LOL-E vuelve a leerlos unos segundos y completa el tablero. El bloque en vivo añade los temporizadores del Heraldo de la Grieta (15:00) y de los inhibidores (5 minutos caídos)."),
        ("mejora", "Menos CPU en la selección de campeón: la selección consume menos al cargar imágenes, y la tarjeta de contrarrestos solo se actualiza si cambia lo que enseña."),
        ("mejora", "Si una actualización no llega a completarse, LOL-E te lo dice al abrirse y te deja reintentarla con «Actualizar»."),
    ]},
    {"v": "1.22.27", "fecha": "22 de noviembre de 2026", "titulo": "Más fiable en la cola, en la partida y con tus datos", "items": [
        ("arreglo", "Si alguien no acepta la partida encontrada y el cliente enseña otra enseguida, el aviso sonoro vuelve a sonar (antes podía no sonar la segunda vez)."),
        ("arreglo", "En los contrarrestos faltaban los campeones con apóstrofo o «&» (Cho'Gath, Kai'Sa, K'Sante, Vel'Koz, Kog'Maw, Nunu…). Ya salen, y si el rival es uno de ellos, «Tu enfrentamiento» ya no dice que no hay datos."),
        ("arreglo", "El selector de «Rival de línea» dejaba de salir tras un fallo de datos (red caída o línea sin datos) hasta reiniciar la app."),
        ("mejora", "Tus datos están más protegidos: el historial, los PL, los ajustes y las partidas con rival se guardan de forma segura ante cortes de luz, y un archivo dañado se aparta en vez de sobrescribirse con uno vacío."),
        ("mejora", "Las recomendaciones se fían menos de las muestras pequeñas: tu historial en un rol se suaviza con el resto de tus partidas con ese campeón, el meta con pocas partidas pesa menos, y los bans y las sinergias de dúo usan tu línea y la del aliado. Las partidas anuladas por remake ya no cuentan como derrota."),
        ("mejora", "«Tu enfrentamiento» en partida dice «favorable» o «desfavorable» solo si el dato supera el margen de error, y se reintenta solo si Lolalytics falla. Las listas de contrarrestos ya no proponen campeones baneados o ya elegidos."),
        ("arreglo", "La partida en vivo ya no se repinta sin parar con los iconos de mejoras de Mayhem, no aplica el plan de otro campeón si abres LOL-E con la partida empezada, marca bien quién eres si dos jugadores se llaman igual y no apaga el aviso del dragón con un reparto 2-2."),
        ("arreglo", "Más robusto el seguimiento de la cola: la selección se ve como «En selección», un fallo puntual del cliente no la da por terminada, una partida ya empezada al abrir LOL-E también se analiza al terminar y un análisis pendiente no se pierde por un corte de red."),
        ("mejora", "La actualización automática no se instala con cola, selección o partida en curso (ni mientras se cierra la partida), y si el instalador no se puede lanzar, LOL-E sigue abierto y te lo dice."),
    ]},
    {"v": "1.22.26", "fecha": "17 de noviembre de 2026", "titulo": "Arreglos tras una revisión", "items": [
        ("arreglo", "Si abandonas una selección (esquivas o cancelas la cola), el plan de esa selección ya no se queda colgado como si siguiera en curso."),
        ("arreglo", "En «Mejores campeones contra tus rivales», la línea habitual de cada rival sale de dónde se juega más este parche, no de un orden alfabético; la etiqueta «lo tienes» tiene en cuenta todos tus campeones."),
        ("arreglo", "Si Lolalytics no responde, esa tarjeta lo dice en español y se reintenta sola al cabo de un rato."),
        ("arreglo", "Pulsar varias veces seguidas el número de versión ya no lanza varias búsquedas de actualización."),
    ]},
    {"v": "1.22.25", "fecha": "17 de noviembre de 2026", "titulo": "Siguiente objeto en vivo más fiable", "items": [
        ("arreglo", "Con la familia de la Lágrima (Manamune, Bastón del arcángel, Llegada del invierno) ya no se propone «comprar» Muramana, Abrazo del serafín o El gran invierno cuando solo son la transformación de lo que llevas, ni se repite Manamune si ya tienes Muramana."),
        ("arreglo", "El siguiente objeto ya no propone otro par de botas si llevas unas de segundo nivel, ni los objetos de misión del apoyo (Atlas, Brújula, Botín y sus mejoras)."),
        ("mejora", "Los objetos de la partida que la app no reconoce (por ejemplo, mejorados por Ornn) se anotan en el registro para poder enseñárselos."),
    ]},
    {"v": "1.22.24", "fecha": "16 de noviembre de 2026", "titulo": "Mejores campeones contra tus rivales y búsqueda de actualizaciones", "items": [
        ("nuevo", "En la selección, una tarjeta nueva «Mejores campeones contra tus rivales»: para tu rival de línea (5) y para los demás rivales ya elegidos (3) enseña los que más le ganan, con el porcentaje y las partidas de cada cruce, y marca los que tienes. Va aparte de la afinidad: aquí solo cuenta el enfrentamiento."),
        ("nuevo", "Pulsa el número de versión de la cabecera para buscar actualizaciones sin cerrar la app: dice «buscando…», «al día ✓» o «hay una nueva»."),
        ("arreglo", "Al empezar una cola nueva, «En vivo» olvida lo de la partida anterior (plan, marcador, jugadores, mejoras de Mayhem y la pestaña Análisis). A veces se quedaba con su información."),
        ("mejora", "La Ayuda tiene dos preguntas nuevas: los mejores campeones contra tus rivales y cómo buscar actualizaciones."),
    ]},
    {"v": "1.22.23", "fecha": "15 de noviembre de 2026", "titulo": "Ayuda dentro de la app", "items": [
        ("nuevo", "Un botón «?» en la cabecera (o la tecla F1) abre la Ayuda: arriba te explica la pantalla en la que estás (qué es, cuándo la verás y de dónde salen sus datos) y debajo hay 14 preguntas frecuentes con buscador, como «¿Dónde encuentro las runas y builds recomendadas?» o «¿Cómo uso la app durante la partida?». Cada una tiene un botón «Enséñamelo» que te lleva a la pantalla."),
    ]},
    {"v": "1.22.22", "fecha": "15 de noviembre de 2026", "titulo": "«Tu año en LoL» más claro y concreto", "items": [
        ("mejora", "«Tu año en LoL» ahora separa lo útil para mejorar (campeón a revisar, mejor y peor línea y franja, qué pasa tras perder dos seguidas, el último mes) de las curiosidades (rachas, partida más larga, tu estilo), en fichas, y cada dato dice sobre cuántas partidas se calcula y cuándo fue."),
        ("mejora", "«El que más te mata» pasa a llamarse «Con el que más mueres», porque se refiere a tu propio campeón, y la imagen para compartir lleva el periodo y dos columnas."),
        ("arreglo", "El desplegable «Tu año en LoL» ya no cambia de sitio al abrirlo: queda siempre bajo su título."),
        ("mejora", "La página «Campeones» se titula igual que su botón de la barra lateral."),
    ]},
    {"v": "1.22.21", "fecha": "15 de noviembre de 2026", "titulo": "Navegación lateral, tarjeta de tu partida y tu estilo de juego", "items": [
        ("nuevo", "En el análisis de cada partida, «Guardar tarjeta de la partida»: una imagen sobria con tu campeón, el resultado, tus cifras, los PL y cómo fuiste frente a tu media, para compartirla."),
        ("nuevo", "Navegación nueva: una barra lateral con iconos (y los nombres si la ventana es ancha) sustituye a las pestañas de arriba. «Partida» pasa a «En vivo» y se tiñe de ámbar durante la cola, la selección y la partida; una banda ámbar arriba dice la fase y el campeón, con el reloj y un botón para ir y volver entre la partida y la consulta. «Repertorio» se llama «Campeones» y «Datos» se abre desde Ajustes. Los atajos Ctrl+1…6 no cambian."),
        ("nuevo", "En «Tu año en LoL» sale ahora tu estilo de juego (el kamikaze, el superviviente, el granjero, el vigía, el asistente o el todoterreno), con el dato que lo justifica. Es un guiño: sale de tus cifras por minuto."),
    ]},
    {"v": "1.22.20", "fecha": "14 de noviembre de 2026", "titulo": "Tu año en LoL y una interfaz más uniforme", "items": [
        ("nuevo", "En el Historial, «Tu año en LoL»: un resumen sobrio de tu temporada (partidas, victorias, horas, rachas, día más intenso, mejor franja, tu mejor campeón y el que más te mata) que puedes guardar como imagen para compartirlo."),
        ("mejora", "Los espaciados de toda la interfaz siguen ahora una escala única, así que las pantallas respiran igual."),
    ]},
    {"v": "1.22.19", "fecha": "14 de noviembre de 2026", "titulo": "Objetivos de la Grieta, dónde mueres y tu objetivo cumplido", "items": [
        ("nuevo", "En directo: avisos estimados de cuándo salen el dragón, las larvas del Vacío y el Barón (el último minuto antes), con los tiempos de la wiki oficial."),
        ("nuevo", "Historial: «Dónde mueres (aprox.)», con las zonas del mapa donde más caes (río, jungla propia o rival), cuando hay muertes suficientes."),
        ("nuevo", "El análisis de cada partida dice si cumpliste el objetivo que te marcó tu patrón de derrotas."),
        ("nuevo", "Inicio: si llevas 2 o más derrotas seguidas, el aviso aparece también antes de entrar en otra cola, con tu propio dato."),
        ("mejora", "Las fichas de Inicio ocupan todo el ancho cuando la última queda sola, y el patrón de derrotas se calcula como mucho cada 30 s para pesar menos."),
    ]},
    {"v": "1.22.18", "fecha": "14 de noviembre de 2026", "titulo": "Tu sesión, tus patrones y menos coste para el juego", "items": [
        ("nuevo", "En el Historial: si llevas 2 o más derrotas seguidas, LOL-E lo dice con tu propio dato (cómo te va tras perder) y te indica tu mejor franja horaria, solo cuando hay partidas suficientes."),
        ("nuevo", "Patrón repetido en tus derrotas (muertes tempranas, farmeo o oro por detrás) a partir de tus análisis guardados, y en la pestaña Partida un objetivo medible sacado de él."),
        ("nuevo", "En directo: aviso cuando tu rival directo llega a nivel 6, 11 o 16 o compra objetos importantes."),
        ("nuevo", "La gráfica de rango estima hacia atrás las partidas sin PL guardado (a trazos; se puede ocultar con «Solo reales»)."),
        ("mejora", "LOL-E usa prioridad baja y no repinta el bloque en vivo con la ventana minimizada, para pesar lo mínimo mientras juegas."),
        ("mejora", "La ficha «Racha» del Historial ocupa todo el ancho cuando queda sola."),
    ]},
    {"v": "1.22.17", "fecha": "14 de noviembre de 2026", "titulo": "El resultado, a primera vista en el Historial", "items": [
        ("nuevo", "En el Historial, cada partida lleva una franja verde o roja a la izquierda y un aro del mismo color en la foto del campeón, para ver si ganaste o perdiste sin mirar al chip de la derecha. Los remakes van en gris."),
    ]},
    {"v": "1.22.16", "fecha": "14 de noviembre de 2026", "titulo": "Tu rango hacia atrás, estimado", "items": [
        ("nuevo", "En «Tu rango en el tiempo», las partidas de las que LOL-E no guardó los PL se estiman con tus victorias y derrotas (a trazos y con el punto hueco) para que la gráfica llegue más atrás. Se apoyan en tus puntos reales y en las fotos de op.gg, y cuadran con ellos. Puedes ocultarlas con «Solo reales»."),
    ]},
    {"v": "1.22.15", "fecha": "14 de noviembre de 2026", "titulo": "La gráfica de rango respeta el tramo que eliges", "items": [
        ("arreglo", "En «Tu rango en el tiempo», cambiar de tramo (7, 30, 90 días, este año, todo) no parecía hacer nada cuando el historial guardado era corto. Ahora el eje es el tramo elegido y una nota dice desde cuándo hay datos guardados."),
    ]},
    {"v": "1.22.14", "fecha": "14 de noviembre de 2026", "titulo": "Partida en vivo rediseñada, tu rango en el tiempo y más runas", "items": [
        ("nuevo", "«Tu rango en el tiempo»: una gráfica en el inicio con tus PL por fecha y el rango real (divisiones marcadas), con filtros por tramo (20 partidas, 7, 30, 90 días, este año, todo) y por cola. Al pasar el ratón por un punto ves el campeón, el resultado y los PL de esa partida. Marca tu pico de la temporada y cómo acabaste la anterior. Usa tus partidas vistas por LOL-E y las fotos diarias de rango de op.gg, que se guardan y van sumando."),
        ("nuevo", "Runas con opciones: «Más usada» y «Mayor % de victorias», cada una con su % de victorias, su uso y sus partidas."),
        ("mejora", "La partida en vivo ya no se recarga entera cada pocos segundos: se actualiza en sitio, sin parpadeos. Arriba, una tira compacta (reloj, barras de bajas y de oro en objetos, objetivos, tu siguiente compra y tu rival directo) y los diez jugadores en un pliegue, emparejados por línea, debajo de tu build y tus runas, que ahora se ven en la primera pantalla."),
        ("arreglo", "Las torres y los inhibidores salían siempre a 0 en el marcador en vivo. Ahora cuentan bien, y se añaden las larvas del vacío."),
        ("arreglo", "Al acabar la partida la pestaña «Partida» podía quedarse en blanco si estabas desplazado hacia abajo. Ahora vuelve arriba al cambiar a «Análisis»."),
        ("arreglo", "La variación de PL de una partida no se guardaba si el rango no se había leído al arrancar. Ahora se lee al encontrar partida y se reintenta hasta que empieza."),
    ]},
    {"v": "1.22.13", "fecha": "13 de noviembre de 2026", "titulo": "Un objeto contra tus rivales, aviso de compra y datos que aguantan sin red", "items": [
        ("nuevo", "En el bloque en vivo, un objeto concreto de tu build contra lo que llevan los rivales (penetración si acumulan armadura o resistencia mágica; si no, defensa contra su tipo de daño). Orientativo."),
        ("nuevo", "Un sonido suave, una vez por objeto, cuando tu oro ya llega para el siguiente de tu build. Se apaga en Ajustes («Aviso al poder comprar el siguiente objeto») o con los avisos sonoros."),
        ("mejora", "Al terminar la partida, tu daño y tu visión por minuto frente a tu media (la visión solo en la Grieta)."),
        ("mejora", "Sin red, la build, el meta, las builds de op.gg y las tendencias usan lo último guardado y lo avisan; el meta y las tendencias solo si son de tu rango y tu región. Una build obsoleta se reintenta sola cada 5 minutos."),
        ("mejora", "El informe de diagnóstico de Ajustes incluye más datos (esquema, partidas con línea antigua, PL guardados, edad del meta y ajustes) y la nota explica qué enviar."),
        ("arreglo", "Las partidas anuladas por remake ya no hacen esperar un cambio de PL que no llega ni guardan una variación falsa."),
        ("arreglo", "Si Lolalytics cambia el formato de su página, el aviso lo explica; el puesto de op.gg ya no se borra si la página deja de traerlo."),
    ]},
    {"v": "1.22.12", "fecha": "13 de noviembre de 2026", "titulo": "Tus PL en un gráfico, «Qué aprender» y datos que no desaparecen sin red", "items": [
        ("nuevo", "En el inicio, «Rango y logros» tiene una ficha «Tus PL guardados»: al pulsarla ves tus PL acumulados partida a partida en clasificatorias. Solo cuentan las partidas que LOL-E vio con la app abierta."),
        ("nuevo", "En Repertorio, «Qué aprender»: si una línea que juegas mucho depende de un solo campeón, te propone un segundo de los que ya tienes, con buena tasa de victoria en el parche."),
        ("mejora", "Si Lolalytics no responde, la build y el meta usan lo último que se guardó (y lo dicen) en vez de quedarse vacíos."),
        ("mejora", "Si Lolalytics cambia el formato de su página, el aviso lo explica y te manda al informe de diagnóstico, en vez de decir que no hay build."),
    ]},
    {"v": "1.22.11", "fecha": "13 de noviembre de 2026", "titulo": "Partida en vivo, Repertorio visible y un arreglo del congelado", "items": [
        ("nuevo", "En «Partida», durante la partida, un bloque EN VIVO con el marcador, los objetivos y los 10 jugadores (nivel, bajas, farmeo, objetos y oro en objetos), una lectura de los objetos rivales (tipo de daño y defensas) y cómo vas frente a tu rival directo. Se repinta solo cada ~10 s y se puede apagar en Ajustes."),
        ("nuevo", "En ese bloque, tu siguiente objeto de la build de la web y cuánto oro te falta, restando los componentes que ya llevas."),
        ("nuevo", "El Repertorio tiene pestaña propia (Ctrl+4); el Historial pasa a Ctrl+5."),
        ("nuevo", "Al terminar la partida, tu KDA y tu farmeo frente a tu media con ese campeón (o en el modo)."),
        ("arreglo", "Corregido un fallo raro que podía dejar la ventana congelada para siempre."),
        ("arreglo", "Si esquivabas una partida, LOL-E daba por terminada la anterior (la reanalizaba, esperaba y podía borrar su variación de PL). Ya no."),
        ("arreglo", "El pie de la ventana ya no se queda en «Cargando tus datos…» una vez cargados."),
    ]},
    {"v": "1.22.10", "fecha": "13 de noviembre de 2026", "titulo": "Tu línea y tu rival de línea, mucho más fiables", "items": [
        ("arreglo", "El cliente de LoL etiqueta mal la línea de muchos jugadores: en tus últimas 30 partidas, solo 14 de 60 equipos tenían los cinco puestos distintos según el cliente (en casi la mitad aparecían dos junglas y ningún toplane). LOL-E ahora deduce la línea por señales fiables (el objeto de rol, Aplastar y las botas del tirador) y completa el último puesto por eliminación: 55 de 60 equipos quedan bien repartidos."),
        ("arreglo", "«Tu rival de línea» en las partidas pasadas ya se encuentra también cuando juegas de apoyo o de tirador (antes salía vacío), y no se confunde con el jungla enemigo. Esto mejora el Historial, el Repertorio y las estadísticas contra cada rival."),
        ("arreglo", "El cliente a veces entrega solo las últimas 20 partidas aunque se le pidan más. Las que faltan se recalculan ahora una a una con su detalle, así que ninguna se queda con una línea antigua o sin línea."),
    ]},
    {"v": "1.22.9", "fecha": "13 de noviembre de 2026", "titulo": "Recomendaciones contra tu rival, descargas más fiables y menos datos de otros", "items": [
        ("mejora", "Si eliges a mano tu rival de línea, las recomendaciones se recalculan contra él (puntuación, «contra tu rival» y orden), no solo la build y la guía. «Auto» vuelve al rival que se deduce solo."),
        ("arreglo", "En algunos PC con Windows, las descargas de builds, meta, iconos u op.gg fallaban por un certificado de seguridad que Windows aún no tenía y LOL-E no avisaba. Ahora LOL-E lleva sus propios certificados raíz además de los de Windows; la conexión se verifica igual de estricta."),
        ("mejora", "La build indica de qué parche son sus datos y cuándo se leyeron («parche 26.22, leída hoy») y avisa si son de un parche anterior al del juego."),
        ("mejora", "LOL-E ya no guarda nombres ni identificadores de tus compañeros y rivales en sus archivos de depuración (la última selección y las muestras de la partida en vivo). Lo que había se limpia solo al actualizar, y las muestras caducan a las dos semanas."),
    ]},
    {"v": "1.22.8", "fecha": "13 de noviembre de 2026", "titulo": "Tu línea, bien contada", "items": [
        ("arreglo", "Partidas de toplane que salían como «Jungla» en el Historial y el Repertorio (por ejemplo, Renekton). El cliente de LoL a veces etiqueta como jungla a quien juega arriba, y LOL-E se fiaba de esa etiqueta. En tus datos, de 16 partidas marcadas como jungla solo 5 lo eran. Ahora la jungla se reconoce por llevar Aplastar, que es lo que de verdad la distingue."),
        ("arreglo", "El mismo fallo falseaba «tu rival de línea» en las partidas pasadas (podía salir el jungla enemigo en vez del toplane) y la línea habitual que se ve de otros jugadores."),
        ("mejora", "Las partidas que el cliente aún guarda (las últimas 200) se corrigen solas al conectar. Las más antiguas que figuraban como jungla se quedan sin línea en vez de con una equivocada: mejor ninguna que una falsa."),
    ]},
    {"v": "1.22.7", "fecha": "13 de noviembre de 2026", "titulo": "Tus campeones, también al abrir el cliente", "items": [
        ("arreglo", "Si abrías LOL-E justo cuando el cliente de LoL acababa de arrancar, la lista de campeones que tienes podía llegar vacía y LOL-E contaba todos como tuyos: «Mis campeones» y «Los que tengo» no filtraban nada. Ahora lo detecta, lo apunta en el registro de diagnóstico y lo vuelve a pedir cada 30 segundos hasta que llega."),
        ("mejora", "Comprobado con tu cliente real de LoL: cuenta, historial (también el que ya tenías guardado), perfil, maestrías y lectura de un jugador."),
    ]},
    {"v": "1.22.6", "fecha": "13 de noviembre de 2026", "titulo": "Más ágil y con los fallos a la vista", "items": [
        ("mejora", "Las pantallas más cargadas se pintan entre un 25 y un 45 % más rápido: la selección, el plan y el análisis de «Partida» y el «Enfrentamiento» con rival. Medido en una ventana de pruebas; con LoL en marcha la mejora puede notarse distinto."),
        ("arreglo", "Diecisiete lecturas del cliente que fallaban sin decir nada (maestrías, perfil, rango, retos, datos de otros jugadores…) ahora dejan rastro: si el cliente no responde, en el registro de diagnóstico; si es un fallo de LOL-E, en el registro de errores."),
        ("mejora", "La carpeta de datos lleva una versión propia, para poder cambiar su forma en el futuro sin romper lo que ya tienes guardado."),
    ]},
    {"v": "1.22.5", "fecha": "12 de noviembre de 2026", "titulo": "Ahora sí se actualiza sola, y nadie falta en la partida", "items": [
        ("arreglo", "LOL-E no se actualizaba sola en los PC que la instalaron hace tiempo: tenían guardada vacía la dirección de actualizaciones y ya no buscaban versiones nuevas. Esta versión hay que instalarla a mano una vez; a partir de ella, las siguientes llegan solas."),
        ("arreglo", "En «Partida», con la ventana ancha, podía faltar uno de los 10 jugadores cuando dos del mismo equipo venían con la misma línea. Ahora salen siempre los 10, cada uno con su campeón."),
        ("nuevo", "Los jugadores de la partida se enseñan también en ARAM, Arena y personalizadas (antes solo en la Grieta)."),
        ("mejora", "Con la ventana estrecha, un enlace arriba («Ver los jugadores de la partida») baja directamente hasta ellos."),
        ("mejora", "Etiquetas de cada jugador más claras: «4 derrotas seguidas», «Le va bien con él: 4V 1D» (solo con 4 partidas o más), y «Primera vez con este campeón» solo cuando de verdad se sabe."),
        ("nuevo", "Al terminar la partida, el análisis empieza con una frase que resume lo que más pesó y lo mejor."),
    ]},
    {"v": "1.22.4", "fecha": "12 de noviembre de 2026", "titulo": "Cada cuenta, su historial, y un registro para saber qué pasa", "items": [
        ("nuevo", "Historial separado por cuenta: si en este PC se juega con más de una cuenta, sus partidas ya no se mezclan. Tu historial de siempre se copia a la primera cuenta que lo reconoce como suyo (los archivos antiguos no se borran)."),
        ("nuevo", "Registro de diagnóstico: LOL-E apunta qué va pasando (si encuentra el cliente, qué fase detecta, cuántas partidas le entrega). No guarda nombres de jugador. Si algo no te sale, ve a Ajustes y pulsa «Copiar informe de diagnóstico»: ahí van los últimos pasos."),
        ("mejora", "Los avisos de «no hay datos» y de error dicen ahora qué pasa y qué hacer: el análisis sin el cliente abierto, el meta que aún se descarga o está desactivado, los filtros que lo ocultan todo…"),
        ("arreglo", "Si una pantalla fallaba al actualizarse, el error pasaba un instante por el pie y se perdía. Ahora queda guardado en el registro de errores."),
        ("arreglo", "Si el cliente aún no dice qué cuenta eres, LOL-E ya no guarda esas partidas en un archivo común: espera y lo reintenta."),
    ]},
    {"v": "1.22.3", "fecha": "12 de noviembre de 2026", "titulo": "La actualización automática ya no falla en silencio", "items": [
        ("arreglo", "Si la comprobación automática de versiones fallaba (por ejemplo, por un problema pasajero de red o de certificados), LOL-E no decía nada y no volvía a intentarlo hasta 3 horas después. Ahora lo avisa en el pie de la ventana y lo reintenta cada 2 minutos, hasta 5 veces."),
        ("mejora", "Si Windows aún no tiene el certificado que hace falta para validar GitHub, la descarga se hace con la herramienta del propio sistema, que sí lo consigue. Sigue siendo una conexión segura y el instalador se comprueba por su huella como siempre."),
    ]},
    {"v": "1.22.2", "fecha": "12 de noviembre de 2026", "titulo": "Repaso visual: lo importante primero y nada cortado", "items": [
        ("mejora", "Selección: los filtros van plegados tras un botón «Filtros» (con lo que hay activo escrito al lado) y las otras opciones del carrusel están justo bajo la imagen, así que la recomendación y sus alternativas caben en la primera pantalla."),
        ("mejora", "Partida, con la ventana estrecha: primero tu campeón, tu rival y la build; los 10 jugadores van al final. Con la ventana ancha sigue el tablero plegable arriba."),
        ("mejora", "Historial, con la ventana estrecha: «Campeones más jugados y modos» queda plegado y las partidas empiezan en la primera pantalla."),
        ("mejora", "Una sola escala de letra en toda la app (cinco tamaños en vez de trece): los textos más pequeños crecen un punto y se leen mejor."),
        ("mejora", "Inicio: con el cliente cerrado, el aviso dice «Abre League of Legends» en vez de «Esperando la selección de campeón»."),
        ("mejora", "ARAM: la imagen dice «Tu campeón actual» o «Mejor del banquillo para ti», y un campeón sin datos tuyos muestra «—» en vez de un 0."),
        ("mejora", "El resumen de la recomendación ya no repite la afinidad ni las victorias que se ven al lado."),
        ("arreglo", "Textos que salían cortados o montados: la cabecera con la interfaz al 115–130 %, «afinidad» en la vista Lista, las variantes de la build, el botón de la build del rival, notas de Ajustes, «Clasificatorias de 5» en el historial y una cifra del análisis."),
        ("arreglo", "En «Partida», el rango de un jugador desaparecía si tenía varias etiquetas (dúo, partidas juntos), y el contador «Leyendo perfiles» volvía a 0 al repintarse."),
        ("mejora", "Incluye lo de la 1.22.1, que no llegó a publicarse: el análisis ya no puede confundirte con otro jugador y el historial no se bloquea por una partida incompleta."),
    ]},
    {"v": "1.22.1", "fecha": "12 de noviembre de 2026", "titulo": "El análisis ya no te confunde con otro jugador", "items": [
        ("arreglo", "En «Partida > Análisis» podía salir el campeón de otro jugador (por ejemplo, Sona en una partida que jugaste con Lillia). Pasaba cuando LOL-E se abría antes de que el cliente terminara de iniciar sesión: no sabía qué cuenta eras y tomaba al primer jugador de la partida. Ahora tu jugador se busca siempre por tu cuenta; si no se puede saber, la partida no se analiza en vez de adivinar. Los análisis guardados con el jugador equivocado se corrigen solos al abrirlos."),
        ("arreglo", "Una partida que el cliente entregaba incompleta podía impedir que se guardaran todas las demás en el historial. Ahora se salta solo esa, y si el cliente no entrega las partidas se reintenta y el fallo queda en el registro de errores."),
        ("mejora", "La actualización automática solo acepta direcciones de GitHub por HTTPS, además de comprobar la huella del instalador como hasta ahora."),
        ("mejora", "La cola 1740 (Arena) se agrupa con Arena en el historial en vez de salir como «Otros»."),
    ]},
    {"v": "1.22.0", "fecha": "12 de noviembre de 2026", "titulo": "Temas y looks, Datos aparte y tu tarjeta en la carga", "items": [
        ("nuevo", "Temas de color y estilos: en Ajustes > Apariencia eliges una paleta (Predeterminado, Abisal, Neón medianoche, Brasa, Bosque, Cloud Dancer; cada una con modo oscuro y claro) y un estilo de tarjetas (Plano, Brutal con bordes gruesos y sombra dura, o Cristal con bordes luminosos). Son independientes: cualquier paleta vale con cualquier estilo, y el estilo cambia esquinas, bordes y sombras en toda la app."),
        ("nuevo", "Siete looks con personalidad propia, que no son solo colores: Terminal (todo en monoespaciada, verde fosforito), Papel (serif, crema y titulares subrayados), Blueprint (azul de plano, doble línea y rotulación técnica), Hextech (oro y azul profundo con doble marco), Arcade (neón sobre morado, bordes gruesos y sombra de color), Neón Tokio (doble borde luminoso rosa y cian) y Océano (esquinas muy redondas y verdes azulados). Cada uno trae su tipografía, su forma y su manera de titular las tarjetas."),
        ("mejora", "Todos los temas pasan una auditoría de contraste (texto, acentos y colores de victoria, derrota, aliado y rival), y la victoria y la derrota se distinguen también por forma (cuadrado entero o bajo) además del color. Los colores de rango son legibles en modo claro."),
        ("mejora", "«Datos» sale de las pestañas y pasa a un botón junto a Ajustes: son fuentes, cálculo y glosario, no un uso diario."),
        ("mejora", "«Jugadores de la partida» muestra también tu tarjeta (tus 10 últimas, rango, etiquetas y la ventana al pasar el ratón) y carga los 10 perfiles de una vez: ya no se redibuja por cada jugador que llega, solo avanza un contador."),
    ]},
    {"v": "1.21.0", "fecha": "11 de noviembre de 2026", "titulo": "Claves del campeón", "items": [
        ("nuevo", "«Claves del campeón» sobre la build, en la selección y en Partida > Plan: lo que cambia cómo se compra o se juega y no sale en las estadísticas. Por ejemplo, qué evoluciona cada habilidad de Kai'Sa (100 de AD, 100 de AP, 100 % de velocidad de ataque), los puntos de evolución de Kha'Zix, las cargas permanentes de Nasus o Veigar, las formas de Jayce o Kayn, o que Cassiopeia sí puede comprar botas. Son 250 claves de 95 campeones, verificadas en dos pasadas con notas de parche de Riot, Data Dragon y Lolalytics."),
        ("mejora", "Cada bloque indica el parche en el que se verificó y avisa cuando el parche actual es otro: los datos pueden haber cambiado y conviene comprobarlos. Se puede plegar y recuerda si lo dejaste abierto."),
        ("mejora", "«Jugadores de la partida» (pantalla de carga) se puede plegar para centrarte en la build, ya no sale en ARAM, Arena ni personalizadas, y la ventana al pasar el ratón enseña más: cómo le va con su campeón, su maestría, su línea habitual y los súbditos por minuto, el daño y la duración de cada partida."),
    ]},
    {"v": "1.20.0", "fecha": "11 de noviembre de 2026", "titulo": "Los 10 jugadores en la pantalla de carga y actualizaciones solas", "items": [
        ("nuevo", "Pantalla de carga: en Partida > Plan ves a los 10 jugadores a la vez, cada línea frente a su rival. Cada tarjeta lleva su campeón, su rango, sus últimas partidas en puntos verdes y rojos y etiquetas con lo destacado: mucha maestría con el campeón, primera vez con él, racha, especialista, fuera de su línea, posible cuenta secundaria, dúo contigo…"),
        ("nuevo", "Comparativa de equipos: rango medio, victorias recientes, maestría media con el campeón que llevan, daño físico y mágico, tanques y control; el lado mejor se marca en verde."),
        ("nuevo", "Pasa el ratón por una tarjeta para ver sus últimas 10 partidas (victoria o derrota, muertes/asistencias, KDA, cola y cuándo), su media, lo que más juega y avisos. Un clic abre su perfil completo bajo la línea."),
        ("mejora", "Con la línea de cada rival ya conocida, el plan deja de adivinar contra quién juegas: tu rival directo sale marcado y la build, las runas y la guía se rehacen contra él (salvo que lo hayas elegido tú a mano)."),
        ("nuevo", "Actualizaciones automáticas: LOL-E busca versiones nuevas al abrirse y cada pocas horas, y las instala solo (descarga, comprueba la huella y se reinicia), sin que nadie tenga que pulsar nada. Nunca lo hace durante la cola, la selección ni la partida: espera a que acabe. Se puede desactivar en Ajustes > Actualizaciones."),
        ("arreglo", "El récord de un rango ajeno («106V 0D, 100 %») ya no se muestra cuando el cliente no da las derrotas de otros jugadores."),
    ]},
    {"v": "1.19.0", "fecha": "10 de noviembre de 2026", "titulo": "Elige tu rival de línea", "items": [
        ("nuevo", "«Rival de línea»: cuando no sabes contra quién vas (por ejemplo en top, donde los rivales no traen línea) puedes elegir uno de los campeones rivales ya visibles. La build, las runas, el duelo y la guía se rehacen contra él, y cada ficha muestra el % de victorias de tu campeón contra ese rival en tu línea. «Auto» vuelve a la detección."),
        ("nuevo", "Lo mismo en Partida > Plan, para corregirlo cuando ya veas contra quién juegas (pantalla de carga o partida en curso)."),
        ("mejora", "El rival elegido solo vale para esa selección: al empezar otra, vuelve a Auto."),
    ]},
    {"v": "1.18.1", "fecha": "10 de noviembre de 2026", "titulo": "El conjunto de objetos llega a la partida", "items": [
        ("arreglo", "«Enviar al cliente» guardaba el conjunto en tu cuenta, pero el juego solo lo lee al empezar la partida y el cliente lo copiaba a su carpeta con retraso (hasta después de que la partida arrancara), así que no aparecía en la tienda. Ahora LOL-E también escribe el archivo en la carpeta del campeón (Config/Champions/<campeón>/Recommended) y comprueba que el cliente lo ha copiado."),
        ("mejora", "El botón explica qué ha pasado: si ya está en la carpeta del juego, o si no se ha podido copiar. Recuerda enviarlo durante la selección de campeón (o activar «Enviar siempre al elegir campeón»); con la partida ya cargada, el conjunto aparece en la siguiente."),
    ]},
    {"v": "1.18.0", "fecha": "10 de noviembre de 2026", "titulo": "Guía de juego, build al cliente y sonidos por fase", "items": [
        ("nuevo", "Nueva «Guía de juego» con tu campeón elegido, en la selección de campeón y en Partida > Plan: sus habilidades con enfriamientos, costes y alcances, su pasiva, los consejos que Riot escribe para jugar con él y sus picos de poder (niveles de la definitiva, habilidad principal y coste de los primeros objetos)."),
        ("nuevo", "«Tu duelo contra X»: compara a los dos campeones y te dice quién tiene alcance y velocidad, quién llega mejor al nivel 1, quién escala mejor, cuánto tarda en volver cada habilidad del rival (tu hueco para entrar), el maná que aguanta cada uno y su tipo de daño, más los consejos de Riot contra ese campeón y sus habilidades."),
        ("nuevo", "Botón «Enviar al cliente» en la build: crea en tu cliente de League un conjunto de objetos propio («LOL-E · campeón · línea») con inicio, botas, objetos principales, opciones de 4.º, 5.º y 6.º, una variante de más victorias y objetos para cada situación (los que encajan con el equipo rival, marcados con ★), para verlo en la tienda durante la partida. Solo toca los conjuntos de LOL-E, nunca los tuyos. También hay un interruptor para enviarlo solo al elegir campeón (desactivado por defecto)."),
        ("mejora", "Repaso estético centrado en el contraste: capas de color más separadas (fondo, tarjeta, panel interior), tarjetas con «sombra» y reflejo en el borde, barra de acento en los títulos, campos de texto y selectores hundidos, botones con borde, textos secundarios más claros, franja de estado (verde al elegir, rojo al banear) en la tarjeta de turno, cabecera de día más marcada en el historial y barras de desplazamiento discretas. También en el tema claro."),
        ("nuevo", "Sonido propio para cada fase: partida encontrada, tu turno de baneo, tu turno de elegir, campeón confirmado y empieza la partida. En Ajustes > Sonido de cada fase eliges uno de los sonidos de la app, «Sin sonido» o «Mi archivo…» con un .wav tuyo (se ajusta al volumen general), y un botón para probarlo. Por defecto suenan la partida encontrada (campana) y el campeón confirmado (arpegio); el baneo y el turno de elegir siguen con tu sonido de siempre."),
        ("arreglo", "Las botas contaban como un objeto más: la web (Lolalytics) las incluye entre los principales y la app recomendaba un «4.º objeto» cuando solo llevabas dos objetos completos. Ahora los huecos se numeran contando solo objetos completos (3.º, 4.º, 5.º cuando las botas van entre los principales), también en el conjunto que se envía al cliente y en la guía de juego."),
        ("mejora", "Todo sale de datos oficiales de Riot y de comparar a ambos campeones; no es una guía escrita a mano de cada pareja, y la app lo indica."),
    ]},
    {"v": "1.17.1", "fecha": "9 de noviembre de 2026", "titulo": "Botas que faltaban en algunas builds", "items": [
        ("arreglo", "En algunos campeones (sobre todo de jungla, como Lee Sin) la build recomendada no mostraba botas porque Lolalytics no las incluye entre sus objetos. Ahora se muestran las más usadas de op.gg, indicando de dónde salen."),
    ]},
    {"v": "1.17.0", "fecha": "8 de noviembre de 2026", "titulo": "Análisis de ARAM con los 10 jugadores", "items": [
        ("nuevo", "El análisis de ARAM y Mayhem ya no te compara con un «rival de línea»: tu campeón sale en grande y se ven los 10 jugadores."),
        ("nuevo", "Premios de la partida: más daño, más aguante, mejor KDA, más curación, más control y más asesinatos."),
        ("nuevo", "Clasificación de los 10 con filtros: ordena por daño, KDA, asesinatos, muertes, asistencias, daño recibido, mitigado, curación, control u oro, y mira los 10, tu equipo o el rival. Tu fila va resaltada y más grande."),
        ("mejora", "En ARAM se quitan la comparación 1 contra 1 y los gráficos de línea; queda la ventaja de oro de los equipos."),
    ]},
    {"v": "1.16.2", "fecha": "8 de noviembre de 2026", "titulo": "Análisis de ARAM pensado para ARAM", "items": [
        ("arreglo", "El análisis de una partida de ARAM / Mayhem ya no habla de muertes tempranas en línea, farmeo ni objetivos de rankeds."),
        ("nuevo", "«Lo más interesante de la partida»: tu puesto en daño, cuánto aguantaste, mejor KDA, rachas y multikills (pentakill, cuádruple, triple), curación, tiempo de control, estructuras, remontadas, primera sangre y tus mejoras."),
        ("mejora", "Las tarjetas de resumen cambian súbditos y visión por daño recibido y curación."),
    ]},
    {"v": "1.16.1", "fecha": "8 de noviembre de 2026", "titulo": "Ajustes tras jugar otro ARAM", "items": [
        ("arreglo", "Las mejoras sugeridas por op.gg salían todas como texto sin icono ni categoría: el catálogo guardado era de una versión anterior y ahora se refresca solo."),
        ("mejora", "En la selección de ARAM, la build de tu campeón sale antes que la lista del banquillo."),
        ("mejora", "Comprobado: al terminar la partida la ventana pasó sola al Análisis con las mejoras de los 10 jugadores."),
    ]},
    {"v": "1.16.0", "fecha": "8 de noviembre de 2026", "titulo": "Builds de ARAM y Mayhem, y análisis al terminar", "items": [
        ("nuevo", "Build sugerida para ARAM y ARAM: Mayhem (objetos iniciales, botas, 5 builds de 3 objetos y orden de habilidades), de op.gg. Sale en la selección con tu campeón y en Partida > Plan durante la partida."),
        ("nuevo", "En Mayhem, las mejoras que sugiere op.gg para tu campeón, agrupadas por categoría (Prismática, Oro, Plata) y con sus iconos, sin porcentajes."),
        ("nuevo", "Al terminar la partida la ventana pasa sola al Análisis de esa partida (con las mejoras de los 10 jugadores)."),
    ]},
    {"v": "1.15.2", "fecha": "8 de noviembre de 2026", "titulo": "Ajustes tras probar Mayhem", "items": [
        ("arreglo", "Al empezar una partida, la ventana enseña el plan y no el análisis de la anterior."),
        ("arreglo", "Los iconos de mejoras aparecen solos en cuanto se descargan (antes salían como letras hasta repintar)."),
        ("mejora", "Comprobado con una partida real: la API en vivo de Riot no incluye las mejoras de Mayhem, así que se ven al terminar la partida."),
    ]},
    {"v": "1.15.1", "fecha": "8 de noviembre de 2026", "titulo": "Preparado para probar Mayhem", "items": [
        ("mejora", "En una partida de Mayhem LOL-E consulta la API en vivo cada 20 s y guarda hasta 6 muestras completas (cache/live_samples) para ver qué datos de mejoras trae."),
        ("mejora", "Si la API trae mejoras, se muestran por su nombre y categoría en Partida > Plan."),
    ]},
    {"v": "1.15.0", "fecha": "8 de noviembre de 2026", "titulo": "ARAM: Mayhem y sus mejoras", "items": [
        ("nuevo", "En ARAM: Mayhem, la pestaña Partida > Plan enseña las mejoras que más has elegido con tu campeón (con icono, nombre y categoría)."),
        ("nuevo", "En el Análisis de una partida de Mayhem, «Mejoras elegidas» muestra las de los 10 jugadores. Sin líneas: el rival de comparación es el que más daño hizo."),
        ("nuevo", "Durante la partida LOL-E consulta la API de partida en vivo de Riot para ver si trae tus mejoras y guarda lo que encuentre, para poder aprovecharlo."),
        ("mejora", "Riot no permite que las aplicaciones muestren porcentajes de victoria de mejoras, así que LOL-E no los enseña ni inventa una «mejor mejora»."),
    ]},
    {"v": "1.14.1", "fecha": "8 de noviembre de 2026", "titulo": "ARAM mostraba la build del campeón anterior", "items": [
        ("arreglo", "En ARAM (y Arena y otros modos sin línea) la pestaña Partida enseñaba el plan y la build de la partida anterior (por ejemplo Urgot teniendo Lee Sin). Ahora muestra tu campeón actual y avisa de que en ese modo no hay plan de línea."),
        ("arreglo", "Al empezar una selección nueva sin campeón marcado se descarta el plan de la partida anterior."),
    ]},
    {"v": "1.14.0", "fecha": "8 de noviembre de 2026", "titulo": "Draft de 5 completo", "items": [
        ("nuevo", "Tarjeta «Draft de 5» en Clasificatorias de 5 y Clash: la tira de bans y picks (verde tu equipo, rojo el rival), de quién es el turno y cuántas acciones faltan para el tuyo."),
        ("nuevo", "Bans dirigidos: por cada rival que aún no ha elegido, los campeones que más puede jugar, con puntaje (maestría, veces jugado y % de victorias) a la vista."),
        ("nuevo", "Línea probable de cada rival (los rivales no la traen) y, con ella, tu rival directo: ya se usa para el enfrentamiento y la build."),
        ("nuevo", "Rango medio de cada equipo, diferencia entre jugadores y cuentas sin rango; los perfiles rivales se leen primero y más rápido."),
        ("mejora", "Bloque de rango «Clasificatorias de 5» en el Asesor cuando tienes rango en esa cola."),
    ]},
    {"v": "1.13.3", "fecha": "8 de noviembre de 2026", "titulo": "Perfil completo de cada jugador", "items": [
        ("nuevo", "En «Tu equipo» y «Equipo rival», cada jugador tiene «Perfil completo»: sus rangos (Solo/Dúo, Flexible y Clasificatorias de 5), máximo de la temporada y de la anterior, últimas partidas con campeón y resultado, rendimiento (KDA, súbditos, daño y visión por minuto, duración), campeones más jugados, mayor maestría, líneas y señales (rachas, inactividad, cuenta secundaria)."),
        ("arreglo", "La vista «Lista» de recomendaciones podía fallar y quedarse vacía con ciertas escalas de pantalla. Corregido."),
    ]},
    {"v": "1.13.2", "fecha": "8 de noviembre de 2026", "titulo": "Clasificatorias de 5: tu rango y el de los rivales", "items": [
        ("nuevo", "En Clasificatorias de 5 se usa el rango de esa cola (tiene su propia escalera), tanto el tuyo como el de tus aliados y rivales."),
        ("nuevo", "Los PL de cada partida de Clasificatorias de 5 también se calculan."),
        ("mejora", "Un jugador sin rango y con casi ningún historial reciente se marca como «Sin rango ni historial» (cuentas nuevas o poco fiables)."),
    ]},
    {"v": "1.13.1", "fecha": "8 de noviembre de 2026", "titulo": "Clasificatorias de 5 (grupos de 5)", "items": [
        ("arreglo", "La cola «Clasificatorias de 5» se trataba como un modo desconocido y no daba recomendaciones, roles ni bans. Ahora funciona como la Grieta."),
        ("nuevo", "En esa cola el cliente enseña los nombres del equipo rival: LOL-E muestra de cada rival su rango, su forma reciente, los campeones que más juega y su maestría con el que elige."),
        ("arreglo", "Los bans de esa cola (que el cliente da de otra forma) ya se ven."),
    ]},
    {"v": "1.13.0", "fecha": "7 de noviembre de 2026", "titulo": "Novedades dentro de la aplicación", "items": [
        ("nuevo", "Esta ventana: al abrir una versión nueva verás qué ha cambiado. Puedes cerrarla y volver a consultarla en Ajustes → «Ver novedades»."),
    ]},
    {"v": "1.12.2", "fecha": "7 de noviembre de 2026", "titulo": "PL por partida y arreglos de la selección", "items": [
        ("nuevo", "PL ganados o perdidos en cada partida clasificatoria (Solo/Dúo y Flexible), con el rango actual y los ascensos o descensos."),
        ("arreglo", "El análisis de la partida recién jugada ya no muestra la anterior: LOL-E espera a que el cliente la liste."),
        ("arreglo", "En la selección de campeón, el panel de build recuerda la vista elegida (Más usada, Variantes o Situaciones)."),
    ]},
    {"v": "1.12.1", "fecha": "6 de noviembre de 2026", "titulo": "Hora en el historial", "items": [
        ("mejora", "Cada partida del Historial muestra su hora de inicio, para saber cuál fue antes y cuál después."),
    ]},
    {"v": "1.12.0", "fecha": "6 de noviembre de 2026", "titulo": "Retratos y nombres más claros", "items": [
        ("arreglo", "Los retratos de campeón ya no salen descentrados ni cortados en ninguna pantalla."),
        ("mejora", "«Núcleo» pasa a «Principales»; los huecos siguientes son «4.º, 5.º y 6.º objeto»."),
        ("mejora", "La ventana recuerda dónde estaba y se abre en el mismo monitor."),
        ("mejora", "Un solo nombre para limpiar filtros: «Restablecer filtros»."),
    ]},
]


def unseen(conf):
    return conf.get("notes_seen") != NOTES[0]["v"]


class NotesWindow:
    """Ventana de novedades. `ui` es la interfaz principal (para fuentes, colores y posición)."""

    def __init__(self, ui, on_close=None):
        self.ui, self.on_close = ui, on_close
        k = ui.kit
        w = ctk.CTkToplevel(ui.root)
        self.w = w
        w.title("LOL-E · Novedades")
        w.configure(fg_color=PAL["bg"])
        w.resizable(False, True)
        sc = ui.win_scale()
        W, H = 460, 560
        try:  # sobre la ventana principal, en su mismo monitor
            x = ui.root.winfo_rootx() + max(0, (ui.root.winfo_width() - int(W * sc)) // 2)
            y = ui.root.winfo_rooty() + 60
            w.geometry(f"{W}x{H}+{x}+{y}")   # CustomTkinter ya aplica la escala al tamaño (multiplicarlo otra vez sacaba los botones de la pantalla)
        except Exception:
            w.geometry(f"{W}x{H}")
        w.transient(ui.root)
        w.protocol("WM_DELETE_WINDOW", self.close)
        ctk.CTkLabel(w, text="Novedades", font=k.font(20, True, True), text_color=PAL["fg"], anchor="w").pack(fill="x", padx=20, pady=(18, 0))
        ctk.CTkLabel(w, text=f"Estás en la versión {NOTES[0]['v']}", font=k.font(11), text_color=PAL["dim"], anchor="w").pack(fill="x", padx=20, pady=(0, 8))
        body = ctk.CTkScrollableFrame(w, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8)
        for i, n in enumerate(NOTES):
            card = ctk.CTkFrame(body, fg_color=PAL["card"], corner_radius=10, border_width=1, border_color=PAL["border"])
            card.pack(fill="x", padx=8, pady=6)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=14, pady=(12, 2))
            ctk.CTkLabel(head, text=f"Versión {n['v']}", font=k.font(14, True), text_color=k.acc if i == 0 else PAL["fg"]).pack(side="left")
            ctk.CTkLabel(head, text=n["fecha"], font=k.font(10), text_color=PAL["dim"]).pack(side="right")
            ctk.CTkLabel(card, text=n["titulo"], font=k.font(12, True), text_color=PAL["fg"], anchor="w", justify="left",
                         wraplength=380).pack(fill="x", padx=14, pady=(0, 6))
            for tipo, texto in n["items"]:
                label, color = TIPOS[tipo]
                row = ctk.CTkFrame(card, fg_color="transparent")
                row.pack(fill="x", padx=14, pady=3)
                ctk.CTkLabel(row, text=label, width=70, font=k.font(9, True), text_color=PAL[color], anchor="w").pack(side="left", anchor="n", pady=(2, 0))
                ctk.CTkLabel(row, text=texto, font=k.font(11), text_color=PAL["fg"], anchor="w", justify="left",
                             wraplength=300).pack(side="left", fill="x", expand=True)
            ctk.CTkFrame(card, height=8, fg_color="transparent").pack()
        b = ctk.CTkButton(w, text="Entendido", font=k.font(12, True), fg_color=k.acc, text_color=PAL["bg"], hover_color=k.acc, command=self.close)
        b.pack(fill="x", padx=20, pady=14)
        try:
            w.after(150, w.lift)
        except Exception:
            pass

    def close(self):
        try:
            self.w.destroy()
        except Exception:
            pass
        if self.on_close:
            self.on_close()

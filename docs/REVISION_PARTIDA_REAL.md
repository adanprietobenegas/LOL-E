# Revisión de una partida real (guion para aprovecharla)

Sirve para cualquier versión; los puntos marcados «1.40.0» son lo nuevo de esa versión y no se habían visto en una partida real.
Reglas: durante la partida **solo lectura** (vigía) y nada en la pantalla principal del usuario.

## Antes de que empiece la cola
1. Comprobar que corre la versión que toca (número junto al nombre de la ventana, o `python herramientas/informe_partida.py --version 1.40.0` tras el arranque).
2. `tasklist | grep -c "League of Legends.exe"` debe dar 0 antes de abrir nada con ventana; con partida en curso, nada de capturas ni de `comprobar_todo`.
3. Lanzar el vigía: `python -u herramientas/vigia.py` con la herramienta Monitor (caduca a los 30 min: relanzar con la fase en curso).

## Durante (lo que se ve en las fotos del vigía, `%TEMP%\lole-vigia\`)
**Cola y selección**
- La selección se pinta en menos de 2,5 s (línea «Selección pintada» del diagnóstico). 
- Tu turno: la tarjeta «Te toca elegir» cabe sin desplazarse; el temporizador y la banda coinciden.
- 1.40.0 · Aviso «Ojo:» si el campeón marcado pierde contra algún rival posible de tu línea (con % y partidas); el color gris si es ruido.
- 1.40.0 · Bajo el campeón recomendado: «+N sobre la 2.ª», «empate técnico…» o «N por debajo de la mejor». ¿Cuadra con la lista de abajo?
- 1.40.0 · Si tienes activo el sonido «Te quedas sin tiempo»: suena a 5 s del final de tu turno, una sola vez.
- Bans: las sugerencias del parche no se las come una «1 derrota de 2».
- Runas, hechizos y objetos: se envían al cliente sin tocar otras páginas de runas (el vigía lista las páginas).

**En partida (pestaña En vivo; foto cada ~7 min)**
- 1.40.0 · Los primeros 2:30: «Empieza con tu objeto de salida…» y NO suena «puedes comprar» por eso.
- 1.40.0 · El estado «▲ Vais por delante / = Igualada / ▼ Vais por detrás» ¿coincide con tu sensación? Anotar minuto, bajas, oro y torres cuando discrepe.
- 1.40.0 · Apoyo: la tira de duelo enseña Visión y Asistencias (no Nivel y Súbditos).
- Sonidos (Ajustes › «Sonido de los avisos de la partida»): Barón, Dragón, Larvas, Heraldo, objeto completado y puedes comprar. ¿Sonó a su hora cada uno? Con uno desactivado, ¿calla?
- La «ventana para presionar» y el consejo de objeto contra el daño rival: ¿tienen sentido en ese minuto?
- El reloj y los temporizadores de objetivos coinciden con el reloj del juego (larvas, Heraldo, dragón, Barón).

**Fin de partida**
- 1.40.0 · El resumen sale casi al instante (sin pantalla en blanco). Mirar la foto de los 3 s y la de los 30 s.
- 1.40.0 · Victoria: titular «PARA PULIR»; derrota: «A MEJORAR». «Remontada» solo si ganaste.
- La variación de PL aparece a los pocos segundos y coincide con la del cliente.
- El objetivo de la semana dice cuántas veces moriste antes del 15.

## Después (en cuanto acabe, sin abrir ventanas)
```powershell
python herramientas/informe_partida.py --version 1.40.0
```
Imprime BIEN / OJO / ---- por punto: versión, tiempo de pintado de la selección, cruces, avisos sonoros (con minuto), eventos lentos de la ventana (>0,4 s), resumen lento (>0,5 s), análisis, PL y errores.
Si sale «OJO» en un evento lento, ese es el repintado que pesa: ahí empieza la optimización del resumen (ver CONTINUAR, tercera tanda).

## Qué contar al usuario al acabar
Qué funcionó, qué falló y **qué no se pudo comprobar** (p. ej. si la ventana estaba minimizada en el vigía). Nada de PL, rango ni nombres en el repositorio.

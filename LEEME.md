# El margen de la derrota: experimento en oTree

Mendieta, Morocho y Silva. Universidad de Cuenca.

Este proyecto programa la sesión descrita en la propuesta, sección 3.5, en el orden en que la viven los participantes. Las pantallas tienen el diseño del anexo: barra negra con el cubículo y la etapa, tarjeta con borde, letra Archivo, opciones en recuadros y cronómetro grande.

## 1. El investigador controla el avance

Las pantallas de espera **no avanzan solas**. Cuando un participante termina una etapa, ve «Por favor, espere» y se queda ahí hasta que el investigador da la orden:

1. Abra la sesión en el panel de oTree y entre a la pestaña **Monitor**. La columna **PageName** muestra en qué pantalla está cada participante.
2. Cuando todos estén en una pantalla que empieza con **Espera** (por ejemplo `EsperaInicio`, `EsperaR1`, `EsperaTorneoInicio`), pulse **Advance slowest participants**, abajo a la derecha.
3. Todos pasan juntos a la siguiente pantalla. En las rondas de sumas, el cronómetro empieza a la vez para todos.

Si pulsa el botón cuando alguien todavía no termina, solo avanza a quien va más atrasado. Úselo así únicamente si un participante quedó detenido por un problema técnico.

Esperas que controla el investigador:

| Pantalla de espera | Qué viene después |
|---|---|
| `EsperaInicio` | Instrucciones de la ronda 1 |
| `EsperaR1` | Ronda 1 (sumas) |
| `EsperaPostR1` | Elección inicial y lotería |
| `EsperaTorneo` | Instrucciones del torneo |
| `EsperaTorneoInicio` | Torneo (sumas) |
| `EsperaResultados` | Resultado del torneo (el programa sortea los rivales y asigna T0 o T1) |
| `EsperaR3` | Ronda 3 (sumas) |
| `EsperaPago` | Pago (el programa calcula los pagos) |

## 2. Contenido

| Archivo | Qué es |
|---|---|
| `settings.py` | Configuraciones de sesión, pagos, idioma y sala del laboratorio |
| `margen/__init__.py` | Lógica: emparejamiento, asignación por bloques, pagos y exportación |
| `margen/*.html` | Pantallas de los participantes |
| `_static/global/margen.css` | Diseño de las pantallas (colores, letra, recuadros, cronómetro) |
| `margen/piloto.csv` | Puntajes del piloto (columnas `r1` y `torneo`). **Por ahora son simulados** |
| `_rooms/laboratorio.txt` | Etiquetas de los 26 cubículos (`1` a `26`) |

## 3. Configuraciones de sesión

| Nombre | Para qué sirve |
|---|---|
| `margen_principal` | Estudio principal. Rondas de 3 minutos. El rival se sortea de `piloto.csv` |
| `margen_piloto` | Sesiones piloto. El rival se sortea entre los demás participantes de la misma sesión |
| `margen_demo` | Demostración con 4 participantes, rondas de 1 minuto y sumas con números del 10 al 30 |

Parámetros en `settings.py`: `ventana = 2`, `min_rivales = 5`, `corte_estrecha = 2`, `participation_fee = 3`, `pago_pieza = 0.50`, `pago_torneo = 1.00`, `pago_creencia = 1.00`.

## 4. Probar la demostración

1. Abra el enlace del experimento y elija **Demostración (rondas de 1 minuto)**.
2. Abra los enlaces P1 a P4 en pestañas distintas, o use **Split-screen view**.
3. En otra pestaña, abra **Monitor** de esa sesión.
4. Cuando los cuatro participantes estén en «Por favor, espere», pulse **Advance slowest participants**.

## 5. Publicarlo en internet (Render, gratis)

1. Suba **el contenido** de la carpeta `margen_derrota` a un repositorio de GitHub (**Add file → Upload files**).
2. En Render cree un **Web Service** con ese repositorio: Build Command `pip install -r requirements.txt`, Start Command `otree prodserver1of2`, plan **Free**, y las variables `PYTHON_VERSION=3.12.8`, `OTREE_PRODUCTION=1`, `OTREE_AUTH_LEVEL=DEMO` y `OTREE_ADMIN_PASSWORD`.
3. Cada vez que cambie archivos en GitHub, Render se actualiza solo en unos minutos.

El plan gratuito se duerme tras 15 minutos sin uso y borra los datos al dormirse. Sirve para revisar y presentar el prototipo, no para sesiones reales.

## 6. Sesiones reales en el laboratorio

En la computadora del investigador:

```
pip install otree
cd margen_derrota
set OTREE_PRODUCTION=1
set OTREE_ADMIN_PASSWORD=unaclave
otree prodserver 8000
```

1. Con `ipconfig` obtenga la dirección IPv4, por ejemplo `192.168.1.20`.
2. En `http://localhost:8000` vaya a **Rooms → Laboratorio de computación** y cree una sesión `margen_principal` con el número de asistentes.
3. Cada cubículo abre `http://192.168.1.20:8000/room/laboratorio?participant_label=7` (con su número).
4. Conduzca la sesión desde **Monitor**, como se explica en la sección 1.
5. La pestaña **Report** muestra la asignación por bloques, los resultados y el total en efectivo a entregar.
6. Al terminar, en **Data** descargue `margen (custom export)`: una fila por participante con la variable `volver_a_competir`.

## 7. Del piloto al estudio principal

1. Corra las sesiones piloto con `margen_piloto`.
2. Arme `piloto.csv` con dos columnas: `r1` (variable `s1`) y `torneo` (variable `s2`).
3. Reemplace `margen/piloto.csv` y revise en **Report** cuántos puntajes tienen menos de 5 rivales.

## 8. Variables principales de la exportación

| Variable | Significado |
|---|---|
| `s1`, `s2`, `s3` | Sumas correctas en la ronda 1, el torneo y la ronda 3 |
| `eleccion_inicial` | `pieza` o `torneo` |
| `loteria` | Lotería elegida, de 1 (más segura) a 6 (más riesgosa) |
| `rival_torneo`, `margen` | Puntaje del rival y margen (rival menos propio) |
| `tipo` | `gana`, `empate`, `estrecha` o `amplia` |
| `bloque`, `tratamiento` | Bloque de aleatorización y condición (0 = T0, 1 = T1) |
| `volver_a_competir` | 1 si eligió torneo en la ronda 3 (variable dependiente) |
| `creencia`, `cuartil_real` | Cuartil que cree y cuartil real |
| `atrib_habilidad`, `atrib_suerte` | Atribución del resultado, de 1 a 5 |
| `margen_recordado`, `margen_recordado_num` | Verificación de la manipulación |
| `errores_comprension` | Respuestas incorrectas en las preguntas de comprensión |

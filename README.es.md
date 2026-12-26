# CloseCallData

Repositorio: `closecalldata`.

Una base de datos relacional de las condiciones de los torneos ATP (altitud, clima, bola, velocidad estimada de la pista, carga de partidos de los jugadores) cruzada con los resultados, para estudiar cómo rinden los jugadores en distintas condiciones.

Es un análisis descriptivo, no un proyecto de pronósticos ni de apuestas. Empieza por los Grand Slams, los Masters 1000 y las ATP Finals, solo jugadores activos, y está hecho en Python y SQL como proyecto de aprendizaje.

[English version](README.md)

## Qué es

Una base de datos de las **condiciones de cada torneo ATP** (altitud, clima, bola, velocidad estimada de la pista, carga de partidos y de viaje de los jugadores) cruzada con los resultados de los partidos, para analizar:

- cómo son las condiciones de cada torneo y cómo han cambiado año a año;
- cómo rinde cada jugador por encima o por debajo de lo esperado según las condiciones;
- cómo llega cada jugador a un torneo (forma reciente en la superficie).

## Estado

Actualizado el 26/12/2026.

- **Base de datos:** 71.561 partidos individuales del cuadro principal de la ATP, 2000-2026 (archivos de TML descargados el 26/12/2026). Incluye todos los torneos del circuito dentro del alcance, no solo los 14 más grandes.
- **Actualización semanal:** un solo comando, `python src/run_weekly.py`, descarga los datos, los limpia, recalcula el Elo, pasa las comprobaciones y sustituye la base de datos. Las tablas de análisis y los gráficos todavía se actualizan ejecutando los notebooks a mano.
- **Tabla de ediciones:** una fila por torneo y año (1.734 ediciones), dividida en tres fases que indican cuándo entra cada una en el análisis: fase 1, Grand Slams, Masters 1000 y ATP Finals (369); fase 2, ATP 500 (304); fase 3, ATP 250 (1.061).
- **Análisis:** la ventaja al saque y la altitud cubren los 14 torneos indicados en Alcance, y el clima, los 12 que se juegan al aire libre. Los aces y los puntos ganados al saque por encima de lo esperado cubren ya todo el circuito desde 2015 (69 torneos con al menos 100 partidos), con sedes, altitud y clima también de los ATP 500 (fase 2) y ATP 250 (fase 3) (`src/tour_aces.py`, `src/conditions.py`).
- **Velocidad de pista:** valores de terceros de courtspeed.com, marcados como "Educational use only" (solo uso educativo). La tabla es privada y no se publica aquí.
- **Web:** un proyecto aparte que solo funciona en un ordenador local. No está publicada. El permiso de TML cubre solo X y GitHub, así que una web pública necesita antes su confirmación.

## Alcance

- Solo ATP masculino, individuales, cuadro principal.
- Quedan fuera: Challenger, Futures / ITF, clasificación (qualifying), WTA, dobles, Davis Cup, competiciones por equipos (United Cup, Laver Cup, ATP Cup), las Next Gen Finals y los Juegos Olímpicos.
- La base de datos conserva todos los partidos individuales del cuadro principal del circuito ATP (hacen falta para calcular el Elo). El análisis y las publicaciones empiezan por los 4 Grand Slams, los 9 Masters 1000 y las ATP Finals (14 torneos).
- Solo jugadores activos en lo que se publica (al menos un partido de cuadro principal en las últimas 52 semanas).
- Partidos desde 2000 (para calcular el rendimiento esperado con Elo); condiciones y perfiles desde 2015.

## Cómo se analiza

1. **Ficha de torneo:** altitud, clima por edición, bola y cuánto favorece el torneo al saque.
2. **Perfil de jugador por condiciones:** rendimiento sobre lo esperado agrupado por rasgos (pista rápida o lenta, altitud, calor o frío).
3. **Forma reciente:** resultados frente a lo esperado en los últimos partidos de la superficie.

Los resultados se pueden agrupar por torneo, condiciones de pista, temporada, superficie o jugador.

**Reglas estadísticas:** mínimo de partidos por grupo, intervalos de confianza junto a cada cifra, cuidado con las comparaciones múltiples y lenguaje de perfiles, no de causas. "No hay evidencia suficiente" es un resultado válido.

## Métodos (resumen)

**Ratings Elo.** Se calculan con los resultados del cuadro principal del circuito ATP desde 2000. Son ratings propios de este proyecto, no el ranking oficial de la ATP, y no son pronósticos.

- Cada jugador tiene un rating general más un ajuste por superficie (tierra, dura, hierba, moqueta). El resultado esperado de un partido usa la suma de ambos, y los dos se actualizan después de cada partido.
- Rating inicial 1450; K = 40 en los 30 primeros partidos de un jugador y 20 después; los ajustes por superficie usan un paso menor. Después, las probabilidades se calibran con una sola pendiente ajustada en los años anteriores.
- La evaluación usa una separación temporal: los parámetros se eligieron con 2005-2018 y se comprobaron con 2019-2026, con log loss, puntuación de Brier y tablas de calibración. Las variantes que no mejoraron (pesos por nivel de torneo, efectos de inactividad, un tope a las sorpresas, otras constantes de escala) no se adoptaron.
- Límites: en los datos solo hay partidos del cuadro principal ATP, así que no se reflejan los resultados de Challenger, clasificación, Davis Cup ni Juegos Olímpicos; un jugador que llega desde los Challengers entra sin historial.

**Ranking Elo.** La primera instantánea tiene fecha 15/11/2026 y la etiqueta "tras las ATP Finals 2026". Un jugador aparece si tiene al menos 15 partidos en total, al menos 15 en las últimas 52 semanas y su último torneo fue como mucho 182 días antes de esa fecha. El rango de posición de cada jugador sale de 100 variantes del modelo (percentiles 5 a 95); es una dispersión entre variantes, no un intervalo de confianza. Los ratings Elo son nuestros, no el ranking oficial de la ATP, y no son un pronóstico.

**Ventaja al saque por torneo.** Para cada juego de servicio se estima cuántos puntos de saque debería ganar el sacador según cómo rinden ese sacador y ese restador en otros torneos de la misma superficie y cubierta (a menos de un año del partido, sin usar nunca el torneo que se mide). El valor de un torneo es cuánto superan o no alcanzan los sacadores esa expectativa, en puntos porcentuales de puntos de saque, con un intervalo por bootstrap sobre los partidos.

- Describe cuánto favorece un torneo al saque respecto al resto del circuito. No es velocidad de pista por sí sola: la superficie, la altitud, el calor, la bola y la cubierta influyen en la cifra, y los datos no pueden separarlos.
- Los intervalos tratan los partidos como independientes, así que la incertidumbre real es mayor que la mostrada.

**Forma reciente.** Se probó como predictor sobre el Elo ajustado por superficie y no aportó nada fuera de muestra, así que no se usa para predecir. Aun así puede mostrarse como vista descriptiva con una etiqueta de evidencia.

## Datos y licencias

| Dato | Fuente | Licencia / condiciones |
| --- | --- | --- |
| Partidos y jugadores | [Base de datos de TennisMyLife (TML)](https://stats.tennismylife.org/tennis-match-database) | Solo uso no comercial; el uso comercial requiere permiso previo y por escrito de TML. TML confirmó por correo (2026-10-27) que se pueden publicar estadísticas agregadas, gráficos y tablas en X y GitHub si el proyecto sigue siendo no comercial, no se redistribuyen los CSV originales ni los registros de partidos individuales, y se acredita a TML. |
| Clima histórico y altitud (valores de modelo en las coordenadas de cada sede) | [Open-Meteo](https://open-meteo.com) | API gratuita solo para uso no comercial; atribución obligatoria |
| Velocidad de pista | [courtspeed.com](https://courtspeed.com/) | Marcada como "Educational use only" (solo uso educativo); se mantiene privada y no se redistribuye |
| Sedes y sus coordenadas, cubierta o exterior, notas (bolas, previsto) | Anotado a mano, cada dato con su fuente y fecha de consulta | Propio |

Todo lo calculado con los datos de partidos (Elo, ventaja al saque, perfiles) se trata como no comercial. Solo se publican estadísticas agregadas. Los archivos en bruto, la base de datos y los registros de partidos individuales no se publican.

Atribuciones:

- Fuente de datos: TennisMyLife — https://stats.tennismylife.org. TennisMyLife describe su base de datos como basada en el trabajo de Jeff Sackmann / Tennis Abstract (CC BY-NC-SA 4.0).
- Datos meteorológicos de [Open-Meteo.com](https://open-meteo.com).
- Algunas coordenadas de sedes © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL).

Este proyecto no está afiliado a la ATP, a la ITF ni a ningún torneo.

## Estructura

```
closecalldata/
├── data/
│   ├── raw/          # archivos descargados, sin tocar (no se publican)
│   ├── own/          # tablas propias: torneos y sedes (con fuente y fecha)
│   └── db/           # base de datos SQLite (no se publica)
├── notebooks/        # análisis SQL, Elo, forma y gráficos
├── charts/           # gráficos agregados, se añaden tras revisarlos
├── docs/             # guía de datos (PDF, en inglés)
├── src/              # proceso semanal: python src/run_weekly.py
└── README.md
```

## Modelo de datos (resumen)

Construidas hasta ahora: `matches`, `tournaments`, `players`, `editions` (una fila por torneo y año), `elo_long` y tablas agregadas derivadas: `serve_advantage_by_year`, `serve_advantage_pooled`, `elo_ranking_snapshots` y `player_season_cards`. Condiciones de los mismos 14 torneos: `event_venues` (con altitud), `edition_weather` (torneos al aire libre) y `court_pace` (privada). La [guía de datos](docs/CloseCallData-data-guide.pdf) describe todas las tablas.

Previstas: `rankings`, `ball_notes`.

Cada tabla incluye las columnas `source` y `licence`, y las tablas propias se mantienen separadas de los datos de terceros.

## Hoja de ruta

1. Preparación: repositorio, entorno y descarga de datos. *(hecho)*
2. Partidos y rendimiento esperado (Elo) en SQLite. *(hecho)*
3. Sedes, altitud, clima y ventaja al saque de los 14 torneos. *(hecho; faltan las bolas)*
4. Perfiles por condiciones y forma reciente.
5. Web. *(solo versión local, en un proyecto aparte; no publicada)*
6. Ampliar las condiciones y el análisis a los ATP 500 (fase 2) y después a los ATP 250 (fase 3). *(sedes, altitud, clima y análisis del saque hechos; velocidad de pista y bolas pendientes)*

## Licencia del código

Por decidir (por ejemplo MIT). En este repositorio no se publican datos de partidos en bruto.

## Autor

[hugomateos1](https://github.com/hugomateos1)
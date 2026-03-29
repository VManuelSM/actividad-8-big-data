# Actividad 7 - Agregacion Temporal con Hadoop Streaming

Implementacion de la **Aplicacion 2: agregacion temporal por ventanas con particionamiento**
usando el dataset oficial **Yellow Taxi Trip Records - febrero 2026**.

La solucion reutiliza el patron de la Actividad 4:

- cluster Hadoop en Docker;
- HDFS para ingesta y salidas;
- YARN para ejecucion de jobs;
- Hadoop Streaming con mappers/reducers en Python;
- pruebas locales con `sort`.

## Objetivo

Procesar el archivo `Dataset inicial/yellow_tripdata_2026-02.parquet` y generar agregados batch:

- `hourly`: viajes e ingresos por hora;
- `daily`: viajes e ingresos por dia;
- `hourly_by_zone`: volumen e ingresos por hora y `PULocationID`.

## Flujo

1. Preparar el dataset oficial desde `parquet` hacia `TSV`.
2. Validar la logica localmente.
3. Levantar el cluster Hadoop con Docker.
4. Subir el `TSV` a HDFS.
5. Ejecutar 3 jobs de Hadoop Streaming sobre el mismo input.
6. Consultar resultados en HDFS.

## Estructura

- `Dataset inicial/`: archivo descargado de TLC.
- `scripts/prepare_tlc_dataset.py`: convierte `parquet` a `TSV` y deriva columnas temporales.
- `scripts/prepare_dataset.sh`: wrapper para generar dataset piloto o completo.
- `mapreduce/mapper_tlc_window.py`: emite claves y metricas para agregacion temporal.
- `mapreduce/reducer_tlc_window.py`: consolida metricas por clave.
- `run_local_smoke.sh`: ejecuta los 3 agregados localmente.
- `run_hadoop_streaming.sh`: ejecuta los 3 jobs en Hadoop.
- `docker-compose.yml`: cluster Hadoop multi-contenedor.
- `data/tlc_yellow_sample.tsv`: muestra minima para validar logica sin depender de `pyarrow`.

## Preparacion del dataset

El origen oficial esta en `parquet`, pero el flujo de la actividad se mantiene en
Hadoop Streaming con entrada tabular. Por eso se genera un `TSV` intermedio con estas columnas:

- `tpep_pickup_datetime`
- `tpep_dropoff_datetime`
- `pickup_date`
- `pickup_hour`
- `PULocationID`
- `DOLocationID`
- `payment_type`
- `passenger_count`
- `trip_distance`
- `fare_amount`
- `tip_amount`
- `total_amount`
- `trip_duration_minutes`

### Opcion 1: piloto tecnico

```bash
./scripts/prepare_dataset.sh pilot
```

Salida por defecto:

- `data/yellow_taxi_2026_02_pilot.tsv`

### Opcion 2: mes completo

```bash
./scripts/prepare_dataset.sh full
```

Salida por defecto:

- `data/yellow_taxi_2026_02_full.tsv`

### Dependencia para preparacion

La preparacion requiere `pyarrow==16.1.0`.

Por default, el wrapper filtra el dataset al rango exacto `2026-02-01` a `2026-02-28`
para evitar filas de borde fuera del mes.

El wrapper intenta:

1. usar `python3` local si ya tiene `pyarrow`;
2. si no existe, usar Docker con `python:3.11-slim` e instalar `pyarrow` dentro del contenedor.

Si quieres forzar el runtime:

```bash
PREP_RUNTIME=local ./scripts/prepare_dataset.sh pilot
PREP_RUNTIME=docker ./scripts/prepare_dataset.sh pilot
```

## Prueba local

```bash
./run_local_smoke.sh
```

Por defecto usa:

- `data/yellow_taxi_2026_02_pilot.tsv` si ya fue generado;
- en caso contrario `data/tlc_yellow_sample.tsv`.

Archivos generados:

- `output/hourly.tsv`
- `output/daily.tsv`
- `output/hourly_by_zone.tsv`

## Ejecucion en Hadoop

1. Levantar el cluster:

```bash
docker compose up -d
```

2. Instalar Python en los contenedores que lo necesitan para Hadoop Streaming:

```bash
./scripts/install_python_in_cluster.sh
```

3. Ejecutar el pipeline:

```bash
docker exec -it actividad7-hadoop-client bash -lc "cd /workspace && ./run_hadoop_streaming.sh"
```

## Variables configurables

- `LOCAL_INPUT`
- `HDFS_INPUT`
- `HDFS_HOURLY_OUT`
- `HDFS_DAILY_OUT`
- `HDFS_HOURLY_BY_ZONE_OUT`
- `MAPREDUCE_REDUCES`
- `MAPREDUCE_FRAMEWORK`
- `YARN_RM_HOSTNAME`
- `PYTHON_BIN`
- `STREAMING_JAR`
- `PREP_RUNTIME`
- `PILOT_MAX_ROWS`
- `DATE_FROM`
- `DATE_TO`

## Esquema de salida

### `hourly.tsv`

`pickup_date, pickup_hour, trips_total, passengers_total, trip_distance_total, avg_trip_distance, trip_duration_minutes_total, avg_trip_duration_minutes, fare_amount_total, tip_amount_total, total_amount_total`

### `daily.tsv`

`pickup_date, trips_total, passengers_total, trip_distance_total, avg_trip_distance, trip_duration_minutes_total, avg_trip_duration_minutes, fare_amount_total, tip_amount_total, total_amount_total`

### `hourly_by_zone.tsv`

`pickup_date, pickup_hour, PULocationID, trips_total, passengers_total, trip_distance_total, avg_trip_distance, trip_duration_minutes_total, avg_trip_duration_minutes, fare_amount_total, tip_amount_total, total_amount_total`

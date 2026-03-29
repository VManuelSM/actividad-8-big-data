#!/usr/bin/env python3
import argparse
import csv
import datetime
import os
import sys

try:
    import pyarrow.parquet as pq
except ImportError:
    sys.stderr.write(
        "No se pudo importar pyarrow. Instala dependencias con `python3 -m pip install -r requirements-prep.txt`.\n"
    )
    raise


SOURCE_COLUMNS = [
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "passenger_count",
    "trip_distance",
    "fare_amount",
    "tip_amount",
    "total_amount",
]

OUTPUT_FIELDS = [
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "pickup_date",
    "pickup_hour",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "passenger_count",
    "trip_distance",
    "fare_amount",
    "tip_amount",
    "total_amount",
    "trip_duration_minutes",
]


def normalize_datetime(value):
    if value is None:
        return None

    if isinstance(value, datetime.datetime):
        dt_value = value
    else:
        raw = str(value).strip()
        if not raw:
            return None
        raw = raw.replace("Z", "+00:00")
        try:
            dt_value = datetime.datetime.fromisoformat(raw)
        except ValueError:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    dt_value = datetime.datetime.strptime(raw, fmt)
                    break
                except ValueError:
                    dt_value = None
            if dt_value is None:
                return None

    if dt_value.tzinfo is not None:
        dt_value = dt_value.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    return dt_value


def normalize_dimension(value, default_value):
    if value is None:
        return default_value

    text_value = str(value).strip()
    if not text_value:
        return default_value

    try:
        numeric = float(text_value)
        if numeric.is_integer():
            return str(int(numeric))
    except ValueError:
        pass

    return text_value


def as_float(value, default_value=0.0):
    if value is None:
        return default_value

    text_value = str(value).strip()
    if not text_value:
        return default_value

    try:
        return float(text_value)
    except ValueError:
        return default_value


def format_iso(dt_value):
    return dt_value.strftime("%Y-%m-%dT%H:%M:%S")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convierte Yellow Taxi parquet a TSV listo para Hadoop Streaming."
    )
    parser.add_argument("--input", required=True, help="Ruta del archivo parquet de entrada.")
    parser.add_argument("--output", required=True, help="Ruta del TSV de salida.")
    parser.add_argument(
        "--max-rows",
        type=int,
        default=0,
        help="Limite maximo de filas a escribir. 0 significa sin limite.",
    )
    parser.add_argument(
        "--date-from",
        default="",
        help="Filtro opcional de fecha minima pickup en formato YYYY-MM-DD.",
    )
    parser.add_argument(
        "--date-to",
        default="",
        help="Filtro opcional de fecha maxima pickup en formato YYYY-MM-DD.",
    )
    parser.add_argument(
        "--delimiter",
        default="\t",
        help="Delimitador del archivo de salida. Default: tab.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=50000,
        help="Tamano de lote para leer parquet. Default: 50000.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    input_path = args.input
    output_path = args.output
    date_from = args.date_from
    date_to = args.date_to
    max_rows = args.max_rows if args.max_rows and args.max_rows > 0 else 0

    if not os.path.isfile(input_path):
        raise FileNotFoundError("No existe archivo parquet: {0}".format(input_path))

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    parquet_file = pq.ParquetFile(input_path)

    rows_read = 0
    rows_written = 0
    rows_skipped = 0
    rows_filtered_by_date = 0

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=OUTPUT_FIELDS,
            delimiter=args.delimiter,
            lineterminator="\n",
        )
        writer.writeheader()

        for batch in parquet_file.iter_batches(columns=SOURCE_COLUMNS, batch_size=args.batch_size):
            for record in batch.to_pylist():
                rows_read += 1

                pickup_dt = normalize_datetime(record.get("tpep_pickup_datetime"))
                dropoff_dt = normalize_datetime(record.get("tpep_dropoff_datetime"))

                if pickup_dt is None or dropoff_dt is None:
                    rows_skipped += 1
                    continue

                if dropoff_dt < pickup_dt:
                    rows_skipped += 1
                    continue

                pickup_date = pickup_dt.strftime("%Y-%m-%d")
                if date_from and pickup_date < date_from:
                    rows_filtered_by_date += 1
                    continue
                if date_to and pickup_date > date_to:
                    rows_filtered_by_date += 1
                    continue

                duration_minutes = (dropoff_dt - pickup_dt).total_seconds() / 60.0
                if duration_minutes < 0:
                    rows_skipped += 1
                    continue

                output_row = {
                    "tpep_pickup_datetime": format_iso(pickup_dt),
                    "tpep_dropoff_datetime": format_iso(dropoff_dt),
                    "pickup_date": pickup_date,
                    "pickup_hour": pickup_dt.strftime("%H"),
                    "PULocationID": normalize_dimension(record.get("PULocationID"), "unknown"),
                    "DOLocationID": normalize_dimension(record.get("DOLocationID"), "unknown"),
                    "payment_type": normalize_dimension(record.get("payment_type"), "unknown"),
                    "passenger_count": "{0:.2f}".format(as_float(record.get("passenger_count"), 0.0)),
                    "trip_distance": "{0:.4f}".format(as_float(record.get("trip_distance"), 0.0)),
                    "fare_amount": "{0:.2f}".format(as_float(record.get("fare_amount"), 0.0)),
                    "tip_amount": "{0:.2f}".format(as_float(record.get("tip_amount"), 0.0)),
                    "total_amount": "{0:.2f}".format(as_float(record.get("total_amount"), 0.0)),
                    "trip_duration_minutes": "{0:.2f}".format(duration_minutes),
                }

                writer.writerow(output_row)
                rows_written += 1

                if max_rows and rows_written >= max_rows:
                    break

            if max_rows and rows_written >= max_rows:
                break

    sys.stderr.write("Input parquet: {0}\n".format(input_path))
    sys.stderr.write("Output tsv: {0}\n".format(output_path))
    sys.stderr.write("Rows read: {0}\n".format(rows_read))
    sys.stderr.write("Rows written: {0}\n".format(rows_written))
    sys.stderr.write("Rows skipped: {0}\n".format(rows_skipped))
    sys.stderr.write("Rows filtered by date: {0}\n".format(rows_filtered_by_date))


if __name__ == "__main__":
    main()

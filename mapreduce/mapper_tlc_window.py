#!/usr/bin/env python
import csv
import os
import sys

PREPARED_FIELDS = [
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

REQUIRED_FIELDS = set(
    [
        "pickup_date",
        "pickup_hour",
        "PULocationID",
        "passenger_count",
        "trip_distance",
        "fare_amount",
        "tip_amount",
        "total_amount",
        "trip_duration_minutes",
    ]
)


def sanitize(value):
    return (value or "").replace("\t", " ").replace("\n", " ").strip()


def get_delimiter():
    raw = os.getenv("INPUT_DELIMITER", "\t")
    if raw == "\\t":
        return "\t"
    return raw


def normalize_hour(value):
    cleaned = sanitize(value)
    if cleaned.isdigit():
        return cleaned.zfill(2)
    return cleaned


def normalize_dimension(value, default_value):
    cleaned = sanitize(value)
    if not cleaned:
        return default_value

    try:
        numeric = float(cleaned)
        if numeric.is_integer():
            return str(int(numeric))
    except ValueError:
        pass

    return cleaned


def safe_float(value):
    cleaned = sanitize(value)
    if not cleaned:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def build_key(agg_level, row):
    pickup_date = sanitize(row.get("pickup_date", ""))
    pickup_hour = normalize_hour(row.get("pickup_hour", ""))
    pu_location = normalize_dimension(row.get("PULocationID", ""), "unknown")

    if not pickup_date:
        return None

    if agg_level == "daily":
        return pickup_date

    if not pickup_hour:
        return None

    if agg_level == "hourly":
        return "{0}|{1}".format(pickup_date, pickup_hour)

    if agg_level == "hourly_by_zone":
        return "{0}|{1}|{2}".format(pickup_date, pickup_hour, pu_location)

    raise ValueError("AGG_LEVEL invalido: {0}".format(agg_level))


def iter_input_rows(delimiter):
    reader = csv.reader(sys.stdin, delimiter=delimiter)

    try:
        first_row = next(reader)
    except StopIteration:
        return

    cleaned_first = [sanitize(value) for value in first_row]
    has_header = REQUIRED_FIELDS.issubset(set(cleaned_first))

    if has_header:
        fieldnames = cleaned_first
    else:
        fieldnames = PREPARED_FIELDS
        if len(first_row) != len(fieldnames):
            raise ValueError(
                "Primera fila invalida para split sin cabecera: {0}".format(first_row)
            )
        yield 1, dict(zip(fieldnames, first_row))

    row_number = 2 if has_header else 2
    for row in reader:
        if not row:
            row_number += 1
            continue

        if len(row) != len(fieldnames):
            sys.stderr.write(
                "Linea {0} con longitud invalida ({1} columnas): {2}\n".format(
                    row_number, len(row), row
                )
            )
            row_number += 1
            continue

        yield row_number, dict(zip(fieldnames, row))
        row_number += 1


def main():
    agg_level = os.getenv("AGG_LEVEL", "hourly")
    row_iter = iter_input_rows(get_delimiter())
    if row_iter is None:
        sys.stderr.write("Input vacio.\n")
        return

    for row_number, row in row_iter:
        try:
            key = build_key(agg_level, row)
        except ValueError as exc:
            raise exc

        if key is None:
            sys.stderr.write("Linea {0} sin clave valida: {1}\n".format(row_number, row))
            continue

        passengers = safe_float(row.get("passenger_count", "0"))
        trip_distance = safe_float(row.get("trip_distance", "0"))
        fare_amount = safe_float(row.get("fare_amount", "0"))
        tip_amount = safe_float(row.get("tip_amount", "0"))
        total_amount = safe_float(row.get("total_amount", "0"))
        duration_minutes = safe_float(row.get("trip_duration_minutes", "0"))

        sys.stdout.write(
            "{0}\t1\t{1:.2f}\t{2:.4f}\t{3:.2f}\t{4:.2f}\t{5:.2f}\t{6:.2f}\n".format(
                key,
                passengers,
                trip_distance,
                duration_minutes,
                fare_amount,
                tip_amount,
                total_amount,
            )
        )


if __name__ == "__main__":
    main()

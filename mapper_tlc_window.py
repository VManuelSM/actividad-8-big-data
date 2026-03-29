#!/usr/bin/env python
import csv
import os
import sys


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


def main():
    agg_level = os.getenv("AGG_LEVEL", "hourly")
    reader = csv.DictReader(sys.stdin, delimiter=get_delimiter())

    required = set(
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

    if not reader.fieldnames:
        sys.stderr.write("Input vacio o sin cabecera.\n")
        return

    missing = required - set(reader.fieldnames)
    if missing:
        raise ValueError(
            "Faltan columnas requeridas: {0}. Cabeceras recibidas: {1}".format(
                ", ".join(sorted(missing)), reader.fieldnames
            )
        )

    for row_number, row in enumerate(reader, start=2):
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


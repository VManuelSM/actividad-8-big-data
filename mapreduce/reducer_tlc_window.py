#!/usr/bin/env python
import os
import sys


def format_float(value, decimals):
    template = "{0:." + str(decimals) + "f}"
    return template.format(value)


def flush(agg_level, key, trips, passengers, distance, duration, fare, tip, total):
    if not key or trips == 0:
        return

    avg_distance = distance / float(trips)
    avg_duration = duration / float(trips)
    key_parts = key.split("|")

    if agg_level == "hourly":
        if len(key_parts) != 2:
            sys.stderr.write("Clave invalida para hourly: {0}\n".format(key))
            return
        out = [
            key_parts[0],
            key_parts[1],
            str(trips),
            format_float(passengers, 2),
            format_float(distance, 4),
            format_float(avg_distance, 4),
            format_float(duration, 2),
            format_float(avg_duration, 2),
            format_float(fare, 2),
            format_float(tip, 2),
            format_float(total, 2),
        ]
    elif agg_level == "daily":
        if len(key_parts) != 1:
            sys.stderr.write("Clave invalida para daily: {0}\n".format(key))
            return
        out = [
            key_parts[0],
            str(trips),
            format_float(passengers, 2),
            format_float(distance, 4),
            format_float(avg_distance, 4),
            format_float(duration, 2),
            format_float(avg_duration, 2),
            format_float(fare, 2),
            format_float(tip, 2),
            format_float(total, 2),
        ]
    elif agg_level == "hourly_by_zone":
        if len(key_parts) != 3:
            sys.stderr.write("Clave invalida para hourly_by_zone: {0}\n".format(key))
            return
        out = [
            key_parts[0],
            key_parts[1],
            key_parts[2],
            str(trips),
            format_float(passengers, 2),
            format_float(distance, 4),
            format_float(avg_distance, 4),
            format_float(duration, 2),
            format_float(avg_duration, 2),
            format_float(fare, 2),
            format_float(tip, 2),
            format_float(total, 2),
        ]
    else:
        raise ValueError("AGG_LEVEL invalido: {0}".format(agg_level))

    sys.stdout.write("\t".join(out) + "\n")


def main():
    agg_level = os.getenv("AGG_LEVEL", "hourly")
    current_key = None
    trips = 0
    passengers = 0.0
    distance = 0.0
    duration = 0.0
    fare = 0.0
    tip = 0.0
    total = 0.0

    for line in sys.stdin:
        raw = line.rstrip("\n")
        if not raw:
            continue

        parts = raw.split("\t")
        if len(parts) != 8:
            sys.stderr.write("Skipping malformed aggregate row: {0}\n".format(raw))
            continue

        key = parts[0]
        try:
            trip_count = int(parts[1])
            row_passengers = float(parts[2])
            row_distance = float(parts[3])
            row_duration = float(parts[4])
            row_fare = float(parts[5])
            row_tip = float(parts[6])
            row_total = float(parts[7])
        except ValueError:
            sys.stderr.write("Skipping row with invalid metrics: {0}\n".format(raw))
            continue

        if current_key is None:
            current_key = key

        if key != current_key:
            flush(agg_level, current_key, trips, passengers, distance, duration, fare, tip, total)
            current_key = key
            trips = 0
            passengers = 0.0
            distance = 0.0
            duration = 0.0
            fare = 0.0
            tip = 0.0
            total = 0.0

        trips += trip_count
        passengers += row_passengers
        distance += row_distance
        duration += row_duration
        fare += row_fare
        tip += row_tip
        total += row_total

    if current_key is not None:
        flush(agg_level, current_key, trips, passengers, distance, duration, fare, tip, total)


if __name__ == "__main__":
    main()


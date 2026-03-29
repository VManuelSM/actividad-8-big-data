#!/usr/bin/env bash
set -euo pipefail

PILOT_INPUT="data/yellow_taxi_2026_02_pilot.tsv"
DEFAULT_INPUT="data/tlc_yellow_sample.tsv"

if [[ -f "${PILOT_INPUT}" ]]; then
  DEFAULT_INPUT="${PILOT_INPUT}"
fi

LOCAL_INPUT="${LOCAL_INPUT:-${DEFAULT_INPUT}}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [[ ! -f "${LOCAL_INPUT}" ]]; then
  echo "No existe input local: ${LOCAL_INPUT}" >&2
  echo "Genera el piloto con ./scripts/prepare_dataset.sh pilot o usa el sample incluido." >&2
  exit 1
fi

mkdir -p output

run_job() {
  local agg_level="$1"
  local out_file="$2"

  cat "${LOCAL_INPUT}" \
    | AGG_LEVEL="${agg_level}" "${PYTHON_BIN}" mapreduce/mapper_tlc_window.py \
    | sort -t $'\t' -k1,1 \
    | AGG_LEVEL="${agg_level}" "${PYTHON_BIN}" mapreduce/reducer_tlc_window.py \
    > "${out_file}"
}

run_job hourly output/hourly.tsv
run_job daily output/daily.tsv
run_job hourly_by_zone output/hourly_by_zone.tsv

echo "Hourly: output/hourly.tsv"
echo "Daily: output/daily.tsv"
echo "Hourly by zone: output/hourly_by_zone.tsv"


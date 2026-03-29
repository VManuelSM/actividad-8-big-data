#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

PARQUET_INPUT="${PARQUET_INPUT:-${ROOT_DIR}/Dataset inicial/yellow_tripdata_2026-02.parquet}"
OUTPUT_DIR="${OUTPUT_DIR:-${ROOT_DIR}/data}"
PILOT_OUTPUT="${PILOT_OUTPUT:-${OUTPUT_DIR}/yellow_taxi_2026_02_pilot.tsv}"
FULL_OUTPUT="${FULL_OUTPUT:-${OUTPUT_DIR}/yellow_taxi_2026_02_full.tsv}"
PILOT_MAX_ROWS="${PILOT_MAX_ROWS:-1000000}"
DATE_FROM="${DATE_FROM:-2026-02-01}"
DATE_TO="${DATE_TO:-2026-02-28}"
PREP_RUNTIME="${PREP_RUNTIME:-auto}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

TARGET="${1:-pilot}"

run_local_prepare() {
  local output_path="$1"
  local max_rows="${2:-}"

  local args=(
    "${ROOT_DIR}/scripts/prepare_tlc_dataset.py"
    --input "${PARQUET_INPUT}"
    --output "${output_path}"
    --date-from "${DATE_FROM}"
    --date-to "${DATE_TO}"
  )

  if [[ -n "${max_rows}" ]]; then
    args+=(--max-rows "${max_rows}")
  fi

  "${PYTHON_BIN}" "${args[@]}"
}

run_docker_prepare() {
  local output_path="$1"
  local max_rows="${2:-}"
  local container_input
  local container_output

  container_input="${PARQUET_INPUT#${ROOT_DIR}/}"
  container_output="${output_path#${ROOT_DIR}/}"

  docker run --rm \
    -e PREP_INPUT="${container_input}" \
    -e PREP_OUTPUT="${container_output}" \
    -e PREP_MAX_ROWS="${max_rows}" \
    -e PREP_DATE_FROM="${DATE_FROM}" \
    -e PREP_DATE_TO="${DATE_TO}" \
    -v "${ROOT_DIR}:/workspace" \
    -w /workspace \
    python:3.11-slim \
    sh -lc 'python -m pip install --quiet pyarrow==16.1.0 && if [ -n "$PREP_MAX_ROWS" ]; then python scripts/prepare_tlc_dataset.py --input "$PREP_INPUT" --output "$PREP_OUTPUT" --date-from "$PREP_DATE_FROM" --date-to "$PREP_DATE_TO" --max-rows "$PREP_MAX_ROWS"; else python scripts/prepare_tlc_dataset.py --input "$PREP_INPUT" --output "$PREP_OUTPUT" --date-from "$PREP_DATE_FROM" --date-to "$PREP_DATE_TO"; fi'
}

local_pyarrow_available() {
  "${PYTHON_BIN}" -c "import pyarrow.parquet" >/dev/null 2>&1
}

dispatch_prepare() {
  local output_path="$1"
  local max_rows="${2:-}"

  case "${PREP_RUNTIME}" in
    local)
      run_local_prepare "${output_path}" "${max_rows}"
      ;;
    docker)
      run_docker_prepare "${output_path}" "${max_rows}"
      ;;
    auto)
      if local_pyarrow_available; then
        run_local_prepare "${output_path}" "${max_rows}"
      elif command -v docker >/dev/null 2>&1; then
        run_docker_prepare "${output_path}" "${max_rows}"
      else
        echo "No hay pyarrow local ni Docker disponible para preparar el dataset." >&2
        exit 1
      fi
      ;;
    *)
      echo "PREP_RUNTIME invalido: ${PREP_RUNTIME}. Usa local, docker o auto." >&2
      exit 1
      ;;
  esac

  ls -lh "${output_path}"
}

mkdir -p "${OUTPUT_DIR}"

case "${TARGET}" in
  pilot)
    dispatch_prepare "${PILOT_OUTPUT}" "${PILOT_MAX_ROWS}"
    ;;
  full)
    dispatch_prepare "${FULL_OUTPUT}"
    ;;
  all)
    dispatch_prepare "${PILOT_OUTPUT}" "${PILOT_MAX_ROWS}"
    dispatch_prepare "${FULL_OUTPUT}"
    ;;
  *)
    echo "Uso: ./scripts/prepare_dataset.sh [pilot|full|all]" >&2
    exit 1
    ;;
esac

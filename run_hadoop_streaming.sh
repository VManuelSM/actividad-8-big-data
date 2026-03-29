#!/usr/bin/env bash
set -euo pipefail

LOCAL_INPUT="${LOCAL_INPUT:-data/yellow_taxi_2026_02_pilot.tsv}"
HDFS_INPUT="${HDFS_INPUT:-/input/tlc/yellow/2026/02/yellow_taxi_2026_02.tsv}"
HDFS_HOURLY_OUT="${HDFS_HOURLY_OUT:-/output/tlc/yellow/hourly/2026/02}"
HDFS_DAILY_OUT="${HDFS_DAILY_OUT:-/output/tlc/yellow/daily/2026/02}"
HDFS_HOURLY_BY_ZONE_OUT="${HDFS_HOURLY_BY_ZONE_OUT:-/output/tlc/yellow/hourly_by_zone/2026/02}"
MAPREDUCE_REDUCES="${MAPREDUCE_REDUCES:-1}"
MAPREDUCE_FRAMEWORK="${MAPREDUCE_FRAMEWORK:-yarn}"
YARN_RM_HOSTNAME="${YARN_RM_HOSTNAME:-resourcemanager}"

HADOOP_BIN="${HADOOP_BIN:-}"
HDFS_BIN="${HDFS_BIN:-}"
PYTHON_BIN="${PYTHON_BIN:-}"

print_python_install_hint() {
  cat >&2 <<'EOF'
Instala Python dentro del contenedor Hadoop y vuelve a ejecutar el script.
Para imagenes Debian 9 (stretch) de bde2020:
  printf '%s\n' \
    'deb http://archive.debian.org/debian stretch main' \
    'deb http://archive.debian.org/debian-security stretch/updates main' \
    > /etc/apt/sources.list
  printf '%s\n' 'Acquire::Check-Valid-Until "false";' > /etc/apt/apt.conf.d/99no-check-valid
  apt-get update -qq && apt-get install -y -qq python-minimal
EOF
}

find_first_executable() {
  local candidate=""
  for candidate in "$@"; do
    if [[ -n "${candidate}" && -x "${candidate}" ]]; then
      echo "${candidate}"
      return 0
    fi
  done
  return 1
}

if [[ -z "${HADOOP_BIN}" ]]; then
  HADOOP_BIN="$(find_first_executable \
    "$(command -v hadoop 2>/dev/null || true)" \
    "/opt/hadoop/bin/hadoop" \
    /opt/hadoop-*/bin/hadoop \
    "/usr/local/hadoop/bin/hadoop" \
    /usr/local/hadoop-*/bin/hadoop \
    || true)"
  if [[ -z "${HADOOP_BIN}" ]]; then
    HADOOP_BIN="$(find /opt /usr/local -type f -name hadoop -path '*/bin/hadoop' 2>/dev/null | head -n 1 || true)"
  fi
fi

if [[ -z "${HDFS_BIN}" ]]; then
  HDFS_BIN="$(find_first_executable \
    "$(command -v hdfs 2>/dev/null || true)" \
    "/opt/hadoop/bin/hdfs" \
    /opt/hadoop-*/bin/hdfs \
    "/usr/local/hadoop/bin/hdfs" \
    /usr/local/hadoop-*/bin/hdfs \
    || true)"
  if [[ -z "${HDFS_BIN}" ]]; then
    HDFS_BIN="$(find /opt /usr/local -type f -name hdfs -path '*/bin/hdfs' 2>/dev/null | head -n 1 || true)"
  fi
fi

if [[ -z "${HADOOP_BIN}" || -z "${HDFS_BIN}" ]]; then
  echo "No se encontraron binarios de Hadoop. Define HADOOP_BIN/HDFS_BIN o ejecuta en un nodo con Hadoop instalado." >&2
  exit 1
fi

if [[ -n "${PYTHON_BIN}" && ! -x "${PYTHON_BIN}" ]]; then
  echo "PYTHON_BIN apunta a un binario inexistente o no ejecutable: ${PYTHON_BIN}" >&2
  echo "Se intentara autodeteccion de Python..." >&2
  PYTHON_BIN=""
fi

if [[ -z "${PYTHON_BIN}" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python)"
  elif command -v python2 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python2)"
  elif command -v python2.7 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python2.7)"
  elif [[ -x /usr/bin/python2.7 ]]; then
    PYTHON_BIN="/usr/bin/python2.7"
  elif [[ -x /usr/local/bin/python2.7 ]]; then
    PYTHON_BIN="/usr/local/bin/python2.7"
  fi
fi

if [[ -z "${PYTHON_BIN}" ]]; then
  echo "No se encontro interprete Python en el nodo Hadoop (python3/python/python2)." >&2
  print_python_install_hint
  exit 1
fi

HADOOP_HOME="${HADOOP_HOME:-$(cd "$(dirname "${HADOOP_BIN}")/.." && pwd)}"
HADOOP_MAPRED_HOME="${HADOOP_MAPRED_HOME:-${HADOOP_HOME}}"

STREAMING_JAR="${STREAMING_JAR:-}"
if [[ -z "${STREAMING_JAR}" ]]; then
  STREAMING_JAR="$(ls "${HADOOP_HOME}"/share/hadoop/tools/lib/hadoop-streaming-*.jar 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${STREAMING_JAR}" ]]; then
  STREAMING_JAR="$(find /opt /usr /usr/local -type f -name 'hadoop-streaming-*.jar' ! -path '*/sources/*' ! -name '*test*' 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${STREAMING_JAR}" ]]; then
  echo "No se encontro hadoop-streaming jar valido. Define STREAMING_JAR manualmente." >&2
  exit 1
fi

if [[ ! -f "${LOCAL_INPUT}" ]]; then
  echo "No existe input local: ${LOCAL_INPUT}" >&2
  echo "Genera el piloto con ./scripts/prepare_dataset.sh pilot o redefine LOCAL_INPUT." >&2
  exit 1
fi

run_job() {
  local job_name="$1"
  local agg_level="$2"
  local out_path="$3"

  echo "Ejecutando ${job_name} -> ${out_path}"
  "${HDFS_BIN}" dfs -rm -r -f "${out_path}" >/dev/null 2>&1 || true

  "${HADOOP_BIN}" jar "${STREAMING_JAR}" \
    -D mapreduce.job.name="${job_name}" \
    -D mapreduce.job.reduces="${MAPREDUCE_REDUCES}" \
    -D mapreduce.framework.name="${MAPREDUCE_FRAMEWORK}" \
    -D yarn.resourcemanager.hostname="${YARN_RM_HOSTNAME}" \
    -D yarn.app.mapreduce.am.env="HADOOP_MAPRED_HOME=${HADOOP_MAPRED_HOME}" \
    -D mapreduce.map.env="HADOOP_MAPRED_HOME=${HADOOP_MAPRED_HOME}" \
    -D mapreduce.reduce.env="HADOOP_MAPRED_HOME=${HADOOP_MAPRED_HOME}" \
    -file mapreduce/mapper_tlc_window.py \
    -file mapreduce/reducer_tlc_window.py \
    -mapper "${PYTHON_BIN} mapper_tlc_window.py" \
    -reducer "${PYTHON_BIN} reducer_tlc_window.py" \
    -cmdenv AGG_LEVEL="${agg_level}" \
    -input "${HDFS_INPUT}" \
    -output "${out_path}"
}

echo "Usando HADOOP_BIN: ${HADOOP_BIN}"
echo "Usando HDFS_BIN: ${HDFS_BIN}"
echo "Usando PYTHON_BIN: ${PYTHON_BIN}"
echo "Usando STREAMING_JAR: ${STREAMING_JAR}"
echo "Usando HADOOP_MAPRED_HOME: ${HADOOP_MAPRED_HOME}"
echo "Usando MAPREDUCE_FRAMEWORK: ${MAPREDUCE_FRAMEWORK}"
echo "Usando YARN_RM_HOSTNAME: ${YARN_RM_HOSTNAME}"

echo "[1/5] Preparando input HDFS"
"${HDFS_BIN}" dfs -mkdir -p "$(dirname "${HDFS_INPUT}")"
"${HDFS_BIN}" dfs -put -f "${LOCAL_INPUT}" "${HDFS_INPUT}"

echo "[2/5] Limpiando outputs previos"
"${HDFS_BIN}" dfs -rm -r -f "${HDFS_HOURLY_OUT}" "${HDFS_DAILY_OUT}" "${HDFS_HOURLY_BY_ZONE_OUT}" >/dev/null 2>&1 || true

echo "[3/5] Job hourly"
run_job "tlc-hourly-aggregation" "hourly" "${HDFS_HOURLY_OUT}"

echo "[4/5] Job daily"
run_job "tlc-daily-aggregation" "daily" "${HDFS_DAILY_OUT}"

echo "[5/5] Job hourly_by_zone"
run_job "tlc-hourly-by-zone-aggregation" "hourly_by_zone" "${HDFS_HOURLY_BY_ZONE_OUT}"

echo
echo "Muestra hourly:"
"${HDFS_BIN}" dfs -cat "${HDFS_HOURLY_OUT}"/part-* | head -n 20

echo
echo "Muestra daily:"
"${HDFS_BIN}" dfs -cat "${HDFS_DAILY_OUT}"/part-* | head -n 20

echo
echo "Muestra hourly_by_zone:"
"${HDFS_BIN}" dfs -cat "${HDFS_HOURLY_BY_ZONE_OUT}"/part-* | head -n 20

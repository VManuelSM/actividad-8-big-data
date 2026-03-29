#!/usr/bin/env bash
set -euo pipefail

TARGETS=("$@")

if [[ "${#TARGETS[@]}" -eq 0 ]]; then
  TARGETS=(
    actividad7-hadoop-client
    actividad7-hadoop-nodemanager
    actividad7-hadoop-namenode
  )
fi

INSTALL_CMD="printf '%s\n' 'deb http://archive.debian.org/debian stretch main' 'deb http://archive.debian.org/debian-security stretch/updates main' > /etc/apt/sources.list && printf '%s\n' 'Acquire::Check-Valid-Until \\\"false\\\";' > /etc/apt/apt.conf.d/99no-check-valid && apt-get update -qq && apt-get install -y -qq python-minimal && command -v python && python --version"

for container_name in "${TARGETS[@]}"; do
  echo "Instalando Python en ${container_name}"
  docker exec "${container_name}" sh -c "${INSTALL_CMD}"
done


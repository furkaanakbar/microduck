#!/bin/bash
set -euo pipefail
base="$(cd -- "$(dirname -- "$0")" && pwd)"
environment="${MICRODUCK_ENV:-$HOME/duck-env}"
runtime=mjpython
for arg in "$@"; do
    if [[ "$arg" == "--headless" || "$arg" == "--help" || "$arg" == "-h" ]]; then
        runtime=python
    fi
done
if [[ ! -x "$environment/bin/$runtime" ]]; then
    printf 'Çalıştırıcı bulunamadı: %s\n' "$environment/bin/$runtime" >&2
    exit 1
fi
cd "$base"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$base${PYTHONPATH:+:$PYTHONPATH}"
export MPLCONFIGDIR="${MPLCONFIGDIR:-${TMPDIR:-/tmp}/microduck-matplotlib}"
export MPLBACKEND=Agg
exec "$environment/bin/$runtime" "$base/deneyler/kalkma_rota_sunum.py" "$@"

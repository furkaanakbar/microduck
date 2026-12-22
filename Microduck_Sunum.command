#!/bin/bash
set -euo pipefail
base="$(cd -- "$(dirname -- "$0")" && pwd)"
environment="${MICRODUCK_ENV:-$HOME/duck-env}"
runtime=mjpython
for arg in "$@"; do
    if [[ "$arg" == "--headless" || "$arg" == "--liste" || "$arg" == "--help" || "$arg" == "-h" ]]; then
        runtime=python
    fi
done
if [[ ! -x "$environment/bin/$runtime" ]]; then
    printf 'Çalıştırıcı bulunamadı: %s\n' "$environment/bin/$runtime" >&2
    exit 1
fi
cd "$base"
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="${MPLCONFIGDIR:-${TMPDIR:-/tmp}/microduck-matplotlib}"
exec "$environment/bin/$runtime" "$base/sunum.py" "$@"

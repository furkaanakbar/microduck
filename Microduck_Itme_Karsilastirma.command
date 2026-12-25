#!/bin/bash
# Orijinal ve geliştirilmiş robotu yan yana, aynı itme altında gösterir.
set -euo pipefail
base="$(cd -- "$(dirname -- "$0")" && pwd)"
python="${MICRODUCK_ENV:-$HOME/duck-env}/bin/python"
if [[ ! -x "$python" ]]; then
    printf 'Python ortamı bulunamadı: %s\n' "$python" >&2
    exit 1
fi
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="${MPLCONFIGDIR:-${TMPDIR:-/tmp}/microduck-matplotlib}"
exec "$python" "$base/denge-kontrolu/karsilastirma.py" "$@"

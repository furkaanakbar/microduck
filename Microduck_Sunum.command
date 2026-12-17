#!/bin/bash
set -e

proje="$HOME/duck-proje"
playground="$HOME/Open_Duck_Playground"
politika="$HOME/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx"
sunum_klasoru="$(cd -- "$(dirname -- "$0")" && pwd)"
deney="$sunum_klasoru/microduck_gorsel_deney.py"
mjpython="$HOME/duck-env/bin/mjpython"

for dosya in "$mjpython" "$proje/yuru_don_geri_pencere.py" "$playground/playground/open_duck_mini_v2/xmls/scene_flat_terrain.xml" "$politika" "$deney"; do
  if [[ ! -f "$dosya" ]]; then
    printf 'Dosya bulunamadı: %s\n' "$dosya" >&2
    exit 1
  fi
done

cd "$proje"
export PYTHONDONTWRITEBYTECODE=1

printf '\n1/7 — Yürü, dön ve geri gel\n'
PYTHONPATH=. "$mjpython" yuru_don_geri_pencere.py "$playground" "$politika"

deney_ac() {
  printf '\n%s\n' "$1"
  "$mjpython" "$deney" --goster "$2"
}

deney_ac '2/7 — Normal yürüyüş' normal
deney_ac '3/7 — Kaygan zemin' kaygan
deney_ac '4/7 — 2 N yanal itme' itme
deney_ac '5/7 — Kaygan zemin ve 2 N yanal itme' kaygan_itme
deney_ac '6/7 — Yanal hava akışı' ruzgar
deney_ac '7/7 — 4 N itme ile düşme' dusme

printf '\nSunum tamamlandı.\n'

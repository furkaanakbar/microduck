# Microduck kurulum ve doğrulama

Önce [MODEL_INVENTORY.md](belgeler/proje-yonetimi/MODEL_INVENTORY.md) içindeki kaynak sürümlerini ve yetkileri kontrol et. Doğrulanan ortam macOS Apple Silicon, Python 3.12.7, MuJoCo 3.17.0. Ana proje özel olduğu için bağımsız geliştiricinin uygun GitHub erişimi gerekir. Hesap anahtarları proje dosyasına yazılmaz.

## Depolar ve Python

Her geliştirici kendi bilgisayarında ve kendi GitHub hesabıyla ayrı bir klon kullanır. Ortak dalı okuyarak başlama ve kişisel görev dalı açma adımları [devir belgesinde](belgeler/proje-yonetimi/HANDOFF.md#başlangıç-ve-dal-açma). Repo veya bağımlılıklar mevcutsa ilgili klon adımı atlanır. Yeni çalışma makinesinde:

```bash
git clone https://github.com/furkaanakbar/microduck.git Microduck-Gelistirme
cd Microduck-Gelistirme
git switch --detach origin/dokumantasyon/devir-altyapisi

git clone https://github.com/apirrone/Open_Duck_Playground.git "$HOME/Open_Duck_Playground"
git -C "$HOME/Open_Duck_Playground" switch --detach b9be205ac64488c23504ca42e5ec790337adeec3
git clone --branch v2 https://github.com/apirrone/Open_Duck_Mini.git "$HOME/Open_Duck_Mini"
git -C "$HOME/Open_Duck_Mini" switch --detach b23317a485b3cec7d8417f352478778b3475173c

python3.12 -m venv "$HOME/duck-env"
"$HOME/duck-env/bin/python" -m pip install -r requirements.txt
"$HOME/duck-env/bin/python" -m pip check
```

Klasör zaten varsa yeni klon veya branch değişimi yapmadan önce mevcut çalışma ağacının durumunu kontrol et. Proje PyPI paketi olarak kurulmaz. Playground kaynak ağacı doğrudan okunur. Betiklerin çoğu iki kaynak deposunun yukarıdaki ev dizini yollarını bekler. `MICRODUCK_ENV` başlatıcının Python ortamını seçer ve dış kaynak yollarını taşımaz.

```bash
git -C "$HOME/Open_Duck_Playground" rev-parse HEAD
git -C "$HOME/Open_Duck_Mini" rev-parse HEAD
shasum -a 256 "$HOME/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx" \
  "$HOME/Open_Duck_Playground/playground/open_duck_mini_v2/data/polynomial_coefficients.pkl"
```

Sonuçları [model envanteri](belgeler/proje-yonetimi/MODEL_INVENTORY.md) ile eşleştir. Animasyon ve AVI deneyleri Pillow kullanır. Doğrulanan sürüm 13.0.0 ve mevcut matplotlib kurulumu bu ortamda Pillow’u bağımlılık olarak getiriyor. Aynı sürümle görsel çıktıyı yeniden üretmek gerekiyorsa `"$HOME/duck-env/bin/python" -m pip install 'Pillow==13.0.0'` kullanılabilir.

## Hızlı doğrulama ve canlı prova

```bash
export PYTHONDONTWRITEBYTECODE=1
export MPLBACKEND=Agg
export MPLCONFIGDIR="${TMPDIR:-/tmp}/microduck-matplotlib"
"$HOME/duck-env/bin/python" deneyler/dogrula.py
./Microduck_Sunum.command --liste
./Microduck_Sunum.command --headless
```

Regresyon sonucu **6 test**. Tam penceresiz gösterimde beklenen **15 bölüm**. Bölümün çalışması, deneysel koşmanın kabul aldığı anlamına gelmez. Canlı provayı giriş yapılmış Mac masaüstü oturumunda [Canli_Sunum_Teshisi.md](belgeler/Canli_Sunum_Teshisi.md) ile gerçekleştir. Yalnız sayısal çalıştırmaya ihtiyaç varsa penceresiz yolu kullan. Yazma yapan deneyler [yalıtılmış çalışma dizininde](belgeler/proje-yonetimi/HANDOFF.md#deney-çıktıları-ve-inceleme) çalıştırılır. [Tam deney komutları](belgeler/Calistirma.md#deneylerin-tekrarı).

## Üçüncü deney paketini yeniden çalıştırma

Komutlar `gelistirme/ucuncu-kabul` dalının kökünde, çıktıları yeniden üretebileceğin ayrı çalışma ağacında çalıştırılır. Denetim makinesinde Python 3.12.7 ARM64, MuJoCo 3.17.0 ve NumPy 2.5.4 kullanıldı. `pip check` bağımlılık çakışması bildirmedi. Tamamen yeni bir makinede sıfırdan kurulum bu turda yapılmadı.

```bash
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
export MPLCONFIGDIR="${TMPDIR:-/tmp}/microduck-matplotlib"
export OPENBLAS_NUM_THREADS=1
python="$HOME/duck-env/bin/python"
"$python" -m pip check
"$python" deneyler/dogrula.py
"$python" deneyler/toparlanma_momentum.py
"$python" deneyler/toparlanma_momentum.py --darbe-suz
"$python" deneyler/kosma_ucus.py
"$python" deneyler/kosma_hibrit.py
"$python" deneyler/stil_ritim.py
"$python" deneyler/stil_ritim.py --temkinli
"$python" deneyler/stil_korumali.py
"$python" deneyler/imu_yenilik.py
"$python" deneyler/imu_birlesim.py
"$python" deneyler/sunum_kontrol.py
"$python" deneyler/ucuncu_kabul.py
```

IMU birleştirme deneyi, önceki satırda üretilen checkpoint'i kullanır. Denge araması seçilen adayları bağımsız doğrulamadan önce checkpoint'e, her doğrulama tohumu tamamlandığında sonuçları CSV'ye yazar. Mac Terminal üzerinden canlı prova [bu adımlarla](belgeler/Canli_Sunum_Teshisi.md#üçüncü-paket-prova-kaydı) yürütülür.

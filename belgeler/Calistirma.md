# Kurulum, tekrar üretim ve sunum

Test ortamı macOS Apple Silicon, Python 3.12 ve MuJoCo 3.17.0. Yürüyüş kodu hazır Open Duck modelini kullanır. Aşağıdaki kaynak kopyaları varsayılan ev dizinlerinde beklenir.

| Kaynak | Konum | Denetlenen kimlik |
| --- | --- | --- |
| apirrone/Open_Duck_Playground | ~/Open_Duck_Playground | b9be205ac64488c23504ca42e5ec790337adeec3 |
| apirrone/Open_Duck_Mini | ~/Open_Duck_Mini | b23317a485b3cec7d8417f352478778b3475173c |
| Hazır yürüyüş politikası | ~/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx | SHA-256 3c606f9381a1710cc8fecdb7442787dcbfce3ee9bc02a6f1224774ab2b3a1067 |
| PRM hareket katsayıları | Playground içinde playground/open_duck_mini_v2/data/polynomial_coefficients.pkl | SHA-256 5850c0610ed89e2860e7047f9ee27d8412462e1199752952c3c2a0efd2cb7a25 |

Bu sürüm üçüncü taraf modeli ve PRM ikili dosyasını dağıtmaz. Yerel deney katsayıları ayrı dosyalardır. Yetki ve lisans denetimi [06_Lisans.md](06_Lisans.md) içinde. Kurulu Python bağımlılıkları sürüm kilidinde yer alır.

```bash
python3.12 -m venv ~/duck-env
~/duck-env/bin/python -m pip install -r requirements.txt
./Microduck_Sunum.command --liste
./Microduck_Sunum.command --headless
```

Hazır bir sanal ortam varsa ilk iki komut atlanabilir. Başlatıcı için alternatif ortam yolu MICRODUCK_ENV ile verilebilir. Varsayılan liste yürü–dön–geri, normal/yavaş/hızlı yürüyüş, dönüş, durma, iki stil, çizgi, kaygan zemin, rüzgâr, itme, Moonwalk/Thriller ve **başarısızlığı belgelenmiş koşma deneyini** içerir.

```bash
./Microduck_Sunum.command normal subay sener-sen
./Microduck_Sunum.command zemin:kaygan zemin:ruzgar zemin:kaygan_itme
./Microduck_Sunum.command --yon sag --faz 10 itme
./Microduck_Sunum.command --yon arka --durus itme
./Microduck_Sunum.command --yon sol --durus --kontrol durus-adaptif itme
./Microduck_Sunum.command --yon sol --kontrol onceki itme
./Microduck_Sunum.command --algilama konum --parkur egik cizgi
./Microduck_Sunum.command --algilama goruntu --parkur viraj cizgi
```

Ekranlı başlatıcı macOS'ta mjpython kullanır. Canlı ekran denemesinde otomasyon sürecinden doğrudan mjpython çağrısı sinyal 6 ile sona erdi ve ayrı renderer probu invalid CoreGraphics connection verdi. Bu süreçte Aqua uygulaması çalıştırma erişimi de doğrulanamadı. MuJoCo kılavuzu, macOS'ta Cocoa ana iş parçacığı nedeniyle mjpython kullanımını gerektirir. Native Terminal erişimi otomasyon aracında kapalı olduğu için etkileşimli Mac Terminal denemesi bekliyor. Geometri regresyonu itme oku yönünü dört eksende doğruladı.

- [MuJoCo Python viewer ve macOS notları](https://mujoco.readthedocs.io/en/latest/python.html)

Ekipten gelen Robot Shuffle koreografisi seçmeli gösterim olarak `./Microduck_Sunum.command robot-shuffle` ile çağrılabilir. Penceresiz provada en düşük gövde yüksekliği 15,4 cm idi.

## Deneylerin tekrarı

Komutları depo kökünden, aynı bağımlılıklarla çalıştır.

```bash
export MPLBACKEND=Agg
export OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
~/duck-env/bin/python deneyler/dogrula.py
~/duck-env/bin/python deneyler/toparlanma.py
~/duck-env/bin/python deneyler/temas_denge.py
~/duck-env/bin/python deneyler/aynalama.py
~/duck-env/bin/python deneyler/yone_duyarli.py
~/duck-env/bin/python deneyler/yone_gerileme.py
~/duck-env/bin/python deneyler/durus_denge.py
~/duck-env/bin/python deneyler/hareketler.py
~/duck-env/bin/python deneyler/cevre_motor.py
~/duck-env/bin/python deneyler/parkur.py
~/duck-env/bin/python deneyler/grafikler.py
~/duck-env/bin/python deneyler/kabul_raporu.py
```

Betiğe göre sabit tohumlar eğitim, aday seçimi ve doğrulamayı ayırır. Kayıtlar sonuclar klasörüne yazılır. 50 Hz motor hedefi değişim sınırı ve XML aktüatör tork limitleri tüm yeni hareketlerde korunur. Robot hiçbir deneyde sabitlenmedi. Yerçekimi açıktı.

## İkinci deney paketi

```bash
export MPLBACKEND=Agg
export MPLCONFIGDIR="${TMPDIR:-/tmp}/microduck-matplotlib"
export PYTHONDONTWRITEBYTECODE=1
~/duck-env/bin/python deneyler/faz_denge.py
~/duck-env/bin/python deneyler/acil_komut.py
~/duck-env/bin/python deneyler/destek_incele.py
~/duck-env/bin/python deneyler/kosma_faz.py
~/duck-env/bin/python deneyler/imu_dogrula.py
~/duck-env/bin/python deneyler/imu_zaman_modeli.py
~/duck-env/bin/python deneyler/stil_karsilastir.py
~/duck-env/bin/python deneyler/karsilastirma_video.py sonuclar/ikinci/*_karsilastirma.gif
~/duck-env/bin/python deneyler/ikinci_kabul.py
```

`faz_denge.py --resume` tamamlanmış yürüyüş CSV’siyle duruş aşamasını tekrar başlatır. Aday ayarları ve ayrık test tohumları `sonuclar/ikinci/` altındaki checkpoint dosyalarındadır. [Canlı Mac prova adımları](Canli_Sunum_Teshisi.md).

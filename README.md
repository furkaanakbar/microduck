# Microduck

Ondokuz Mayıs Üniversitesi Bilgisayar Mühendisliği bitirme projesi

Open Duck Mini v2 iki ayaklı robotunun MuJoCo ortamında yürütülmesi, motor hareketlerinin incelenmesi ve çevresel bozucular altında kontrol yöntemlerinin geliştirilmesi. Temel yürüme için hazır ONNX politikası kullanılır; görev makrosu, hareket varyantları, deney düzenekleri, çizgi izleme ve deneysel kontrol politikaları proje kapsamında geliştirilmiştir.

## Kontrol mimarisi

![Yürüme kontrol sistemi](belgeler/diyagram/Microduck_Kontrol_Diyagrami.png)

Kontrol çevrimi 50 Hz, fizik simülasyonu 500 Hz çalışır. 101 elemanlı gözlemden 14 aktüatör için hedef açı düzeltmesi üretilir.

## İtme dayanımı

Yürürken gövdenin kütle merkezine 1 s uygulanan kuvvette, 54 koşunun tamamının başarılı olduğu en büyük değer:

| İtme yönü | Hazır ONNX politikası | Geliştirilmiş denge kontrolü |
| --- | --- | --- |
| Sağa | 3,75 N | 10,5 N |
| Sola | 4 N | 9,5 N |
| Öne | 2,25 N | 7,5 N |
| Arkaya | 1,75 N | 6,5 N |

Sağa 6 N'de hazır politika 0/54, geliştirilmiş kontrol 54/54 başarılıdır. Robot modeli, motor sınırları ve zemin iki tarafta aynıdır. Hazır ağ değiştirilmez; PPO ile eğitilen bir katman 10 bacak motorunun hedef açısını düzeltir.

![Geliştirilmiş denge kontrol sistemi](belgeler/diyagram/Denge_Kontrol_Diyagrami.png)

```bash
./Microduck_Itme_Karsilastirma.command --yon sag --kuvvet 6    # yan yana canlı karşılaştırma

cd denge-kontrolu
~/duck-env/bin/python dogrula.py                                # karşılaştırmanın adilliğini denetler
~/duck-env/bin/python esik_olcum.py --kontrol orijinal gelismis --nokta govde --kuvvet 4 6 8 --tohum 990101 990102
~/duck-env/bin/python ek_deneyler.py --kuvvet 6 --on-arka 4     # süre, çapraz yön, sürtünme, düşük tork
```

Bu pencere `mjpython` gerektirmez. Ham koşular ve grafikler `sonuclar/denge/` altındadır. Yeniden eğitim (`egitim.py`) ayrıca `torch`, `onnx` ve bir C++ derleyicisi ister; hazır model `denge-kontrolu/model/` içindedir.

[Teknik rapor: itme dayanımı (PDF)](belgeler/Itme_Dayanimi_Raporu.pdf)

## Yürüyüş stilleri

Manken, subay ve mizahi yürüyüş, hazır politikanın üzerine açı eklemek yerine kendi referans hareketini izler. Ayak ve gövde yolu elle tasarlanır, ters kinematikle motor açılarına çevrilir; her stil için PPO ile sıfırdan eğitilen bir ağ 10 bacak motorunun hedefini düzeltir. Stil açıkken hazır ONNX politikası çalışmaz.

| Ölçüm (54 koşunun ortalaması) | Normal | Subay | Mizahi | Manken |
| --- | --- | --- | --- | --- |
| Ayakta kalan koşu | 54/54 | 54/54 | 54/54 | 54/54 |
| Ayak açıklığı | 15,6 cm | 14,4 cm | 16,6 cm | 9,3 cm |
| En düz diz açısı (0° = düz) | 73° | 33° | 74° | 44° |
| Ayak kaldırma | 7,6 mm | 34,5 mm | 19,5 mm | 13,4 mm |
| Gövdenin yana yatma aralığı | 6,9° | 7,3° | 17,8° | 15,6° |
| Sağa 1 s itme: 1 / 2 / 4 N (54 koşuda) | – / 54 / 50 | 54 / 23 / 0 | – / 54 / 53 | 54 / 1 / 0 |

Manken ve subay yürüyüşü itmeye normal yürüyüşten daha az dayanır. Politika kapatılırsa ikisi de 0/54 ayakta kalır; mizahi yürüyüş 54/54 ayakta kalır. Subayda basan ayak kısa bir ikinci temas yapar. Stiller sabit hızda düz yürür. Eski subay ve mizahi prototipleri değiştirilmemiştir.

![Yürüyüş biçimlerinin karşılaştırması](sonuclar/stil/bicim_karsilastirma.png)

![Stil yürüyüşünün denetimi](belgeler/diyagram/Stil_Kontrol_Diyagrami.png)

```bash
./Microduck_Stiller.command normal manken                      # yan yana canlı pencere
./Microduck_Stiller.command normal subay mizahi manken         # dört yürüyüş
./Microduck_Stiller.command normal manken --kaydet manken.mp4  # 1080p, 50 kare/s

cd yuruyus-stilleri
~/duck-env/bin/python olcum.py --stil normal manken subay mizahi  # 54 koşuluk doğrulama
~/duck-env/bin/python olcum.py --stil manken --kuvvet 2           # itme; --surtunme, --tork, --acik-cevrim
~/duck-env/bin/python egitim.py --stil manken --dakika 14 --cikti /tmp/manken
```

Ham koşular, eğitim kayıtları ve ayarları `sonuclar/stil/` altındadır.

## Deney sonuçları

| Çalışma | Sonuç |
| --- | --- |
| Yürü-dön-geri | Başlangıç noktasına 7 cm uzaklıkta tamamlandı. |
| Çevresel etkiler | Kaygan zemin, rüzgâr ve itme altında motor açıları ve sapma ölçüldü. |
| Yürüyüş stilleri | Normal, yavaş ve hızlı kipler çalışıyor; ilk subay ve mizahi prototiplerinin görsel ayrımı yetersiz, yeni stiller yukarıdadır. |
| 4 N itme (ilk ayarlar) | Duruşta sağ ve sol ayrı ayrı 54/54; ön ve arka 0/54. Yürürken güvenilir toparlanma sağlanamadı; güncel sonuç yukarıdadır. |
| Koşma | Kararlı, tekrarlanan uçuş doğrulanamadı. |
| Çizgi izleme | Temel parkurlarda 54/54; dış etkenli 540 ek koşuda dönüş başarısı koşula bağlı. |
| Düşüşten kalkma | Aktif kalkma adayının kabulü 0/32. |
| CPU PPO | 557.056 kontrol geçişi; yeni politikalar 4 N ve koşma kabulünü geçmedi. |

Tüm sonuçlar simülasyona aittir. Gerçek robot ve fiziksel kamera üzerinde doğrulama yapılmamıştır.

**[Teknik rapor (PDF)](belgeler/Microduck_Teknik_Rapor.pdf)** · [Kontrol diyagramı (PDF)](belgeler/diyagram/Microduck_Kontrol_Diyagrami.pdf)

## Kurulum

Doğrulanan ortam: macOS Apple Silicon, Python 3.12, MuJoCo 3.17.0. İlk kurulum için depoyu klonlayın. Dış depolar mevcutsa yeniden klonlamak yerine belirtilen sürümleri kontrol edin.

```bash
git clone https://github.com/furkaanakbar/microduck.git
cd microduck

git clone https://github.com/apirrone/Open_Duck_Playground.git ~/Open_Duck_Playground
git -C ~/Open_Duck_Playground switch --detach b9be205ac64488c23504ca42e5ec790337adeec3
git clone --branch v2 https://github.com/apirrone/Open_Duck_Mini.git ~/Open_Duck_Mini
git -C ~/Open_Duck_Mini switch --detach b23317a485b3cec7d8417f352478778b3475173c

python3.12 -m venv ~/duck-env
~/duck-env/bin/python -m pip install -r requirements.txt
~/duck-env/bin/python -m pip check
```

Hazır modelin `~/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx`, referans katsayılarının ise `~/Open_Duck_Playground/playground/open_duck_mini_v2/data/polynomial_coefficients.pkl` konumunda bulunması gerekir. Hazır model ve referans katsayı dosyaları bu depoya eklenmemiştir. Farklı Python ortamı için `MICRODUCK_ENV` değişkeni kullanılabilir.

## Çalıştırma

```bash
./Microduck_Sunum.command --liste
./Microduck_Sunum.command
./Microduck_Sunum.command makro
./Microduck_Sunum.command normal yavas hizli
./Microduck_Sunum.command itme --durus --kontrol durus-adaptif --yon sag
./Microduck_Sunum.command itme --kontrol baz --yon sol
./Microduck_Arge_Sunum.command rota-basari
./Microduck_Arge_Sunum.command rota-dusme
./Microduck_Arge_Sunum.command rota-kayip
./Microduck_Arge_Sunum.command kalkma --yon sag
```

macOS üzerinde canlı pencere `mjpython` ile çalışır. Kullanılabilir seçenekler `-h` ile listelenir. Pencere açılmayan ortamlarda aşağıdaki komutlarla fizik ve sayısal sonuçlar doğrulanabilir.

```bash
./Microduck_Sunum.command --headless normal
./Microduck_Arge_Sunum.command --headless rota-basari
```

## Depo yapısı

| Konum | İçerik |
| --- | --- |
| `duck_sim.py`, `sunum.py` | Simülasyon ve gösterim altyapısı |
| `deneyler/` | Kontrol, IMU, hareket, çizgi izleme ve doğrulama deneyleri |
| `denge-kontrolu/` | Öğrenilmiş denge katmanı, eğitimi ve itme karşılaştırması |
| `yuruyus-stilleri/` | Manken, subay ve mizahi yürüyüş: referans hareket, eğitim, ölçüm ve gösterim |
| `gosterimler/` | Ortak gösterim menüsünün hareket tanımları |
| `egitim/` | CPU PPO eğitim ve değerlendirme kodu |
| `itme-toparlama/` | Denge denetleyicileri |
| `microduck-bitirme/`, `subay-yuruyusu/` | Hareket ve parkur çalışmaları |
| `sonuclar/` | Ham veriler, grafikler ve deney kayıtları |
| `belgeler/` | Teknik rapor ve kontrol diyagramı |

## Testler

```bash
MPLBACKEND=Agg ~/duck-env/bin/python deneyler/dogrula.py
MPLBACKEND=Agg ~/duck-env/bin/python deneyler/kalkma_rota_dogrula.py
./Microduck_Sunum.command --headless
```

## Kaynaklar ve lisanslar

- [MuJoCo](https://github.com/google-deepmind/mujoco) — [Apache 2.0](https://github.com/google-deepmind/mujoco/blob/main/LICENSE).
- [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini/tree/v2) — [Apache 2.0](https://github.com/apirrone/Open_Duck_Mini/blob/v2/LICENSE).
- [Open Duck Playground](https://github.com/apirrone/Open_Duck_Playground) — İncelenen revizyonda depo geneli lisansı doğrulanamadı.
- [Referans hareket üreteci](https://github.com/apirrone/Open_Duck_reference_motion_generator) — İncelenen revizyonda depo geneli lisansı ve katsayı dosyasına özgü izin doğrulanamadı.

Bu liste dış bağımlılıkların lisans durumunu açıklar; Microduck deposuna yeni bir lisans atamaz.

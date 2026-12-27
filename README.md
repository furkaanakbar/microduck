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

## Koşma

Sıfırdan PPO ile eğitilen ayrı bir ağ, her adımda iki ayağın da yerden kesildiği koşmayı üretir. Hazır yürüyüş ağı yalnızca koşudan önce ve sonra çalışır. Robot modeli, motor sınırları ve zemin değişmez.

| Ölçüm (10 s, 500 Hz temas) | Sonuç |
| --- | --- |
| Yürürken başlayan koşular | 54/54 |
| Dururken başlayan koşular | 54/54 |
| Ortalama hız | 0,50 m/s |
| Adım başına uçuş | ortalama 57 ms, adımların tamamında 20 ms ve üstü |
| Bir ayağın yerde kalma oranı | %32 |

Kabul ölçütleri eğitimden önce yazılmıştır: [`kosma/OLCUT.md`](kosma/OLCUT.md). Bilinen sınırlar: koşarken 1 s süren 2 N itmede düşer, tork sınırı 1,91 N·m olunca ölçütü geçemez (düşmeden, adımlarının yaklaşık yarısında uçarak ilerler), ayak açıklığı 2-3 mm'dir ve iniş kuvveti ağırlığın 8-9 katına çıkar (anlık en çok 19).

Uçuş ödülünün etkisi: aynı tohum ve ayarla, bu ödül olmadan eğitilen ağ 16,2 milyon adımda 0/54 geçti (uçuş 23 ms); ödüllü ağ 12,9 milyon adımda bile 54/54 geçti (33 ms). Tek eğitim tohumudur (`sonuclar/kosma/ucus_odulu_karsilastirma.csv`).

![Koşma kontrol sistemi](belgeler/diyagram/Kosma_Kontrol_Diyagrami.png)

![Yürüyüş ve koşmada ayak kuvveti](sonuclar/kosma/grafik/temas.png)

```bash
./Microduck_Kosma.command                                       # normal yürüyüş ve koşma yan yana, canlı

cd kosma
~/duck-env/bin/python dogrula.py                                # kabul deneyi, 108 koşu
~/duck-env/bin/python ucus_denetimi.py                          # uçuşta serbest düşme denetimi
~/duck-env/bin/python ek_deneyler.py                            # zayıf motor, zemin, gecikme, itme
~/duck-env/bin/python kosma_gosterim.py --kaydet kosma.mp4      # 1080p video ve yavaş çekim
```

Yeniden eğitim (`kosma_egitim.py`) ayrıca `torch` ve bir C++ derleyicisi ister; hazır model `kosma/model/` içindedir. Aşama ayarları `sonuclar/kosma/egitim/` altındadır.

## Deney sonuçları

| Çalışma | Sonuç |
| --- | --- |
| Yürü-dön-geri | Başlangıç noktasına 7 cm uzaklıkta tamamlandı. |
| Çevresel etkiler | Kaygan zemin, rüzgâr ve itme altında motor açıları ve sapma ölçüldü. |
| Yürüyüş stilleri | Normal, yavaş ve hızlı kipler çalışıyor; subay ve mizahi stil prototiplerinin görsel ayrımı yetersiz. |
| 4 N itme (ilk ayarlar) | Duruşta sağ ve sol ayrı ayrı 54/54; ön ve arka 0/54. Yürürken güvenilir toparlanma sağlanamadı; güncel sonuç yukarıdadır. |
| Koşma | Hazır ağa dayalı ilk denemeler 0/4. Sıfırdan eğitilen koşma ağı 108/108; ayrıntı aşağıdadır. |
| Çizgi izleme | Temel parkurlarda 54/54; dış etkenli 540 ek koşuda dönüş başarısı koşula bağlı. |
| Düşüşten kalkma | Aktif kalkma adayının kabulü 0/32. |
| CPU PPO | 557.056 kontrol geçişi; bu ilk politikalar 4 N ve koşma kabulünü geçmedi. |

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
| `kosma/` | Koşma ağı, eğitimi, kabul deneyi ve gösterimi |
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

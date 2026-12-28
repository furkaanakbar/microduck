# Microduck

Ondokuz Mayıs Üniversitesi Bilgisayar Mühendisliği bitirme projesi

Open Duck Mini v2 iki ayaklı robotunun MuJoCo simülasyonunda yürütülmesi ve pekiştirmeli öğrenmeyle yeni beceriler kazanması: itmeye dayanım, yürüyüş stilleri, dans ve koşma. Temel yürüyüş hazır bir ONNX ağından gelir; denge, stil, dans ve koşma ağları proje kapsamında PPO ile eğitilmiştir.

![Yürüme kontrol sistemi](belgeler/diyagram/Microduck_Kontrol_Diyagrami.png)

Kontrol çevrimi 50 Hz, fizik simülasyonu 500 Hz çalışır. Bütün sonuçlar simülasyona aittir; gerçek robotta deneme yapılmamıştır.

## Sonuçlar

### İtmeye dayanım

Hazır yürüyüş ağı değiştirilmeden üzerine, 10 bacak motorunun hedef açısını düzelten bir denge katmanı eklenmiştir. Tablo, yürürken gövdenin kütle merkezine 1 s uygulanan ve o değere kadar denenen bütün kuvvetlerde 54 denemenin 54'ünde dayanılan en büyük kuvveti gösterir.

| | Hazır ağ | Geçici adım açan | Açıklığı koruyan | Geniş adımlı |
| --- | --- | --- | --- | --- |
| Sağa / sola | 3,75 / 4 N | 5,75 / 6,5 N | 6 / 5,25 N | 10,5 / 9,5 N |
| Öne / arkaya | 2,25 / 1,75 N | 5,5 / 4,75 N | 4,75 / 4,25 N | 7,5 / 6,5 N |
| Sağa 6 N'de başarı | 0/54 | 53/54 | 54/54 | 54/54 |
| Ayak açıklığı, itme yokken | 16,0 cm | 16,3 cm | 16,0 cm | 26,3 cm |

İki sürüm hazır yürüyüşün biçimini korur. Geçici adım açan sürüm (komutlarda `c1`) itilince ayaklarını geçici olarak açabilir, sonra normal yürüyüşüne döner. Açıklığı koruyan sürüm (`c2`) ayak açıklığını itme sırasında da korur. Geniş adımlı sürüm (`gelismis`) en büyük kuvvetlere dayanır, ama her zaman geniş adımla yürür. Baş hizasından itmede dayanım daha düşüktür. Ayrıntılar: [teknik rapor](belgeler/Itme_Dayanimi_Raporu.pdf), [grafikler](sonuclar/dogal/grafik), [ham veriler](sonuclar/dogal).

![Normal yürüyüşü koruyan denge kontrolü](belgeler/diyagram/Dogal_Yuruyus_Kontrol_Diyagrami.png)

### Stiller, danslar ve koşma

| Çalışma | Sonuç | Bilinen sınır |
| --- | --- | --- |
| Manken, subay, mizahi yürüyüş | Her biri 54/54 ayakta | Sağa 2 N itmede manken 1/54, subay 23/54 ayakta |
| Salsa, vals, çarliston, hip-hop, robot dansı | 269/270 | Tork 1,91 N·m ile sınırlanınca hip-hop 0/27 |
| Koşma, 0,50 m/s, adım başına 57 ms uçuş | 108/108 | 2 N itmede ve 1,91 N·m torkta ölçütü geçemez; iniş kuvveti çoğunlukla ağırlığın 8-9, en çok 19 katı |

Stil ve dans hareketleri elle tasarlanmış, dengeyi eğitilen ağlar sağlamıştır. Koşma ağı referans hareket olmadan sıfırdan eğitilmiştir; ölçütleri [`kosma/OLCUT.md`](kosma/OLCUT.md) içindedir.

### Diğer deneyler

| Çalışma | Sonuç |
| --- | --- |
| Yürü-dön-geri | Başlangıç noktasına 7 cm uzaklıkta tamamlandı. |
| Çevresel etkiler | Kaygan zemin ve rüzgârda düşme yok; 8 m/s yan rüzgâr robotu 54-61 cm saptırdı. |
| Çizgi izleme | Temel parkurlarda 54/54; dış etkenli 540 ek koşuda başarı koşula bağlı. |
| Düşüşten kalkma | Sağlanamadı (0/32). |

Projenin ilk aşaması [ilk aşama raporunda](belgeler/Ilk_Asama_Raporu.pdf) anlatılır. O rapordaki koşma ve 4 N itme sonuçları eskidir; güncel sonuçlar yukarıdaki tablolardadır.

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
./Microduck_Gosterim.command             # bütün hareketlerin menüsü
./Microduck_Gosterim.command hepsi       # hepsini sırayla oynatır
./Microduck_Gosterim.command kaydet 4    # 4 numarayı MP4 olarak kaydeder (ffmpeg gerekir)
```

İlk deneyler ve parkurlar ayrı komutlarla açılır; seçenekler `-h` ile listelenir:

```bash
./Microduck_Sunum.command --liste
./Microduck_Arge_Sunum.command rota-basari
```

## Depo yapısı

| Konum | İçerik |
| --- | --- |
| `denge-kontrolu/` | İtmeye dayanım ağları, eğitimi ve ölçümü |
| `yuruyus-stilleri/` | Manken, subay ve mizahi yürüyüş |
| `danslar/` | Beş dansın adımları, eğitimi ve ölçümü |
| `kosma/` | Koşma ağı, eğitimi ve ölçümü |
| `moonwalk.py`, `robot_shuffle.py` | Moonwalk ve robot shuffle dansları |
| `duck_sim.py`, `sunum.py`, `gosterim.py` | Simülasyon ve gösterim altyapısı |
| `deneyler/` | Çizgi izleme, IMU, kalkma ve çevre deneyleri |
| `egitim/`, `itme-toparlama/` | İlk eğitim ve denge denemeleri |
| `microduck-bitirme/`, `subay-yuruyusu/` | İlk hareket ve parkur çalışmaları |
| `sonuclar/` | Ham deney kayıtları ve grafikler |
| `belgeler/` | İlk aşama raporu, itme dayanımı raporu ve kontrol diyagramları |

## Doğrulama

```bash
export MPLBACKEND=Agg
~/duck-env/bin/python deneyler/dogrula.py                # temel testler
~/duck-env/bin/python deneyler/kalkma_rota_dogrula.py    # çizgi izleme ve kalkma testleri
~/duck-env/bin/python denge-kontrolu/dogrula.py          # itme karşılaştırmasının testleri
~/duck-env/bin/python danslar/dogrula.py                 # danslar, 540 koşu
~/duck-env/bin/python kosma/dogrula.py                   # koşma, 108 koşu
```

Yeniden eğitim için ayrıca PyTorch ve bir C++ derleyicisi gerekir; eğitilmiş ağlar her klasörün `model/` dizinindedir.

## Kaynaklar ve lisanslar

- [MuJoCo](https://github.com/google-deepmind/mujoco) — [Apache 2.0](https://github.com/google-deepmind/mujoco/blob/main/LICENSE).
- [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini/tree/v2) — [Apache 2.0](https://github.com/apirrone/Open_Duck_Mini/blob/v2/LICENSE).
- [Open Duck Playground](https://github.com/apirrone/Open_Duck_Playground) — İncelenen revizyonda depo geneli lisansı doğrulanamadı.
- [Referans hareket üreteci](https://github.com/apirrone/Open_Duck_reference_motion_generator) — İncelenen revizyonda depo geneli lisansı ve katsayı dosyasına özgü izin doğrulanamadı.

Bu liste dış bağımlılıkların lisans durumunu açıklar; Microduck deposuna yeni bir lisans atamaz.

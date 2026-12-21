# Microduck

Ondokuz Mayıs Üniversitesi Bilgisayar Mühendisliği bitirme projesi (Furkan ve Merve Sıla).
Open Duck Mini v2 iki ayaklı robotu, MuJoCo simülasyonunda hazır ONNX yürüme politikasıyla yürütülür;
kontrol döngüsü çıkarılmış ve üzerine yeni davranışlar eklenmiştir.

## Yapılanlar

- **Yürüme makrosu:** `yuru_don_geri.py` robotu ileri yürütür, durdurur, döndürür ve başlangıca geri getirir. Konum ve birikimli yaw ile aşamalar sıralanır.
- **Kontrol döngüsü:** `duck_sim.py` 500 Hz fizik, 50 Hz politika. Hız/yön komutu, faz, IMU (gyro, ivme), eklem durumu ve ayak teması gözleme girer; ONNX politika 14 motor için konum hedefi üretir, hedef değişimi hızla sınırlanır.
- **Yürüyüş modları:** normal, yavaş, hızlı, dönüş ve durma.
- **Yürüyüş stilleri:** subay (tören) adımı ve mizahi yürüyüş; ayak Jacobian'ı üzerinden adım uzunluğu, taban yüksekliği ve baş ritmi eklenir (`microduck-bitirme/yuruyus_stilleri.py`, `subay-yuruyusu/`).
- **Danslar:** Moonwalk, Thriller ve Robot Shuffle (`moonwalk.py`, `robot_shuffle.py`).
- **Koşma:** uçuş evresi hedefleyen profiller denendi; kabul ölçütünü geçmedi (`deneyler/kosma_*`).
- **4 N itmeden toparlanma:** gövdeye 4 N, 1 s yanal itme. Duruşta sağ/sol 54/54 toparlanma; IMU ile itme algılama ve koruma (`itme-toparlama/`, `deneyler/toparlanma*`, `deneyler/imu_*`). Yürürken toparlanma henüz yeterli değil.
- **Çizgi izleme ve güzergâh:** sanal kamera görüntüsü veya konumla çizgi takibi; kaygan zemin, rüzgâr ve itme altında (`deneyler/parkur.py`, `deneyler/etkenli_rota.py`).
- **Düşüşten kalkma:** denendi, henüz başarılı değil (`deneyler/kalkma.py`).
- **Politika eğitimi:** CPU üzerinde PPO ile yürüyüş, denge ve koşma politikaları (`egitim/`).

![Kontrol diyagramı](belgeler/diyagram/Microduck_Kontrol_Diyagrami.png)

## Kurulum

```bash
git clone https://github.com/apirrone/Open_Duck_Playground.git ~/Open_Duck_Playground
git -C ~/Open_Duck_Playground switch --detach b9be205ac64488c23504ca42e5ec790337adeec3
git clone --branch v2 https://github.com/apirrone/Open_Duck_Mini.git ~/Open_Duck_Mini

python3.12 -m venv ~/duck-env
~/duck-env/bin/python -m pip install -r requirements.txt
```

## Çalıştırma

macOS'ta pencereli çalıştırma için `mjpython`, penceresiz için `python` ve `--headless` kullanılır.

```bash
~/duck-env/bin/mjpython sunum.py --liste            # tüm bölümler
~/duck-env/bin/mjpython sunum.py makro              # yürü, dön, geri gel
~/duck-env/bin/mjpython sunum.py subay sener-sen    # yürüyüş stilleri
~/duck-env/bin/mjpython sunum.py --yon sag itme     # 4 N itme
~/duck-env/bin/mjpython sunum.py moonwalk           # dans
~/duck-env/bin/python sunum.py --headless           # tüm bölümler, penceresiz

PYTHONPATH=. ~/duck-env/bin/mjpython deneyler/kalkma_rota_sunum.py kalkma
PYTHONPATH=. ~/duck-env/bin/mjpython deneyler/kalkma_rota_sunum.py rota
```

## Klasörler

| Klasör | İçerik |
| --- | --- |
| kök dizin | Simülasyon çekirdeği (`duck_sim.py`), yürüme makrosu, danslar, `sunum.py` |
| `deneyler/` | Kontrol, stil, koşma, IMU, toparlanma, kalkma ve güzergâh deneyleri ile testler |
| `itme-toparlama/` | 4 N itme toparlama denetleyicileri |
| `microduck-bitirme/` | Stil ölçümü ve çizgi izleme |
| `subay-yuruyusu/` | Tören adımı |
| `egitim/` | CPU PPO eğitimi |
| `sonuclar/` | Ölçümler, grafikler, videolar |
| `belgeler/diyagram/` | Kontrol diyagramı |

## Testler

```bash
cd deneyler
MPLBACKEND=Agg ~/duck-env/bin/python -m unittest dogrula kalkma_rota_dogrula
```

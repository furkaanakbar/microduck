# Microduck

Ondokuz Mayıs Üniversitesi Bilgisayar Mühendisliği bitirme projesi (Furkan ve Merve Sıla).
Open Duck Mini v2 iki ayaklı robotunun MuJoCo simülasyonunda hazır ONNX yürüme politikasıyla
yürütülmesi, kontrol döngüsünün çıkarılması ve bu döngünün üzerine yeni davranışlar eklenmesi.

Teslim kapsamı simülasyondur. Güncel kabul durumu 44 ölçütte **37/44 (%84,1)**
([ayrıntı](belgeler/proje-yonetimi/CURRENT_STATUS.md)).

## Hızlı başlangıç

```bash
python3.12 -m venv ~/duck-env
~/duck-env/bin/python -m pip install -r requirements.txt
./Microduck_Sunum.command --liste      # sahneleri listeler
./Microduck_Sunum.command makro        # yürü, dön, geri gel
```

Dış kaynak depoları (Open Duck Playground, Open Duck Mini) ve kurulum ayrıntıları: [SETUP.md](SETUP.md),
[Çalıştırma](belgeler/Calistirma.md).

## Hedefler ve nerede oldukları

| Hedef | Durum | Kod | Belge |
| --- | --- | --- | --- |
| 1. Yürüme makrosunu açıklamak | ✅ 7/7 | `yuru_don_geri.py`, `duck_sim.py`, `sunum.py` | [Yürüme makrosu ve kontrol](belgeler/01_02_Yurume_ve_Kontrol.md), [Mimari analiz](belgeler/Yurume_Mimarisi_Analizi.md) |
| 2. Kontrol döngüsünü çıkarmak | ✅ 7/7 | `duck_sim.py`, `deneyler/kontrol_diyagrami.py` | [Kontrol ve algoritmalar](belgeler/Kontrol_ve_Algoritmalar.md), [Kontrol diyagramı](belgeler/diyagram/Microduck_Kontrol_Diyagrami.pdf) |
| 3. Yürüyüş stilleri ve koşma | 🟡 7/11 (koşma 0/4) | `microduck-bitirme/yuruyus_stilleri.py`, `subay-yuruyusu/`, `deneyler/stil_*`, `deneyler/kosma_*`, `moonwalk.py`, `robot_shuffle.py` | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md) |
| 4. 4 N itmeden toparlanma (IMU) | 🟡 8/10 (duruşta yanal 54/54, yürürken açık) | `itme-toparlama/`, `deneyler/toparlanma*`, `deneyler/imu_*` | [Kabul güncellemesi](belgeler/hoca-sunumu/Kabul_Guncellemesi.md) |
| Ek: düşüşten kalkma ve güzergâh | Kalkma 0/32, güzergâh çalışıyor | `deneyler/kalkma.py`, `deneyler/etkenli_rota.py`, `deneyler/parkur.py` | [Kalkma ve rota](belgeler/Kalkma_Rota_Gelistirme.md) |
| Ek: politika eğitimi (CPU PPO) | Pilot, varsayılana alınmadı | `egitim/` | [Model eğitimi](belgeler/Model_Egitimi.md), [Eğitim doğrulama](belgeler/Egitim_Dogrulama_Raporu.md) |

## Teknik rapor ve sunum

- [Teknik rapor (PDF)](belgeler/hoca-sunumu/Microduck_Teknik_Rapor.pdf) · [Word](belgeler/hoca-sunumu/Microduck_Teknik_Rapor.docx)
- [Sunum konuşması](belgeler/hoca-sunumu/Microduck_Sunum_Konusmasi.md) · [Canlı prova kanıtı](belgeler/hoca-sunumu/Canli_Prova_Kaniti.md)
- Ekranlı sunum: `./Microduck_Sunum.command`, kalkma ve rota sahneleri: `./Microduck_Arge_Sunum.command kalkma`

## Klasörler

| Klasör | İçerik |
| --- | --- |
| kök dizin | Çekirdek simülasyon (`duck_sim.py`), yürüme makrosu, danslar, sunum başlatıcıları |
| `deneyler/` | Kontrol, stil, koşma, IMU, toparlanma, kalkma ve güzergâh deneyleri; `dogrula.py` ve `kalkma_rota_dogrula.py` regresyon testleri |
| `itme-toparlama/` | 4 N itme toparlama denetleyicileri ve eğitimleri |
| `microduck-bitirme/` | Stil ölçümü, çizgi izleme ve sonuç paketi |
| `subay-yuruyusu/` | Tören (subay) adımı denemeleri |
| `egitim/` | CPU üzerinde PPO eğitimi |
| `sonuclar/` | Deneylerin ürettiği ölçümler, grafikler ve videolar |
| `belgeler/` | Raporlar, kabul denetimleri, diyagramlar; ekip içi çalışma notları `belgeler/proje-yonetimi/` altında |

## Testler

```bash
cd deneyler
~/duck-env/bin/python -m unittest dogrula kalkma_rota_dogrula
```

Lisans notları: [belgeler/06_Lisans.md](belgeler/06_Lisans.md).

# Microduck güncel kabul durumu

Bu belge üçüncü geliştirme denetimini izleyen 21 Aralık canlı prova güncellemesini kaydeder. Aynı 44 gereksinim eşit ağırlıklı. Yalnız ✅ tam puan getirir. Fiziksel kamera ile OMÜ LaTeX şablonu paydada yoktur.

| Denetim | ✅ | 🟡 | ❌ | Tamamlama | Esas kanıt |
| --- | ---: | ---: | ---: | ---: | --- |
| Başlangıç | 28 | 14 | 2 | %63,6 | [Başlangıç denetimi](belgeler/Baslangic_Denetimi.md) |
| İlk geliştirme | 35 | 7 | 2 | %79,5 | [Kabul denetimi](belgeler/Kabul_Denetimi.md), dal ucu `ef4a258` |
| İkinci geliştirme | 35 | 7 | 2 | %79,5 | [İkinci kabul](belgeler/Ikinci_Kabul_Denetimi.md), `38107d5` |
| Üçüncü geliştirme | 35 | 7 | 2 | %79,5 | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md), `gelistirme/ucuncu-kabul` |
| Mac canlı prova | 37 | 5 | 2 | **%84,1** | [44 satırın karşılaştırması](belgeler/hoca-sunumu/Kabul_Guncellemesi.md) |

| Alan | Başlangıç | İlk geliştirme | İkinci geliştirme | Üçüncü geliştirme | Mac canlı prova |
| --- | ---: | ---: | ---: | ---: | ---: |
| Yürüme makrosu | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| Kontrol sistemi | 6/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| Yürüyüş ve koşma | 6/11 | 7/11 | 7/11 | 7/11 | 7/11 |
| IMU ve 4 N | 5/10 | 7/10 | 7/10 | 7/10 | 8/10 |
| Ek gereksinimler | 4/9 | 7/9 | 7/9 | 7/9 | 8/9 |

### Çalışan davranış

- Yürü–dur–dön–geri, normal/yavaş/hızlı yürüyüş, dönüş ve durma. Hız modları aynı politikaya dayanır.
- Fizik açık iki stil prototipi ve Moonwalk, Thriller, seçmeli Robot Shuffle. Kullanıcı iki stili normal yürüyüşten belirgin biçimde ayırt edemedi. Görsel kabul açık.
- Duruşta yanal 4 N toparlanması, her iki yönde 54/54. Öne ve arkaya duruşta iki yönde de 0/54.
- Sanal çizgi takibi, doğrudan konum ve sentetik görüntü yöntemlerinde 27/27’şer koşu. Kaygan zemin, rüzgâr, kuvvet ve motor izleri mevcut.
- Altı otomatik regresyon ve 15 bölümlük penceresiz prova doğrulandı. Kullanıcı Mac’te 15 bölümü tamamladı ve kuvvet okunu gördü.

### Açık yedi kabul satırı

| No | Durum | Kanıt ve kalan iş |
| ---: | :---: | --- |
| 16 | 🟡 | Korumalı subay adayı ayakta 6/6. Canlı gözlemde normal yürüyüşten belirgin biçimde ayrılmadı. |
| 17 | 🟡 | Temkinli mizahi aday ayakta 4/4. Canlı gözlemde normal yürüyüşten belirgin biçimde ayrılmadı. |
| 20 | ❌ | Koşma 0/4. Üçüncü tur hibrit adayında 22 ms olan tek uçuş ölçüldü. |
| 25 | 🟡 | Kalan doğrulama koşma. Diğer hareketler fizik açıkken koşuldu. |
| 27 | 🟡 | Son kalibrasyon kör koşularda 349/384 erken algılama, 6/96 yanlış alarm ve 100 ms medyan gecikme verdi. Aktif kontrol döngüsüne alınmadı. |
| 29 | ❌ | Yeni momentum ve darbe süzgeci adayları dört yönlü yürüyüş hedefini geçmedi. |
| 39 | 🟡 | İki dış depoda genel lisans doğrulanamadı. |

Duruş sağ/sol 54/54 değeri simülasyon sonucudur. Kapsamı ve farklı tohum kümelerinin nasıl kıyaslandığını [deney kaydı](EXPERIMENTS.md) açıklar. Görevler [TASKS.md](TASKS.md) içinde.

Aktif çalışma ve görev devirleri [ortak ekip panosunda](TEAM_BOARD.md) izlenir. Pano durumları simülasyon kabul puanını kendi başına değiştirmez.

## Politika eğitimi ve pasif pencere güncellemesi

CPU PPO eğitimleri ve kör doğrulama [eğitim raporunda](belgeler/Egitim_Dogrulama_Raporu.md). Pilot politikalar varsayılan kontrolcüye alınmadı. Furkan'ın Mac Terminal'deki kırmızı küre testi pasif viewer yolunu doğruladı. Microduck’un 15 bölümü ve kuvvet oku [canlı provada](belgeler/hoca-sunumu/Canli_Prova_Kaniti.md) doğrulandı. Yürürken 4 N ve koşma pilotları kabulü geçmedi.

## Ek yetenek testleri

Düşüşten kalkma 0/23. Güzergâh deneyinde sentetik görüntü kontrolü kısa 8 m/s rüzgâr ve 2 N itme sonrasında 3/3’er döndü. 4 N güzergâh koşularında üç yöntemin tamamı düştü (9/9). Ek testler 44 ölçüte dahil değildir. [Teknik rapor ve kanıtlar](belgeler/hoca-sunumu/Microduck_Teknik_Rapor.md)

## Kalkma ve rota araştırma dalı

`gelistirme/kalkma-ve-rota` kod ve ölçüm commit’i `d261fe1`. 14 isimli diyagram XML ve çalışma zamanıyla doğrulandı. İki aktif kalkma adayı ve ayrı kabuk temas sahnesi sınandı. Son 32 koşuda kalkma yok, en iyi eğim 42,22°. Görüntü+arama görüş dışında 9/9 yeniden buldu, 5/9 çizgiye döndü. 3 N yanalda çizgi kontrolcüleri 27/27, 4 N’da dört yöntem 36/36 düştü. Önceki 37/44 (%84,1) kabul kararı geçerli. Araştırma canlı katman testi geçti, ayrı Mac ekran provası açık. [Sonuç raporu](belgeler/Kalkma_Rota_Gelistirme.md)

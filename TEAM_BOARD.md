# Ortak ekip görev panosu

Bu pano güncel çalışma kaydıdır. [TASKS.md](TASKS.md) teknik kartların kapsamını ve kabul ölçütlerini içerir. Furkan ve Sıla işleri ihtiyaca ve uygunluğa göre üstlenir, devreder veya birlikte yürütür. Üstlenme yalnız kayıttaki iş için geçerlidir.

| Kart | İş | Durum | Geçici üstlenme | Dal / PR | Dosya veya özellik kapsamı | Sıradaki adım |
| --- | --- | --- | --- | --- | --- | --- |
| MD-MOON | Moonwalk dans hareketi | Devam ediyor | Sıla | Mevcut dal panoya eklenmeyi bekliyor | Moonwalk. Kesin dosya listesi dal belirlenince eklenir. | Sıla'nın kullandığı dalı ve değişen dosyaları kayda geçir. Moonwalk'a dokunan diğer işleri onunla eşleştir. |
| MD-BAL | 4 N toparlanma | PPO eğitildi ve doğrulandı; kabul açık | — | gelistirme/egitim-politikasi | CPU PPO yürüyüş ve dört yön toparlanma | [Kör doğrulama](belgeler/Egitim_Dogrulama_Raporu.md) |
| MD-RUN | Gerçek koşma | PPO eğitildi; uçuş kabulü açık | — | gelistirme/egitim-politikasi | CPU PPO koşma ve uçuş ölçümleri | [Kör doğrulama](belgeler/Egitim_Dogrulama_Raporu.md) |
| MD-STYLE | Yürüyüş stilleri | Fizik doğrulandı. Görsel kabul açık | — | `gelistirme/stil-yeni` | Korumalı subay ve temkinli mizahi aday | [Canlı geri bildirim](belgeler/hoca-sunumu/Canli_Prova_Kaniti.md). Kullanıcı normal yürüyüşten belirgin fark görmedi. |
| MD-LIVE | Canlı simülasyon | Tamamlandı | — | `rapor/hoca-sunumu-2026-12-21` | Pasif 15 bölüm ve kuvvet oku | [Terminal ve kullanıcı gözlemi](belgeler/hoca-sunumu/Canli_Prova_Kaniti.md) |
| MD-IMU | IMU algılama | Kalibrasyon ve gölge test doğrulandı; aktif entegrasyon açık | — | gelistirme/imu-guvenlik | Zor negatif kalibrasyon ve çevrim içi gölge testi | [Bağımsız IMU testi](belgeler/Egitim_Dogrulama_Raporu.md#imu-emniyet-eşiği) |
| MD-QA | Regresyon doğrulaması | Tamamlandı | — | `gelistirme/ucuncu-kabul` | Regresyon ve 15 bölümün yeniden çalıştırılması | [Kurulum ve tekrar](SETUP.md#üçüncü-deney-paketini-yeniden-çalıştırma) |
| MD-AUD | 44 ölçüt denetimi | %84,1 güncellendi | — | `rapor/hoca-sunumu-2026-12-21` | 37/44, canlı prova ile iki ölçüt tamamlandı | [Kabul tablosu](belgeler/hoca-sunumu/Kabul_Guncellemesi.md) |
| MD-EXTRA | Düşüşten kalkma ve güzergâha dönüş testi | Deney ve rapor tamamlandı | — | `rapor/hoca-sunumu-2026-12-21` | Ölçüm betiği, 24 kalkma ve 45 güzergâh koşusu | [Protokol](belgeler/hoca-sunumu/Ek_Test_Protokolu.md) · [Sonuçlar](sonuclar/hoca-ek/) |
| MD-GETUP | Aktif düşüş sonrası kalkma | İki aday denendi, A/B/C açık | — | `gelistirme/kalkma-ve-rota` | Ayrı temas sahnesi ve eklem hedefleri | [32 doğrulama](belgeler/Kalkma_Rota_Gelistirme.md#2-düşüş-sonrası-kalkma) |
| MD-ROUTE | Dış etkilerde çizgi izleme | 540 koşu tamamlandı. 3–4 N ve canlı ekran açık | — | `gelistirme/kalkma-ve-rota` | Ayrı rota çalıştırıcısı ve aktif arama | [Sonuçlar](belgeler/Kalkma_Rota_Gelistirme.md#3-dış-etkenlerde-çizgi-izleme) |
| MD-DIAG | 14 motorlu kontrol diyagramı | XML ve ONNX ile doğrulandı | — | `gelistirme/kalkma-ve-rota` | PNG, PDF ve aktüatör doğrulaması | [PDF](belgeler/diyagram/Microduck_Kontrol_Diyagrami.pdf) |
| MD-LIC | Dış varlık lisansları | Kaynaklar tarandı; genel lisans açık | — | `gelistirme/ucuncu-kabul` | Resmî HEAD ve lisans dosyaları | [Lisans kanıtı](belgeler/06_Lisans.md#üçüncü-denetim) |

## İş yaşam döngüsü

1. **Açık → Devam ediyor.** Güncel panoyu çek. Kart satırını güncelle veya yeni kart aç. Kendi adını, aday dalın adını, dokunacağın dosyaları ve çıkış ölçütünü ekle. Pano değişikliğini belge dalına kısa bir PR ile gönder. Aynı kartı iki kişi üstlenmek isterse ekip önce kapsamı böler veya birlikte çalışma biçimini belirler.
2. **Bekliyor.** Engeli, bir sonraki adımı ve varsa ortak dosya çakışmasını yaz. Devirde commit, çalışma durumu ve deney kanıtını kayda ekle. İşi üstlenen değişebilir.
3. **İncelemede.** Aday PR'ı, commit'i, test komutunu ve sonuçları kayda bağla. Ekipten diğer kişi veya ekipçe seçilen inceleyen, adayın çalışan sürüme etkisini kontrol eder.
4. **Tamamlandı.** İlgili PR veya commit'i ve kanıtı yaz. Ortak belgeler güncellenince geçici üstlenme kapanır. Tarihsel kayıt işin kimin üstünde olduğunu gösterir.

## Kapatma kontrolü

- Her görev sonunda bu pano ve [CURRENT_STATUS.md](CURRENT_STATUS.md) güncellenir. Kabul puanı etkilenmediyse bunu sonuç kaydında belirt. Kalan iş veya doğrulanmamış davranış kısmi olarak kalır.
- Değişikliğe göre [DECISION_LOG.md](DECISION_LOG.md), [EXPERIMENTS.md](EXPERIMENTS.md), [MODEL_INVENTORY.md](MODEL_INVENTORY.md), [ARCHITECTURE.md](ARCHITECTURE.md) ve [SETUP.md](SETUP.md) içinde etkilenen bölümleri güncelle. Test kanıtı ve belge değişiklikleri ilgili PR'larda birbirine bağlanır.
- Birden fazla pano PR'ı varsa önce birleşen güncellemeden sonra diğer dalı güncelle. Aynı satırda iki düzenleme varsa güncel kapsamı ekipçe uzlaştır; diğer kartları koru.

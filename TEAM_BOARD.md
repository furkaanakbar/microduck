# Ortak ekip görev panosu

Bu pano güncel çalışma kaydıdır. [TASKS.md](TASKS.md) teknik kartların kapsamını ve kabul ölçütlerini içerir. Furkan ve Sıla işleri ihtiyaca ve uygunluğa göre üstlenir, devreder veya birlikte yürütür. Üstlenme yalnız kayıttaki iş için geçerlidir.

| Kart | İş | Durum | Geçici üstlenme | Dal / PR | Dosya veya özellik kapsamı | Sıradaki adım |
| --- | --- | --- | --- | --- | --- | --- |
| MD-MOON | Moonwalk dans hareketi | Devam ediyor | Sıla | Mevcut dal panoya eklenmeyi bekliyor | Moonwalk. Kesin dosya listesi dal belirlenince eklenir. | Sıla'nın kullandığı dalı ve değişen dosyaları kayda geçir. Moonwalk'a dokunan diğer işleri onunla eşleştir. |
| MD-BAL | 4 N toparlanma | Dört yön test edildi; kabul açık | — | `gelistirme/4n-yeni` | Kütle merkezi itkisi ve darbe süzgeci | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md#4-n-toparlanma) |
| MD-RUN | Gerçek koşma | İki profil test edildi; kabul açık | — | `gelistirme/kosma-yeni` | Uçuş ve temastan tetiklenen hibrit profil | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md#koşma) |
| MD-STYLE | Yürüyüş stilleri | Fizik doğrulandı; görsel onay bekliyor | — | `gelistirme/stil-yeni` | Korumalı subay ve temkinli mizahi aday | [Karşılaştırmalar](belgeler/Ucuncu_Kabul_Denetimi.md#stiller) |
| MD-LIVE | Canlı simülasyon | 15 penceresiz bölüm doğrulandı; canlı açık | — | `gelistirme/sunum-yeni` | Fizik adımında ok ve CoreGraphics tanısı | [Mac provası](belgeler/Canli_Sunum_Teshisi.md#üçüncü-paket-prova-kaydı) |
| MD-IMU | IMU algılama | Algılama doğrulandı; entegrasyon açık | — | `gelistirme/imu-yeni` | Nedensel özellikler ve model birleştirme | [IMU kıyası](belgeler/Ucuncu_Kabul_Denetimi.md#imu) |
| MD-QA | Regresyon doğrulaması | Tamamlandı | — | `gelistirme/ucuncu-kabul` | Regresyon ve 15 bölümün yeniden çalıştırılması | [Kurulum ve tekrar](SETUP.md#üçüncü-deney-paketini-yeniden-çalıştırma) |
| MD-AUD | 44 ölçüt denetimi | Tamamlandı | — | `gelistirme/ucuncu-kabul` | 35/44 üçüncü denetim kaydı | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md) |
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

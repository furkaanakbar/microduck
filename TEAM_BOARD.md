# Ortak ekip görev panosu

Bu pano güncel çalışma kaydıdır. [TASKS.md](TASKS.md) teknik kartların kapsamını ve kabul ölçütlerini içerir. Furkan ve Sıla işleri ihtiyaca ve uygunluğa göre üstlenir, devreder veya birlikte yürütür. Üstlenme yalnız kayıttaki iş için geçerlidir.

| Kart | İş | Durum | Geçici üstlenme | Dal / PR | Dosya veya özellik kapsamı | Sıradaki adım |
| --- | --- | --- | --- | --- | --- | --- |
| MD-MOON | Moonwalk dans hareketi | Devam ediyor | Sıla | Mevcut dal panoya eklenmeyi bekliyor | Moonwalk. Kesin dosya listesi dal belirlenince eklenir. | Sıla'nın kullandığı dalı ve değişen dosyaları kayda geçir. Moonwalk'a dokunan diğer işleri onunla eşleştir. |
| MD-BAL | 4 N toparlanma | Açık | — | — | Denge adayı ve ilgili deney çıktıları | Dört yönlü eşlenmiş deney kartı |
| MD-RUN | Gerçek koşma | Açık | — | — | Koşma profili, temas ve uçuş izleri | Koşma kabul kartı |
| MD-STYLE | Yürüyüş stilleri | Açık | — | — | Stil adayları ve karşılaştırma medyası | Görsel ve fiziksel kabul kartı |
| MD-LIVE | Canlı simülasyon | Açık | — | — | Başlatıcı ve Mac görüntüleme | Fiziksel ekranda prova |
| MD-IMU | IMU algılama | Açık | — | — | Algılama, gecikme ve hata ölçümü | Bağımsız ölçümler |
| MD-QA | Regresyon doğrulaması | Açık | — | — | İncelemeye alınacak aday commit ve test kanıtı | Bir aday PR olduğunda başlat |
| MD-AUD | 44 ölçüt denetimi | Açık | — | — | Yeni kabul tablosu ve kanıt bağlantıları | Kabul ölçütü yeni kanıtla değişirse başlat |
| MD-LIC | Dış varlık lisansları | Açık | — | — | Lisans kayıtları ve dış varlık envanteri | Kaynak bazında belgeyi doğrula |

## İş yaşam döngüsü

1. **Açık → Devam ediyor.** Güncel panoyu çek. Kart satırını güncelle veya yeni kart aç. Kendi adını, aday dalın adını, dokunacağın dosyaları ve çıkış ölçütünü ekle. Pano değişikliğini belge dalına kısa bir PR ile gönder. Aynı kartı iki kişi üstlenmek isterse ekip önce kapsamı böler veya birlikte çalışma biçimini belirler.
2. **Bekliyor.** Engeli, bir sonraki adımı ve varsa ortak dosya çakışmasını yaz. Devirde commit, çalışma durumu ve deney kanıtını kayda ekle. İşi üstlenen değişebilir.
3. **İncelemede.** Aday PR'ı, commit'i, test komutunu ve sonuçları kayda bağla. Ekipten diğer kişi veya ekipçe seçilen inceleyen, adayın çalışan sürüme etkisini kontrol eder.
4. **Tamamlandı.** İlgili PR veya commit'i ve kanıtı yaz. Ortak belgeler güncellenince geçici üstlenme kapanır. Tarihsel kayıt işin kimin üstünde olduğunu gösterir.

## Kapatma kontrolü

- Her görev sonunda bu pano ve [CURRENT_STATUS.md](CURRENT_STATUS.md) güncellenir. Kabul puanı etkilenmediyse bunu sonuç kaydında belirt. Kalan iş veya doğrulanmamış davranış kısmi olarak kalır.
- Değişikliğe göre [DECISION_LOG.md](DECISION_LOG.md), [EXPERIMENTS.md](EXPERIMENTS.md), [MODEL_INVENTORY.md](MODEL_INVENTORY.md), [ARCHITECTURE.md](ARCHITECTURE.md) ve [SETUP.md](SETUP.md) içinde etkilenen bölümleri güncelle. Test kanıtı ve belge değişiklikleri ilgili PR'larda birbirine bağlanır.
- Birden fazla pano PR'ı varsa önce birleşen güncellemeden sonra diğer dalı güncelle. Aynı satırda iki düzenleme varsa güncel kapsamı ekipçe uzlaştır; diğer kartları koru.

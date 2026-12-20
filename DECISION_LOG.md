# Teknik karar kaydı

| Karar | Durum | Gerekçe ve kanıt | Yeniden ele alma koşulu |
| --- | --- | --- | --- |
| Open Duck Mini v2, Playground ve MuJoCo | Geçerli | [Proje bağlamı](PROJECT_CONTEXT.md) ve ölçülen 14 motorlu simülasyon. | Ekip veya danışman platform değişikliği istediğinde. |
| Hazır ONNX temel yürüyüşte kullanılacak | Geçerli | Politika ortak taban. Kaynak ONNX, PRM ve kaynak commit’leri [envanterde](MODEL_INVENTORY.md). | Yeni politika aynı kabul ve gerileme setlerinde kanıtlandığında. |
| 4 N / 1 s / 3 s ve düşme ölçütü korunacak | Geçerli | Denetimler arasında aynı şartlar. Kuvvet yönü vektörün gittiği taraf olarak raporlanır. | Yeni protokol ekipçe kararlaştırılırsa sonuçları ayrı seri olarak sakla. |
| Duruşta kanıtlanmış yanal kontrol saklanacak | Geçerli | Ayak açıklığı ve açı geri beslemesi sağ/sol 54/54. Öne/arkaya açık. | Aday dört yönde bağımsız teste girip yanal sonucu koruduğunda. |
| Capture Point, temas torku, faz ve acil komut adayları varsayılan olmaz | Deneysel | İkinci geliştirmedeki faz adayı yürüyüşte dört yönde de 0/54. Acil komut aramasında seçim kümesi yürüyüş için temel politikayı seçti. [Sonuçlar](belgeler/Ikinci_Kabul_Denetimi.md). | Belirgin ve tekrarlanabilir iyileşme ile 2 N / 3 N gerileme kontrolü sağlandığında. |
| Stil adayları ve koşma etiketleri ayrı tutulacak | Geçerli | Aday stiller görüntü onayı bekliyor. Ayakta kalan tek destek profili uçuş koşulunu geçmedi. | Kullanıcı stil onayı veya bağımsız koşma kabulü kaydedildiğinde. |
| IMU algılama modeli kontrolcüden ayrı tutulacak | Geçerli | Pencere modeli ilk 250 ms’de 209/288 isabetli, 79 kaçırdı. [IMU kanıtı](sonuclar/ikinci/imu_zaman_test.csv). | Gecikme ve hata ölçümleri kabul edilip entegrasyon ayrı test edildiğinde. |
| Canlı ve penceresiz sunum ayrı doğrulanacak | Geçerli | CoreGraphics hatası boş modelde de tekrarlandı. [Canlı teşhis](belgeler/Canli_Sunum_Teshisi.md). | Mac oturumunda fizik penceresi ve kuvvet oku gözlendiğinde. |
| Üçüncü taraf lisans kanıtları varlık bazında tutulacak | Geçerli | Playground ve referans üreteci depo lisansı belirsiz. [Lisans kaydı](belgeler/06_Lisans.md). | Resmî lisans veya varlık yetkisi doğrulandığında. |
| Bağımsız işler, ayrı dal ve çıktı alanında yürütülecek | Geçerli | Geliştirme, aday doğrulama ve kabul raporu aynı izlenen çıktıları yazabilir. [Devir kuralları](HANDOFF.md). | Ortak alanların değişimi için ekip çalışma şekli güncellendiğinde. |
| Görevler geçici olarak üstlenilecek ve ortak belgeler her kapanışta güncellenecek | Geçerli | Furkan ve Sıla her alanda geliştirme yapabilir. Durum, kapsam, aday dalı ve kanıt [ortak panoda](TEAM_BOARD.md) tutulur. | Çakışan işlerde ekip dosya kapsamını veya çalışma sırasını birlikte güncellediğinde. |
| Üçüncü tur adayları deneysel kalacak | Geçerli | İki yürüyüş toparlanma adayı hedefi geçmedi. Koşma tekrarlanan uçuşla doğrulanmadı. IMU tespiti arttı, yanlış alarm ve aktif entegrasyon kontrolü açık. [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md). | Yeni aday aynı testlerde kabul sağladığında veya ilgili görsel/canlı kullanıcı doğrulaması kayda geçtiğinde. |

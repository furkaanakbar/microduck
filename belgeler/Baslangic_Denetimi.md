# Microduck Teknik Denetimi · 20 Aralık 2026

**Karar. Dört ana madde birlikte tam karşılanmıyor.** Yürüme makrosu ve motor döngüsü kanıtlandı. Kontrol mimarisi ve çevre deneyleri çalışıyor, çevreye özgü motor karşılaştırmasının kapsamı sınırlı. İki stil prototipi fizik açıkken hareket ediyor. Koşma ve iki yönlü 4 N toparlanma kabul hedefi sağlanmadı.

Kapsam, mevcut kod ve kanıtların denetimidir. Fiziksel kamera entegrasyonu ve OMÜ LaTeX şablonu hariçtir. Rapor ve kanıt arşivi bu denetimde yeni oluşturuldu. Ürün kodu değiştirilmedi, GitHub'a yazılmadı. Simülasyon yeniden çalıştırmaları geçici kopyalara ve ayrı çıktı dizinlerine yazdı.

## Kanıt ve ölçüm kuralları

- ✅ Tamamlandı ve test edildi. Dokümantasyon maddelerinde, içerik ilgili kaynak ve gözlenen çalışma ile çapraz kontrol edildi.
- 🟡 Kısmen tamamlandı veya doğrulanmadı.
- ❌ Tamamlanmadı. Açık kabul hedefini karşılamayan bir deney de bu sınıftadır.
- Bölüm ve genel oran, ✅ sayısının ilgili bölümün gereksinim sayısına bölünmesidir. Her tablo satırı bir gereksinimdir ve eşit ağırlıklıdır. Durum sütununda 🟡 ve ❌ tamamlama puanı getirmez. Bu oran bir yürüyüş başarı oranı veya hocanın notu değildir.
- Dosya adıyla belirtilen mevcut kanıtlar yerel proje köküne, GitHub README ve moonwalk kanıtları uzak kopyaya, yeni yeniden çalıştırma dosyaları denetim kanıt arşivine aittir.

### Kaynaklar ve yeniden çalıştırmalar

| Alan | Gözlenen kanıt |
| --- | --- |
| Yerel Git | ~/duck-proje çalışma ağacı temiz, HEAD ve yerel origin/main 2f9de74. Yerel takip referansı eski. |
| Uzak Git | GitHub main 57ea322. Ayrı geçici kopyada commit ağacı incelendi. 09a17f4 README ekliyor, 57ea322 moonwalk.py ekliyor. Uzak main 10 izlenen dosya içeriyor. |
| Yerel teslim paketi | Microduck_Bitirme_Teslim.zip açıldı. Başlangıç Git bundle 1e74a980 doğrulandı. Mevcut ölçüm ve stil dosyaları uzak main ağacında yer almıyor. |
| Kaynak ve veri bütünlüğü | Proje dizini, ana yerel depo ve uzak kopyadan 36 Python dosya örneği sözdizimi denetiminden geçti. Aynı kaynağın farklı kopyaları bu sayıya dahil. Proje dizinindeki 52 CSV satır yapısı, 15 PNG, 1 GIF ve 13 NPZ okunabildi. Bu denetimler özellik başarısı olarak sayılmadı. |
| Yeniden çalıştırıldı | 7 motor kayıt koşulu, 300 çevre koşusu, 84 stil koşusu, 28 hız koşusu ve 3 yüksek adım hız tekrarı, 6 çizgi koşusu, 18 IMU koşusu, 1.134 ve 648 itme doğrulama koşusu, 80 itmesiz geçiş, beş penceresiz demo, yürü–dön–geri gel, önceki ayak ve motor ölçümleri. |
| Yeniden üretilebilirlik | İlk itme tohumu 1.134 satırın tamamında ayrıştırılmış değerler arşivle aynı. İkinci tohum 648 satır ve 80 itmesiz geçiş dosyası bayt düzeyinde aynı. Döngü, stil, hız ve çizgi karşılaştırma dosyalarının denetlenen sürümleri arşivle eşleşti. |
| Denenemeyenler | MuJoCo canlı pencere denemesi sinyal 6 ile sonlandı. Ayrı offscreen testi CGLError «invalid CoreGraphics connection» döndürdü. Ekran, tuş ve pencere geçişleri onaylanmadı. GitHub Issues/PR ve ekip erişim kayıtları bu oturumda doğrulanamadı. Eğitim aramaları baştan koşulmadı. Kayıtlı adayların iki doğrulama seti tekrar çalıştırıldı. |

## 1. Yürüme makrosu ve döngüsel motor hareketleri

| Gereksinim | Durum | İlgili dosya | Test sonucu | Eksikler | Yapılması gerekenler |
| --- | --- | --- | --- | --- | --- |
| Üst düzey makronun çalışma mantığı | ✅ | yuru_don_geri.py · main; GitHub README.md | İleri git, dur, dön ve dönüş aşamaları tamamlandı. Son konum başlangıçtan 7 cm uzakta. | — | — |
| Kullanılan algoritmanın belirlenmesi | ✅ | duck_sim.py · _policy_tick; mujoco_infer.py · get_obs | Makro sıralı koşul döngüleri kullanır. 180° aşaması kalan açıya göre oransal ve sınırlı dönüş komutu üretir. Motor katmanı 50 Hz ONNX çıkarımı ve konum hedefleri kullanır. | — | — |
| Algoritma ve kontrol sistemi ilişkisi | ✅ | 01_02_Yurume_ve_Kontrol.md; kontrol_sistemi.mmd | Makro ölçülen konum ve yönle karar verir. Politika sensör geri beslemesiyle hedef açı üretir, MuJoCo aktüatörleri fiziği ilerletir. | — | — |
| Pekiştirmeli öğrenme modelinin görevi | ✅ | BEST_WALK_ONNX_2.onnx; duck_sim.py; Playground runner.py ve joystick.py | Hazır politika gözlemden 14 motor için eylem üretir. Playground eğitim altyapısında PPO ve taklit ödülü var. | Kullanılan ONNX dosyasının kesin eğitim koşulları veya checkpoint kökeni doğrulanmadı. | Model manifestinde kaynak ve bilinen eğitim kökenini ayrı belirt. |
| Motor adları, görevleri, açıları ve hareket zamanlaması | ✅ | XML aktüatörleri; GitHub README motor tablosu; v15.csv | 14 aktüatör adı modelle eşleşti. Aşağıda bir döngünün açı uçları ve fazları verildi. Aktüatör hedefleri tek politika adımında birlikte güncelleniyor. | — | — |
| Döngüsel motor grafikleri | ✅ | yuruyus_olcum.py; motor_dongusu.png | 14 motorda hedef ve ölçülen açı aynı döngü penceresinde yeniden üretildi. | — | — |
| Yürüme döngüsü dokümantasyonu | ✅ | 01_02_Yurume_ve_Kontrol.md; yuruyus_ozeti.json | 27 örnek, 0,54 s referans dönemi. On saniyede 125 sol, 121 sağ, 254 çift destek ve 0 temassız örnek. | — | — |

Yürüyüşün zamanlamasını sinüs ve kosinüs faz işareti verir. İncelenen çıkarımda referansın tüm eklem vektörü gözleme eklenmiyor. Üretilen hedef, nötr konuma ölçeklenmiş politika eylemi eklenerek oluşur. Bu akış yürüyüş politikasının açıklamasıdır. Yüksek adım, mizahi stil ve toparlanma denemeleri Microduck tarafında eklenen katmanlardır.

## 2. Yürüme kontrol sistemi

| Gereksinim | Durum | İlgili dosya | Test sonucu | Eksikler | Yapılması gerekenler |
| --- | --- | --- | --- | --- | --- |
| Yürüme kontrol sisteminin çıkarılması | ✅ | duck_sim.py · step/_policy_tick; mujoco_infer.py | Komut, gözlem, eylem, hedef açı ve fizik adımı doğrulandı. Kontrol 50 Hz, fizik 500 Hz. | — | — |
| Blok diyagramı | ✅ | diyagram/kontrol_sistemi.mmd; uzak README.md | Diyagram veri akışı kaynak kodla karşılaştırıldı. | — | — |
| Sensörler, motorlar ve geri besleme | ✅ | open_duck_mini_v2.xml; mujoco_infer.py · get_obs; itme_ani.mmd | Gyro, ivmeölçer, eklem durumu ve ayak teması gözlemde. Aktüatör çıkışı ve tekrar ölçüm şemada. | — | — |
| Gerçek motor isimli detaylı diyagram | ✅ | kontrol_sistemi.mmd; uzak README motor tablosu | Şemadaki 14 isim ve gruplar çalışma zamanı aktüatör listesiyle eşleşiyor. | — | — |
| Değişen çevre koşullarında motor hareketleri | 🟡 | motor-karsilastirma; yuruyus_olcum.py; yeni cevre_motor.csv | Düz, dönüş ve itme ölçümleri tekrarlandı. Denetimde kaygan zemin ve rüzgâr dahil 6 koşulda motor ölçümü eklendi. | Kaygan zemin ve rüzgâr için motor izi tek başlangıca dayanıyor. Toplu tarama hareket ölçüyor, motor izi kaydetmiyor. | Aynı faz ve birkaç başlangıçta tüm koşulların motor farklarını raporla. |
| Normal, kaygan, rüzgâr ve dış kuvvet deneyleri | ✅ | microduck_gorsel_deney.py · dene; yeni cevre.csv | 12 sahne koşulu ve 48 kuvvet kombinasyonu, beşer başlangıçla toplam 300 koşu. Etkin normal/kaygan temas sürtünmesi 0,60/0,15 ölçüldü. | — | — |
| Sapma, denge kaybı ve düşme sınırı | ✅ | cevre.csv; itme_kor_test.csv | Normal zeminde iki yönde 2,5 N'da 0/5 düşme, 3 N'da 5/5 düşme. Kaygan zeminde iki yönde 2,5 N'da 1/5, 3 N'da 4/5 düşme. | Sınır, bu başlangıçlar ve 0,5 N tarama aralığı için geçerli. Görsel deney yükseklik, toparlanma deneyi yükseklik veya eğim eşiği kullanıyor. | Sunum ve kabul testinde iki tanımı ayrı göster. |

Beş başlangıçta gözlenen en büyük yanal sapma normal zeminde **8,80–15,27 cm**, kaygan zeminde **4,11–13,24 cm**, durgun hava kontrolünde **9,35–15,61 cm**, +8 m/s yanal havada **53,91–61,48 cm**, 2 N itmede **24,85–34,35 cm**. Bu senaryolarda beşer koşu ayakta tamamlandı. Görsel +4 N senaryosunda beş koşunun beşi düştü.

Yeni tek başlangıçlı motor izinde, 3–10 s ortak penceresindeki en büyük hedef açı RMS farkları kaygan zemin ile normale karşı **head_yaw 1,06°**, +8 m/s rüzgâr ile durgun havaya karşı **right_hip_pitch 1,42°**, 2 N itme ile normale karşı **right_hip_pitch 0,89°**. Bunlar hedef farklarıdır. Belirli bir motorun sapmaya neden olduğunu göstermez.

## 3. Yeni yürüyüş türleri ve hareket kazanımları

| Gereksinim | Durum | İlgili dosya | Test sonucu | Eksikler | Yapılması gerekenler |
| --- | --- | --- | --- | --- | --- |
| Normal yürüyüş | ✅ | duck_sim.py; demo.py; v15.csv | Hazır ONNX ile 10 s düz koşu tamamlandı. İlk ve son kayıt arasındaki ileri fark 0,923 m. | — | — |
| Subay yürüyüşü | 🟡 | microduck_toren_yuruyusu.py · Yuruyus; stil_itme.csv | Faz ve ayak Jacobian düzeltmesi uygulanıyor. İtmesiz 4/4 ayakta. 2 N'da yön başına 1/4 ayakta ve 0/4 toparlanma. | Anıtkabir referansındaki belirgin ileri uzanma ve taban duruşu fizik açıkken doğrulanmadı. | Hedef pozları ve basış açılarını ölçülebilir kabul ölçütlerine bağla. |
| Şener Şen tarzı yürüyüş | 🟡 | yuruyus_stilleri.py · Mizahi; stil_hedef_sapmasi.csv | 0,91 tempo, 9 mm ileri ve 14 mm kaldırma hedefi üzerine faza bağlı baş hareketi var. İtmesiz 4/4 ayakta. | Prototipin istenen yürüyüşe görsel benzerliğini doğrulayan referans ölçümü yok. | Referans sahne veya pozlarla zaman ve açı karşılaştırması yap. |
| Yavaş yürüyüş | ✅ | yuruyus_olcum.py · v10/v05; duck_sim.py · step | 0,10 m/s komutu yaklaşık 0,312 m/10 s ilerledi. 0,05 m/s komutu belirgin ilerleme üretmedi. | Ayrı bir yürüyüş modeli geliştirilmedi. | 0,10 m/s komutunu yavaş demo, 0,05'i eşik gözlemi olarak etiketle. |
| Hızlı yürüyüş | ✅ | hiz_ve_kosma.csv; demo.py · hizli | Normal politikada 0,15 m/s komut ve 1,40 tempo, üç doğrulamada 0,109–0,111 m/s gerçekleşen ilerleme. Yüksek adım üç koşuda 0,154–0,156 m/s. | İlk sonuç hız/tempo ayarı. İkinci sonuç itme duyarlılığı yüksek ayrı stil. | Demo etiketlerinde bu farkı belirt. |
| Koşma | ❌ | yuruyus_stilleri.py · trial; hiz_ve_kosma.csv | 28 hız koşusunda en uzun temassız örnek 2 ms. Tekrar eden 20 ms uçuş gözlenmedi. Modellenen tork bazı koşullarda 3,23 Nm sınırına ulaştı. | Çalışan koşma kontrolcüsü yok. | Uçuş, ileri ilerleme, temas ve tork kabul ölçütleriyle ayrı koşma deneyi kur. |
| Dönme | ✅ | yuru_don_geri.py; sol_donus.csv; sag_donus.csv | İki yönlü dönüş ölçüldü. Yürü–dön–geri makrosu başa 7 cm kala ayakta tamamlandı. | — | — |
| Durma | ✅ | duck_sim.py; yeni olcum-ek.log | Doğrusal hız sıfıra alındıktan sonraki 5 s yer değiştirme yaklaşık 2,43 cm. Pozisyon ayakta kaldı. | Bu bir sıfır hız komutu, tam konum tutma garantisi yok. | — |
| Makronun ve stildeki değişimin ayrımı | ✅ | Yuruyus._policy_tick; Mizahi._policy_tick; 04_Yeni_Yuruyusler.md | Subay ve mizahi yürüyüşte hedef açı, ayak hareketi veya baş ritmi değişiyor. Yavaşta vx, hızlı normalde vx ve tempo değişiyor. Ana ONNX ortak. | — | — |
| Yürüyüşler arası motor hareketi ve parametre karşılaştırması | 🟡 | stil_itme.csv; stil_hedef_sapmasi.csv; 04_Yeni_Yuruyusler.md | Tempo, ayak yüksekliği ve baş açı aralığı karşılaştırıldı. | Stillerin 14 motor için aynı faza hizalı tam zaman grafikleri yok. | Normal, subay ve mizahi stili aynı fasılalı motor grafiğine ekle. |
| Her hareketin MuJoCo doğrulaması | 🟡 | demo.py; stil_itme.csv; hiz_ve_kosma.csv | Beş demo modu penceresiz çalıştı. Koşma için pozitif test sonucu çıkmadı. | Koşma ve canlı ekran provası eksik. | Koşma kabul testini ve Mac'te ekran provasını tamamla. |

Yeni GitHub eklemesi olan **Moonwalk ve Thriller** listelenen sekiz hareketin dışında değerlendirildi. Her ikisi de uzak main'deki kodla fizik yürüyüşü başlamadan AttributeError verdi. moonwalk.py içindeki hareket fonksiyonu sim.dance_offsets okuyor. Aynı dalın DuckSim sınıfı bu alanı tanımlamıyor ve 14 bacak/gövde ofsetini motor hedeflerine ekleyen bir yol içermiyor. Bu örnekler çalışır demo veya tamamlanmış yürüyüş kredisi almadı.

## 4. IMU ve 4 N itme sonrası toparlanma

| Gereksinim | Durum | İlgili dosya | Test sonucu | Eksikler | Yapılması gerekenler |
| --- | --- | --- | --- | --- | --- |
| IMU, gyro ve ivmeölçer kullanımı | ✅ | mujoco_infer.py · get_obs; microduck_toparlanma_egitimi.py · hareket | Hazır politika ve deneysel katman ölçümleri kullanıyor. Sensör vektörleri yeniden kaydedildi. | Kaydedilen ivme değerinin bir bölümü aşağıda açıklanan +1,3 ofsetinden etkilenebilir. | Ham ve politika girdisi ivmesini ayrı kaydet. |
| Denge kaybının algılanması | 🟡 | microduck_son_adim_egitimi.py · YanAdim.step; itme_bitirme.py · observed | Deneysel eşik roll, gyro ve yanal hızı birleştiriyor. Düşme gözlemi 60° veya 0,10 m eşiğiyle çalışıyor. | Aday simulator gövde yönelimi ve ayak temasından da yararlanıyor. IMU'dan bağımsız kestirim başarısı ve yanlış tetikleme oranı ölçülmedi. | Politika tetiklenmesini IMU ölçümleriyle ayrı doğrula ve olay olarak kaydet. |
| Aktif toparlanma mekanizması | 🟡 | YanAdim.step / _policy_tick; itme_secilen_*.npz | Yanal hız, geçici ileri yavaşlama ve faz/temas tabanlı ayak desteği deneyde motor hedeflerini değiştiriyor. | Seçilen .npz adayları ana DuckSim veya sunum başlatıcısına bağlanmadı. | Kabulü geçen aday için ayrı kontrolcü seçeneği oluştur. |
| Yürürken iki yönde 4 N ayakta kalma ve toparlanma | ❌ | itme_kor_test.csv; itme_tekrar.csv | Aday sağa 0/54 ayakta ve 0/54 toparlanma. Sola 10/54 ayakta ve 6/54 toparlanma. Yön başına %90 hedefine ulaşılmadı. | Sağ yön başarısız. Sol yönde iyileşme kararlı tekrara dönüşmedi. | Üretim kabulünden önce iki yönde ayrı başarı eşiğini karşıla. |
| Süre, yön ve uygulama noktasının belirlenmesi | ✅ | itme_bitirme.py · observed; microduck_gorsel_deney.py · dene | 4 N, 1,00 s programlanan süre, başlangıç yönüne dik sabit yatay dünya vektörü. Kuvvet gövdenin kütle merkezine xfrc_applied ile uygulanıyor. | Erken düşmelerde deneme ve uygulama erken kesiliyor. | Kayıtta hedef süre ve fiili uygulama süresini ayrı göster. |
| Farklı yönlerde 4 N testleri | ✅ | itme_ek_dogrulama.py; itme_tekrar.csv | İki yanal yön, iki başlangıç tohumu ve tohum başına 27 faz yeniden koşuldu. | Önden/arkadan 4 N bu yanal hedefe dahil edilmedi. | — |
| İtme okunun MuJoCo ekranında gösterimi | 🟡 | microduck_gorsel_deney.py · DeneyGorunumu.guncelle | MjvScene testinde 150–199. adımda bir itme oku, öncesi ve sonrasında sıfır. Rüzgârda üç ok. | Yerel canlı pencere denemesi çalışmadı. Ok geometrisi testini gerçek ekran provası tamamlamalı. | Ekranlı Mac oturumunda oku ve sapma yazısını göster. |
| İtme öncesi ve sonrası sensör kaydı | ✅ | microduck_4N_imu.py · dene; microduck_4N_imu_izleri.csv | 18 koşuda 50 Hz gyro, ivme, temas, motor hedefi ve uygulanan kuvvet tekrar kaydedildi. | Son adayın itme_iz.csv serisi kuvvet başlangıcından sonra başlıyor. Ön faz tam izi önceki IMU protokolünde var. | Aday denetiminde de aynı ön pencereyi sakla. |
| Toparlanma süresi ve düşme eşiği | 🟡 | itme_bitirme.py · observed; microduck_4N_imu_ozet.csv | Yükseklik 0,10 m ve/veya 60° eşiği ile düşme zamanı ölçülüyor. Adayın başarısı kuvvet sonrası 3 s pencerenin son 1 saniyesinde değerlendiriliyor. | İlk kararlı toparlanma anı ayrı olay olarak ölçülmüyor. sure_s çoğu başarıda 4 s gözlem süresi. | İlk süreklilik penceresinin tamamlandığı zamanı ayrı alan olarak kaydet. |
| Tekrarlanabilir doğrulama | ✅ | itme_bitirme.py; itme_ek_dogrulama.py; iki doğrulama CSV'si | 1.134 + 648 sonuç yeniden üretildi. Faz ve çıktı karşılaştırmaları arşivle eşleşti. | Denetim mevcut simülasyon ve deterministik başlangıç tohumlarıyla sınırlı. | — |

Ek teknik bulgu. Playground get_accelerometer, sensör belleğine bakan bir NumPy dilimi döndürüyor. get_obs içindeki +1,3 eklemesi bu belleği de değiştiriyor. Bu denetimde get_obs öncesi ve sonrası [1,3, 0, 0] farkı doğrudan ölçüldü. Politika giriş kalibrasyonu ayrı tutulduğunda ham ölçüm etiketinin doğruluğu da korunabilir. Bu bulgu 4 N başarısızlığının nedeni olarak doğrulanmadı.

### Tekrar üretilen toparlanma sonuçları

İki tohum birleştirildi. Her hücre **toparlanan/toplam**. Sola ve sağa terimleri kuvvetin gittiği yönü gösterir. Ayakta kalmak, son pencerenin hız ve eğim koşulunu tek başına sağlamaz.

| Komut | Kuvvet | Orijinal sağa | Aday sağa | Orijinal sola | Aday sola |
| --- | ---: | ---: | ---: | ---: | ---: |
| Yürüyüş 0,15 m/s | 2 N | 54/54 | 54/54 | 54/54 | 54/54 |
| Yürüyüş 0,15 m/s | 3 N | 0/54 | 30/54 | 2/54 | 49/54 |
| Yürüyüş 0,15 m/s | 4 N | 0/54 | 0/54 | 0/54 | 6/54 |
| Sıfır hız | 2 N | 54/54 | 54/54 | 54/54 | 54/54 |
| Sıfır hız | 3 N | 54/54 | 54/54 | 0/54 | 54/54 |
| Sıfır hız | 4 N | 54/54 | 54/54 | 0/54 | 39/54 |

Yürürken ve sağa 4 N uygulanan aday koşularının tamamı, kuvvet başlangıcından **0,62–1,14 s** sonra düşme eşiğine ulaştı. Sola itmede 10 koşu ayakta kaldı, 6 koşu toparlanma ölçütünü karşıladı. 54 koşuda yön başına %90 için en az 49 toparlanma gerekiyor.

## Ek gereksinimler

| Gereksinim | Durum | İlgili dosya | Test sonucu | Eksikler | Yapılması gerekenler |
| --- | --- | --- | --- | --- | --- |
| Çizgi izleme sistemi | ✅ | cizgi_izleme.py · image/command/trial; cizgi_ozet.csv | Üç simülasyon başlangıcında RMS hata 1,95–2,81 cm. Düz komut kontrolünde 7,08–11,39 cm. Altı senaryo yürütüldü. | — | — |
| Kamera kullanılmadan simülasyonda çizgi izleme | 🟡 | cizgi_izleme.py | Fiziksel kamera ve OpenGL görüntüsü gerekmiyor. Kod sanal kamera benzeri ışınlarla gri görüntü üretiyor ve izleme o görüntüyü kullanıyor. | Sanal kamera veya piksel hesabı içermeyen ayrı kontrol modu bulunmadı. | Hoca bunu kastediyorsa çizgi mesafesi ve yönü kullanan doğrudan geometrik bir mod ekle. |
| MuJoCo açık kaynak ve lisans doğrulaması | ✅ | Resmî MuJoCo LICENSE; yerel 3.17.0 dist-info LICENSE | İki lisans dosyasında Apache 2.0 doğrulandı. | — | — |
| Kullanılan projeler ve modellerin dokümantasyonu | 🟡 | 06_Lisans.md; README; başlangıç Git bundle | MuJoCo, Open Duck Mini, Playground, referans oluşturucu ve ONNX kaynağı belirli. Mini v2 lisans dosyası da Apache 2.0. | Playground ve referans üreteci depo geneli lisansı ile referans katsayı dosyasına özel kapsam doğrulanmadı. ONNX eğitim kökeni eksik. | Sürüm, dosya hash'i, model kökeni ve lisans durumu için bağımlılık manifesti tamamla. |
| Yürüyüş çeşitlerinin teknik dokümantasyonu | 🟡 | 01_02_Yurume_ve_Kontrol.md; 04_Yeni_Yuruyusler.md | Yürüyüş türleri, stil ayarları, motor sınırları ve koşma taraması kayıtlı. | Stillerin referans benzerliği ve faza hizalı tüm motor grafikleri eksik. | Yürüyüş pasaportlarını ortak ölçütler ve grafiklerle tamamla. |
| Kontrol sistemi diyagramları | ✅ | kontrol_sistemi.mmd; itme_ani.mmd; uzak README.md | Motor grupları, politika ve geri besleme zinciri kaynakla eşleşti. | — | — |
| Deney grafikleri ve tablolar | ✅ | olcum/; motor_dongusu.png; itme_egim_motor.png; toparlanma_orani.png; cizgi_demo.png | Grafik dosyaları açıldı, ilgili sayısal sonuçlar tekrar üretildi. | — | — |
| GitHub dosyaları ve çalıştırma talimatları | 🟡 | Uzak main 57ea322; yerel Microduck_Bitirme_Teslim.zip | GitHub'da çekirdek kod, ekran başlatıcısı, mimari README ve başarısız dans betiği var. | Uzakta yeni stil ve itme kaynakları, seçilen ağırlıklar, grafikleri üreten deney paketi ve kapsamlı yeniden kurulum tarifi eksik. | Çalışan ve lisans kapsamı belirli dosyaları ayrı dalda yayımla. Temiz klonda tekrar üret. |
| Bütün deneylerin canlı sunum hazırlığı | 🟡 | Microduck_Sunum.command; demo.py; yeni ekran.log ve olcum-ek.log | Bash sözdizimi geçti. Başlatıcı yürü–dön–geri ve altı çevre senaryosunu kapsıyor. Beş stil/çizgi modu penceresiz denendi. | Birleşik başlatıcıda yeni stiller, çizgi ve aday karşılaştırması yok. Canlı pencere, klavye ve geçiş sırası doğrulanmadı. | Kapsamı doğru etiketlenmiş tek demo sırasını Mac ekranında baştan sona prova et. |

Resmî kaynaklar [MuJoCo LICENSE](https://github.com/google-deepmind/mujoco/blob/main/LICENSE), [Open Duck Mini v2 LICENSE](https://github.com/apirrone/Open_Duck_Mini/blob/v2/LICENSE), [Open Duck Playground](https://github.com/apirrone/Open_Duck_Playground) ve [Open Duck Reference Motion Generator](https://github.com/apirrone/Open_Duck_reference_motion_generator).

## Sonuç

### 1. Hocanın dört maddesi tamamen karşılandı mı?

Hayır. Birinci madde tüm alt gereksinimlerle doğrulandı. İkinci maddenin mimarisi ve, simülasyon sınırları içinde, çevre senaryoları çalışıyor. Çevre koşullarındaki ayrıntılı motor karşılaştırması daha fazla başlangıçla doğrulanmalı. Üçüncü maddede koşma ve stillerin görsel kabulü, dördüncü maddede yürürken iki yönlü 4 N hedefi açık.

### 2 ve 3. Madde ve genel tamamlanma oranları

| Bölüm | ✅ | 🟡 | ❌ | Tamamlanma |
| --- | ---: | ---: | ---: | ---: |
| 1. Yürüme makrosu ve döngüsel motor hareketleri | 7 | 0 | 0 | %100,0 |
| 2. Yürüme kontrol sistemi | 6 | 1 | 0 | %85,7 |
| 3. Yeni yürüyüş türleri ve hareket kazanımları | 6 | 4 | 1 | %54,5 |
| 4. IMU ve 4 N itme sonrası toparlanma | 5 | 4 | 1 | %50,0 |
| Ek gereksinimler | 4 | 5 | 0 | %44,4 |
| Genel | 28 | 14 | 2 | %63,6 |

### 4. Gerçekten çalışan özellikler

Normal, yavaş, hızlı yürüyüş, dönüş, durma ve normal makro sayısal sonuç verdi. Subay esinli yüksek adım ile Şener Şen esinli mizahi prototip fizik açıkken çalışıyor. Normal zemin, kaygan zemin, rüzgâr ve yanal itme koşuları yeniden üretildi. Sanal kamera senaryosunda çizgi izleme çalıştı. 2 N yanal itmede doğrulama setinin tüm koşuları toparlandı. 3 N'da deneysel katman orijinale göre daha fazla toparlanma sağladı.

### 5. Eksik veya başarısız özellikler

Koşma, 4 N'da iki yönlü güvenilir toparlanma, iki stilin hedef görsel benzerliği, kamera görüntüsü hesaplamadan çizgi izleme ve GitHub'daki dans betiklerinin çalışması. Canlı ekran doğrulaması ve deneysel kontrolün ana betiğe entegrasyonu da açık. Yeni kontrolcünün gelecekte başarılı olacağı bu denetimden çıkarılamaz.

### 6. Eksik dokümantasyon

Stiller arası faza hizalı 14 motor grafikleri, ortak düşme eşiği ve ayrı toparlanma zamanı tanımı, ham ve kalibre IMU kayıt ayrımı, bağımlılık ve model manifesti, güncel ve temiz klonda doğrulanmış çalıştırma talimatı ile canlı demo doğrulama kaydı.

### 7. Bugün hocaya ne gösterilebilir?

Doğrulanmış sayısal sonuçlar ve grafikler üzerinden yürü–dön–geri, normal ve kaygan zemin, rüzgâr, 2 N itme, 4 N’da düşme ve sınırlı toparlanma, normal/hızlı/yüksek adım/mizahi yürüyüş ve sanal çizgi izleme gösterilebilir. Mac'te canlı pencere için bir prova gerekiyor. Sunumda 4 N itme gösterisi bir başarısızlık ve ölçüm karşılaştırması olarak etiketlenmeli. Koşma ve GitHub'daki iki dans çalışır demo listesine alınmamalı.

### 8. Teknik kapanış sırası

1. GitHub ve yerel deney paketinin sürümlerini eşleştir. Temel yürüyüşü değiştirmeden Mac'te 7 aşamalı gösteriyi, yeni stil betiklerini ve kuvvet okunu prova et.
2. 4 N kabul ölçümünü tekleştir. Ham IMU'yu ayır, fiilen uygulanan kuvvet süresini ve toparlanma olayını kaydet. Sağ yöndeki 0/54 sonucuna odaklanarak destek ayağı ve salınım fazı tabanlı bir kontrolcü geliştir. İki yönde %90, 2–3 N gerileme ve itmesiz geçiş testleriyle kabulü tekrar değerlendir.
3. Subay ve mizahi yürüyüşleri referans pozlar ve eş faz motor grafikleriyle doğrula. Koşma için 20 ms uçuş, süreklilik, ileri ilerleme ve denge ölçütleri olan ayrı bir kontrol deneyi yürüt.
4. Sanal kamera hesabı olmadan çizgi izleme şartı varsa doğrudan simülasyon geometrisi modunu ekle. Lisans ve model manifestini doğrulanabilen bilgilerle tamamla.
5. Kabulü geçen kodu, test kayıtlarını, diyagramları ve çalıştırma adımlarını aynı GitHub sürümüne bağla. Temiz klonda ve canlı gösteride tekrar doğrula.

## Ek A · Bir yürüyüş döngüsünde ölçülen motor açıları

Zaman aralığı 4,40–4,94 s. Faz 0 ilk örnektir ve örnek aralığı 20 ms. Tablodaki uçlar ölçülen eklem açılarıdır. Donanım hareket limitleri ayrıca değerlendirilir.

| Motor | Temel görev | En düşük (°) | Faz | En yüksek (°) | Faz |
| --- | --- | ---: | ---: | ---: | ---: |
| left_hip_yaw | Bacak yönelimi | -0.86 | 11 | 3.69 | 2 |
| left_hip_roll | Yanal ağırlık aktarımı | -0.24 | 15 | 5.61 | 3 |
| left_hip_pitch | Bacağın ileri–geri hareketi | -47.10 | 3 | -34.42 | 19 |
| left_knee | Bacağın bükülmesi ve açılması | 70.77 | 8 | 86.06 | 15 |
| left_ankle | Ayak bileği ve taban yönelimi | -43.48 | 15 | -29.44 | 7 |
| neck_pitch | Boyun eğimi | 9.11 | 7 | 10.91 | 26 |
| head_pitch | Baş eğimi | -4.94 | 5 | 2.49 | 12 |
| head_yaw | Başın yatay yönü | -9.63 | 9 | 6.09 | 22 |
| head_roll | Başın yana eğimi | -5.68 | 14 | 1.76 | 22 |
| right_hip_yaw | Bacak yönelimi | -1.16 | 7 | 0.50 | 1 |
| right_hip_roll | Yanal ağırlık aktarımı | -7.30 | 17 | -2.72 | 0 |
| right_hip_pitch | Bacağın ileri–geri hareketi | 36.63 | 7 | 48.09 | 16 |
| right_knee | Bacağın bükülmesi ve açılması | 71.49 | 22 | 87.45 | 1 |
| right_ankle | Ayak bileği ve taban yönelimi | -43.32 | 4 | -28.99 | 20 |

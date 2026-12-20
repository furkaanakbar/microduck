# Microduck · İkinci geliştirme kabulü

**%63,6 → %79,5 → %79,5 (35/44).** Aynı ölçütlerde 35 tamam, 7 kısmi, 2 eksik. Fiziksel kamera ve OMÜ şablonu kapsam dışında. Deneysel adaylar varsayılan kontrolcüye alınmadı.

| Bölüm | İlk denetim | Önceki | Bu tur |
| --- | ---: | ---: | ---: |
| Yürüme makrosu | 7/7 | 7/7 | 7/7 |
| Kontrol sistemi | 6/7 | 7/7 | 7/7 |
| Yürüyüş ve koşma | 6/11 | 7/11 | 7/11 |
| IMU ve 4 N | 5/10 | 7/10 | 7/10 |
| Ek gereksinimler | 4/9 | 7/9 | 7/9 |

## 4 N toparlanma

Kuvvet gövde kütle merkezine 1 saniye uygulanır, önceki 3 saniyelik toparlanma sınırı korunur. Adaylar seçimde kullanılmamış iki tohum, yön başına 54 koşu ve eşlenmiş başlangıçlarla karşılaştırıldı.

| Mod | Kontrol | Öne | Arkaya | Sağa | Sola |
| --- | --- | ---: | ---: | ---: | ---: |
| Duruş | Önceki dayanak | 0/54 | 0/54 | 54/54 | 54/54 |
| Duruş | Faz / destek adayı | 0/54 | 0/54 | 54/54 | 54/54 |
| Duruş | %79,5 sürümündeki kontrol | 0/54 | 0/54 | 54/54 | 54/54 |
| Duruş | Acil komut / faz hızı adayı | 0/54 | 0/54 | 54/54 | 54/54 |
| Yürüyüş | Önceki dayanak | 0/54 | 0/54 | 0/54 | 9/54 |
| Yürüyüş | Faz / destek adayı | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş | %79,5 sürümündeki kontrol | 0/54 | 0/54 | 0/54 | 6/54 |
| Yürüyüş | Acil komut seçimi: temel politika | 0/54 | 0/54 | 0/54 | 0/54 |

Yürüyüşte acil komut taramasının ayrı seçim kümesi ayarlanmış bir komut profili seçmedi. O sütunda temel politika, eşlenmiş kör kümede kontrol olarak çalıştırıldı.

Faz adayında üç yaklaşım tarandı: gerçek temas merkezine göre Capture Point, dikey temas kuvvetleriyle hesaplanan basınç merkezine göre düzeltme ve kütle merkezine göre düzeltme. Hepsinde salınım ayağı hedefi ve destek ayağı ayrı güncellendi. İkinci aday geçici hız komutunu ve faz hızını değiştirdi. Bunlar mevcut hazır ONNX üzerinde arama deneyleridir. Hazır politika veya koşma için yeni bir RL modeli eğitilmedi.

| Yürüyüş gerileme kontrolü | %79,5 sağ / sol | Acil komut sağ / sol |
| --- | --- | --- |
| 2 N | 54/54 / 54/54 | 54/54 / 54/54 |
| 3 N | 24/54 / 50/54 | 0/54 / 3/54 |

İlk 200 ms’de üç eşlenmiş yürüme fazında Capture Point, destek konveks zarfının dışında öne/arkaya/sağa/sola sırasıyla 26/30, 27/30, 26/30, 26/30 örnekte kaldı. Simülasyon robot kütlesi 2.107 kg. Motor hedef hız sınırı 5.24 rad/s. Doyum örnekleri 3,23 Nm sınırına ulaştı. Duruşun ilk 200 ms’sindeki öne/arkaya düşüşlerde aynı tork doyumu görülmedi. Temas ölçümü ile modelin öngördüğü yakalama noktası, ayak yerleşimi ve yetersiz toparlanma adımını incelemek için kullanıldı. Bunlar tek başına düşüşün kesin nedenini kanıtlamaz.

Hazır ONNX, faz, iki temas biti, IMU, eklemler, komut ve önceki eylemleri alır. Temas poligonu, dünya kütle merkezi ve kütle merkezinin hızı doğrudan girdiler arasında yer almaz. Politika her 20 ms’de konum hedefi üretir. Deneyler temas değiştiren toparlanma adımının gerekli olabileceğini gösteriyor. Öne/arkaya duruşta yalnızca mevcut destek üzerindeki açı düzeltmesi başarı vermedi.

[Destek zarfı ve tork grafiği](../sonuclar/ikinci/destek_poligon.png) · [Faz sonuçları](../sonuclar/ikinci/faz_test.csv) · [Acil komut ve gerileme sonuçları](../sonuclar/ikinci/komut_test.csv)

## Koşma ve yürüyüş stilleri

| Çalışma | Ayakta | Koşma kabulü | En uzun uçuş (ms) |
| --- | ---: | ---: | ---: |
| onceki | 2/4 | 0/4 | 16 |
| tek_destek | 4/4 | 0/4 | 2 |

Önceki denetimdeki 32 ms başka bir başlangıç kümesindeydi. Bu tabloda her iki profil aynı dört başlangıca girdi. Önceki profilde bir düşüş 1,756 s’de 60°’yi geçti. Sol kalça, sol ayak bileği ve sağ kalçada 3,23 Nm sınırına ulaşan torklar kaydedildi. Tek destekten itiş ve iniş geri beslemesi ayakta kalmayı iyileştirdi, uçuş ölçütünü karşılayamadı. Kalkış/iniş anları ve ayak kuvveti [500 Hz izde](../sonuclar/ikinci/kosma_iz.csv).

| Stil | Ayakta | İleri erişim sol / sağ (mm) | Ayak yüksekliği sol / sağ (mm) | Diz sol / sağ (°) | Tepe gövde eğimi medyanı (°) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 4/4 | 6.3 / 3.1 | 7.7 / 7.3 | 85.8 / 86.3 | 5.3 |
| Subay - onceki | 4/4 | 18.7 / 16.7 | 21.1 / 18.7 | 90.3 / 89.9 | 7.5 |
| Subay - aday | 4/4 | 22.3 / 19.6 | 18.0 / 16.0 | 90.2 / 90.1 | 9.3 |
| Mizahi - onceki | 4/4 | 8.9 / -6.1 | 12.1 / 9.3 | 89.7 / 88.9 | 8.7 |
| Mizahi - aday | 4/4 | 9.0 / -9.1 | 10.6 / 8.3 | 89.8 / 88.7 | 8.9 |

Subay adayında ileri erişim arttı, ayak yüksekliği azaldı. Mizahi adayda baş hareketi ve gövde ritmi değişti. Dört koşu ikisinde de ayakta geçti. Varsayılan stiller korunuyor ve görsel onay bekliyor.

[Subay animasyonu](../sonuclar/ikinci/subay_karsilastirma.gif) · [Şener Şen esintili animasyon](../sonuclar/ikinci/sener-sen_karsilastirma.gif) · [Subay videosu](../sonuclar/ikinci/subay_karsilastirma.avi) · [Şener Şen esintili video](../sonuclar/ikinci/sener-sen_karsilastirma.avi) · [Motor grafikleri](../sonuclar/ikinci/stil_motor.png)

## IMU algılama

Girdi ham jiroskop, ivmeölçer ve nominal faz/komut referansıdır. Kuvvet ve gövde eğimi değerlendirme etiketidir. Yanlış negatif, kuvvet başladıktan sonraki ilk 250 ms’de tespit olmamasıdır. Gecikme medyanı yalnız erken tespitlerde hesaplandı. Eğitim, eşik seçimi ve test farklı tohumlardadır. Algılayıcı deneyde kontrolcü komutlarına bağlı değildi.

| Algılayıcı | İtmesiz yanlış pozitif | 2 N tespit / kaçan | 4 N tespit / kaçan | 4 N medyan gecikme |
| --- | ---: | ---: | ---: | ---: |
| Faz artığı | 3/72 | 6 / 282 | 85 / 203 | 200 ms |
| Zaman pencereli model | 2/72 | 93 / 195 | 209 / 79 | 120 ms |

[Sensör, algılama ve motor zaman grafiği](../sonuclar/ikinci/imu_zaman_modeli.png) · [Bağımsız test CSV’si](../sonuclar/ikinci/imu_zaman_test.csv)

## Mac ve lisans

Boş MuJoCo modelinde görüntüleyici oluşturulurken CGLChoosePixelFormat bağlantı hatasını tekrar verdi. mjpython SIGABRT ile kapandı. 15 bölümlük canlı prova ve ekrandaki kuvvet oku henüz doğrulanmadı. İki resmî dış Git ağacında depo düzeyinde lisans dosyası bulunmadı.

[Canlı sunum tanısı ve yerel prova](Canli_Sunum_Teshisi.md) · [Lisans doğrulaması](06_Lisans.md)

## Aynı 44 gereksinim

| No | Gereksinim | İlk | %79,5 sürümü | Bu tur | Kanıt |
| ---: | --- | :---: | :---: | :---: | --- |
| 1 | Üst düzey makronun çalışma mantığı | ✅ | ✅ | ✅ | Yürü–dur–dön–geri makrosu 7 cm ile bitti. |
| 2 | Kullanılan algoritmanın belirlenmesi | ✅ | ✅ | ✅ | ONNX, faz ve sınırlı oransal yaw ayrı katmanlarda doğrulandı. |
| 3 | Algoritma ve kontrol sistemi ilişkisi | ✅ | ✅ | ✅ | Makro, hareket politikası ve konum aktüatör döngüsü ayrı belgelerde. |
| 4 | Pekiştirmeli öğrenme modelinin görevi | ✅ | ✅ | ✅ | Hazır model korundu. Deneysel artıklar ayrı; modelin eğitim checkpoint kaynağı bilinmiyor. |
| 5 | Motor adları, görevleri, açıları ve hareket zamanlaması | ✅ | ✅ | ✅ | 14 motor, XML eklemleri, motor yönleri ve faza göre ölçüm. |
| 6 | Döngüsel motor grafikleri | ✅ | ✅ | ✅ | stil_motor_faz.png ve zaman izleri yeniden üretildi. |
| 7 | Yürüme döngüsü dokümantasyonu | ✅ | ✅ | ✅ | 0,54 s referans, temas/gösterim ve motor fazı belgeleri mevcut. |
| 8 | Yürüme kontrol sisteminin çıkarılması | ✅ | ✅ | ✅ | 50 Hz politika, 500 Hz fizik ve sensör geri beslemesi doğrulandı. |
| 9 | Blok diyagramı | ✅ | ✅ | ✅ | Mermaid blok diyagramı hazır. |
| 10 | Sensörler, motorlar ve geri besleme | ✅ | ✅ | ✅ | Ham ve kalibre IMU ayrıldı, iki giriş regresyonla doğrulandı. |
| 11 | Gerçek motor isimli detaylı diyagram | ✅ | ✅ | ✅ | Motor isimleri ve aday geri besleme düğümleri belgeli. |
| 12 | Değişen çevre koşullarında motor hareketleri | 🟡 | ✅ | ✅ | 6 senaryo × 5 başlangıç. Ölçülen ve hedef açı RMS karşılaştırması. |
| 13 | Normal, kaygan, rüzgâr ve dış kuvvet deneyleri | ✅ | ✅ | ✅ | Başlangıç denetiminde 300 koşu raporlandı. 30 faz eşlemeli yeni koşunun ham verisi mevcut. |
| 14 | Sapma, denge kaybı ve düşme sınırı | ✅ | ✅ | ✅ | Önceki düşme zarfı ve yeni konum/eğim izleri korundu. |
| 15 | Normal yürüyüş | ✅ | ✅ | ✅ | Fizik açık normal yürüyüş 4/4 ve makro provası. |
| 16 | Subay yürüyüşü | 🟡 | 🟡 | 🟡 | Yeni aday dört koşuda ayakta. Erişim artarken tepe yükseklik azaldı. Kullanıcı görsel kabulü açık. |
| 17 | Şener Şen tarzı yürüyüş | 🟡 | 🟡 | 🟡 | Yeni baş ritmi ve kalça yanal hareketi, dört kararlı koşu. Kullanıcı görsel kabulü açık. |
| 18 | Yavaş yürüyüş | ✅ | ✅ | ✅ | 0,10 m/s komut, dört ayrı deney. Ayrı öğrenilmiş model yok. |
| 19 | Hızlı yürüyüş | ✅ | ✅ | ✅ | Tempo 1,40 ile dört ayrı normal yürüyüş, dört ayakta. |
| 20 | Koşma | ❌ | ❌ | ❌ | Tek destekli aday 4/4 ayakta, 20 ms uçuş 0/4. Koşma kabulü açık. |
| 21 | Dönme | ✅ | ✅ | ✅ | Sol/sağ dönüş ve 180 derece makro doğrulandı. |
| 22 | Durma | ✅ | ✅ | ✅ | Gözlenen düşük ileri hız ile durma 4/4 ayakta. |
| 23 | Makronun ve stildeki değişimin ayrımı | ✅ | ✅ | ✅ | Faz/hız ayarı ile stil artık hedefleri ayrıldı. |
| 24 | Yürüyüşler arası motor hareketi ve parametre karşılaştırması | 🟡 | ✅ | ✅ | Aynı ayak basış fazına hizalanan 14 motorun hedef ve ölçüm izi. |
| 25 | Her hareketin MuJoCo doğrulaması | 🟡 | 🟡 | 🟡 | Eski hareketler korunuyor. Koşma geçmedi. |
| 26 | IMU, gyro ve ivmeölçer kullanımı | ✅ | ✅ | ✅ | Kalibrasyon politikaya veriliyor, ham ivme aynı kalıyor. |
| 27 | Denge kaybının algılanması | 🟡 | 🟡 | 🟡 | İtmesiz yanlış alarm 2/72. 4 N için ilk 250 ms’de 209/288 tespit. Canlı kontrolcüye bağlı değil. |
| 28 | Aktif toparlanma mekanizması | 🟡 | ✅ | ✅ | Deneysel aktif aday çalıştırılabiliyor. Ayrı seçenek olarak itme demosuna bağlandı. |
| 29 | Yürürken iki yönde 4 N ayakta kalma ve toparlanma | ❌ | ❌ | ❌ | Yeni adaylar eşlenmiş yürüyüş 4 N koşularında kabulü geçmedi. |
| 30 | Süre, yön ve uygulama noktasının belirlenmesi | ✅ | ✅ | ✅ | 4 N, 1 s, gövde kütle merkezi; fiilen uygulanan süre sütunu. |
| 31 | Farklı yönlerde 4 N testleri | ✅ | ✅ | ✅ | Dört eksen, iki hız ve ayrılmış başlangıç kümeleri. |
| 32 | İtme okunun MuJoCo ekranında gösterimi | 🟡 | 🟡 | 🟡 | Ok geometrisi regresyonu geçti. Mac pencere açılışında SIGABRT ve CGL hatası tekrarlandı. |
| 33 | İtme öncesi ve sonrası sensör kaydı | ✅ | ✅ | ✅ | Önceki ön/son IMU izi korundu, yeni eşlenmiş doğru ham veri eklendi. |
| 34 | Toparlanma süresi ve düşme eşiği | 🟡 | ✅ | ✅ | İlk sürekli kabul penceresinin tamamlanma zamanı ve düşme eşiği kayıtlı. |
| 35 | Tekrarlanabilir doğrulama | ✅ | ✅ | ✅ | Eğitim, seçim ve holdout tohumları kodda; aynı tohumlar adaylar arasında eşleştirildi. |
| 36 | Çizgi izleme sistemi | ✅ | ✅ | ✅ | Konum ve sentetik görüntü yolları ayrı doğrulandı. |
| 37 | Kamera kullanılmadan simülasyonda çizgi izleme | 🟡 | ✅ | ✅ | Gerçek ve sanal kameradan bağımsız konum modu, 27/27. |
| 38 | MuJoCo açık kaynak ve lisans doğrulaması | ✅ | ✅ | ✅ | MuJoCo resmî Apache 2.0 dosyası doğrulandı. |
| 39 | Kullanılan projeler ve modellerin dokümantasyonu | 🟡 | 🟡 | 🟡 | İki resmî HEAD ağacında depo geneli lisans sonucu belirsiz. Dosya başlıkları ayrıca kayıtlı. |
| 40 | Yürüyüş çeşitlerinin teknik dokümantasyonu | 🟡 | ✅ | ✅ | Stil parametreleri, frekans, ayak fazı, adım ve açı karşılaştırmaları belgeli. |
| 41 | Kontrol sistemi diyagramları | ✅ | ✅ | ✅ | Makro, kontrol ve itme akışı Mermaid ile belgeli. |
| 42 | Deney grafikleri ve tablolar | ✅ | ✅ | ✅ | Faz grafiği, çevre ısı haritası, IMU/parkur grafiği ve deney tabloları. |
| 43 | GitHub dosyaları ve çalıştırma talimatları | 🟡 | ✅ | ✅ | Geliştirme dalı GitHub'a gönderildi. Ayrı uzak klonda regressions ve başlatıcı çalıştı. |
| 44 | Bütün deneylerin canlı sunum hazırlığı | 🟡 | 🟡 | 🟡 | 15 bölümlük penceresiz prova mevcut. 15 bölüm ve ok için canlı Mac provası açık. |

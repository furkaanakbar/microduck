# Microduck · Geliştirme ve nihai kabul denetimi

Katı tamamlanma puanı %63,6 → **%79,5 (35/44)**. Her satır eşit ağırlıklıdır. Kısmi durumlara tamamlama puanı verilmez. Fiziksel kamera ve OMÜ şablonu kapsam dışı.

4 N iki yönlü yürüyüş kabulü ve gerçek koşma açık. Adaylar hazır ONNX'i değiştirmedi. GitHub ana dalına deneysel kontrol alınmadı.

## Bölüm karşılaştırması

| Bölüm | Önce | Sonra |
| --- | ---: | ---: |
| Makro | 7/7 | 7/7 |
| Kontrol | 6/7 | 7/7 |
| Yürüyüş ve koşma | 6/11 | 7/11 |
| IMU ve 4 N | 5/10 | 7/10 |
| Ek gereksinimler | 4/9 | 7/9 |

## 44 gereksinim

| No | Gereksinim | Önce | Sonra | Test veya kanıt |
| ---: | --- | :---: | :---: | --- |
| 1 | Üst düzey makronun çalışma mantığı | ✅ | ✅ | Yürü–dur–dön–geri makrosu 7 cm ile bitti. |
| 2 | Kullanılan algoritmanın belirlenmesi | ✅ | ✅ | ONNX, faz ve sınırlı oransal yaw ayrı katmanlarda doğrulandı. |
| 3 | Algoritma ve kontrol sistemi ilişkisi | ✅ | ✅ | Makro, hareket politikası ve konum aktüatör döngüsü ayrı belgelerde. |
| 4 | Pekiştirmeli öğrenme modelinin görevi | ✅ | ✅ | Hazır model korundu. Deneysel artıklar ayrı; modelin eğitim checkpoint kaynağı bilinmiyor. |
| 5 | Motor adları, görevleri, açıları ve hareket zamanlaması | ✅ | ✅ | 14 motor, XML eklemleri, motor yönleri ve faza göre ölçüm. |
| 6 | Döngüsel motor grafikleri | ✅ | ✅ | stil_motor_faz.png ve zaman izleri yeniden üretildi. |
| 7 | Yürüme döngüsü dokümantasyonu | ✅ | ✅ | 0,54 s referans, temas/gösterim ve motor fazı belgeleri mevcut. |
| 8 | Yürüme kontrol sisteminin çıkarılması | ✅ | ✅ | 50 Hz politika, 500 Hz fizik ve sensör geri beslemesi doğrulandı. |
| 9 | Blok diyagramı | ✅ | ✅ | Mermaid blok diyagramı hazır. |
| 10 | Sensörler, motorlar ve geri besleme | ✅ | ✅ | Ham ve kalibre IMU ayrıldı, iki giriş regresyonla doğrulandı. |
| 11 | Gerçek motor isimli detaylı diyagram | ✅ | ✅ | Motor isimleri ve aday geri besleme düğümleri belgeli. |
| 12 | Değişen çevre koşullarında motor hareketleri | 🟡 | ✅ | 6 senaryo × 5 başlangıç. Ölçülen ve hedef açı RMS karşılaştırması. |
| 13 | Normal, kaygan, rüzgâr ve dış kuvvet deneyleri | ✅ | ✅ | Başlangıç denetiminde 300 koşu raporlandı. 30 faz eşlemeli yeni koşunun ham verisi mevcut. |
| 14 | Sapma, denge kaybı ve düşme sınırı | ✅ | ✅ | Önceki düşme zarfı ve yeni konum/eğim izleri korundu. |
| 15 | Normal yürüyüş | ✅ | ✅ | Fizik açık normal yürüyüş 4/4 ve makro provası. |
| 16 | Subay yürüyüşü | 🟡 | 🟡 | 4/4 ayakta. Daha düz diz deneyi ileri uzanma ve taban yüksekliğini azalttı. İnsan referansı kabulü açık. |
| 17 | Şener Şen tarzı yürüyüş | 🟡 | 🟡 | 4/4 ayakta. Baş ve ayak hareketleri ayrık; dış görsel referans doğrulanmadı. |
| 18 | Yavaş yürüyüş | ✅ | ✅ | 0,10 m/s komut, dört ayrı deney. Ayrı öğrenilmiş model yok. |
| 19 | Hızlı yürüyüş | ✅ | ✅ | Tempo 1,40 ile dört ayrı normal yürüyüş, dört ayakta. |
| 20 | Koşma | ❌ | ❌ | Ayrı aktüatör itişi kısa uçuş üretti. Son doğrulama 0/4 ayakta. |
| 21 | Dönme | ✅ | ✅ | Sol/sağ dönüş ve 180 derece makro doğrulandı. |
| 22 | Durma | ✅ | ✅ | Gözlenen düşük ileri hız ile durma 4/4 ayakta. |
| 23 | Makronun ve stildeki değişimin ayrımı | ✅ | ✅ | Faz/hız ayarı ile stil artık hedefleri ayrıldı. |
| 24 | Yürüyüşler arası motor hareketi ve parametre karşılaştırması | 🟡 | ✅ | Aynı ayak basış fazına hizalanan 14 motorun hedef ve ölçüm izi. |
| 25 | Her hareketin MuJoCo doğrulaması | 🟡 | 🟡 | Koşma doğrulanmadı. Kalan yedi ana hareket fizik açıkken koşuldu. |
| 26 | IMU, gyro ve ivmeölçer kullanımı | ✅ | ✅ | Kalibrasyon politikaya veriliyor, ham ivme aynı kalıyor. |
| 27 | Denge kaybının algılanması | 🟡 | 🟡 | Model tabanlı ve IMU girdili algılama sınandı. IMU-only yanlış tetikleme deneyi açık. |
| 28 | Aktif toparlanma mekanizması | 🟡 | ✅ | Deneysel aktif aday çalıştırılabiliyor. Ayrı seçenek olarak itme demosuna bağlandı. |
| 29 | Yürürken iki yönde 4 N ayakta kalma ve toparlanma | ❌ | ❌ | Yürürken sağa ve sola %90 kabulü geçilmedi. Ayakta kalma ayrı sayıldı. |
| 30 | Süre, yön ve uygulama noktasının belirlenmesi | ✅ | ✅ | 4 N, 1 s, gövde kütle merkezi; fiilen uygulanan süre sütunu. |
| 31 | Farklı yönlerde 4 N testleri | ✅ | ✅ | Dört eksen, iki hız ve ayrılmış başlangıç kümeleri. |
| 32 | İtme okunun MuJoCo ekranında gösterimi | 🟡 | 🟡 | Dört yön için MjvScene oku birim testte doğrulandı; canlı ekran açılamadı. |
| 33 | İtme öncesi ve sonrası sensör kaydı | ✅ | ✅ | Önceki ön/son IMU izi korundu, yeni eşlenmiş doğru ham veri eklendi. |
| 34 | Toparlanma süresi ve düşme eşiği | 🟡 | ✅ | İlk sürekli kabul penceresinin tamamlanma zamanı ve düşme eşiği kayıtlı. |
| 35 | Tekrarlanabilir doğrulama | ✅ | ✅ | Eğitim, seçim ve holdout tohumları kodda; aynı tohumlar adaylar arasında eşleştirildi. |
| 36 | Çizgi izleme sistemi | ✅ | ✅ | Konum ve sentetik görüntü yolları ayrı doğrulandı. |
| 37 | Kamera kullanılmadan simülasyonda çizgi izleme | 🟡 | ✅ | Gerçek ve sanal kameradan bağımsız konum modu, 27/27. |
| 38 | MuJoCo açık kaynak ve lisans doğrulaması | ✅ | ✅ | MuJoCo resmî Apache 2.0 dosyası doğrulandı. |
| 39 | Kullanılan projeler ve modellerin dokümantasyonu | 🟡 | 🟡 | Model/katsayı hash'i ve revision kayıtlı; iki dış deponun genel lisansı doğrulanmadı. |
| 40 | Yürüyüş çeşitlerinin teknik dokümantasyonu | 🟡 | ✅ | Stil parametreleri, frekans, ayak fazı, adım ve açı karşılaştırmaları belgeli. |
| 41 | Kontrol sistemi diyagramları | ✅ | ✅ | Makro, kontrol ve itme akışı Mermaid ile belgeli. |
| 42 | Deney grafikleri ve tablolar | ✅ | ✅ | Faz grafiği, çevre ısı haritası, IMU/parkur grafiği ve deney tabloları. |
| 43 | GitHub dosyaları ve çalıştırma talimatları | 🟡 | ✅ | Geliştirme dalı GitHub'a gönderildi. Ayrı uzak klonda regressions ve başlatıcı çalıştı. |
| 44 | Bütün deneylerin canlı sunum hazırlığı | 🟡 | 🟡 | Tek giriş tüm senaryoları penceresiz koştu. Mac canlı pencere CG bağlantısı yüzünden doğrulanmadı. |

## 4 N ve gerileme kontrolleri

Hücreler toparlanan/toplam. Kuvvet yönü uygulama vektörüdür. Her satır 54 koşu/yön. İlk üç deney kümesi ile yön-duyarlı deney ayrı kör tohumlarla yapıldı. Kıyas için önceki artık aynı kör tohumlarda tekrar çalıştırıldı.

| Hız | Kontrol | Öne | Arkaya | Sağa | Sola |
| --- | --- | ---: | ---: | ---: | ---: |
| Duruş | Orijinal | 0/54 | 0/54 | 54/54 | 0/54 |
| Duruş | Önceki artık | 0/54 | 0/54 | 54/54 | 41/54 |
| Duruş | Yakalama noktası yaklaşımı | 0/54 | 0/54 | 54/54 | 0/54 |
| Duruş | Temas torku | 0/54 | 0/54 | 54/54 | 0/54 |
| Duruş | Aynalı ONNX | 0/54 | 0/54 | 0/54 | 54/54 |
| Duruş | Yön eğitimi · aynı tohumda önceki | 0/54 | 0/54 | 54/54 | 43/54 |
| Duruş | Yön eğitimi · yeni | 0/54 | 0/54 | 54/54 | 45/54 |
| Yürüyüş | Orijinal | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş | Önceki artık | 0/54 | 0/54 | 0/54 | 11/54 |
| Yürüyüş | Yakalama noktası yaklaşımı | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş | Temas torku | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş | Aynalı ONNX | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş | Yön eğitimi · aynı tohumda önceki | 0/54 | 0/54 | 0/54 | 7/54 |
| Yürüyüş | Yön eğitimi · yeni | 0/54 | 0/54 | 0/54 | 7/54 |
| Duruş | Ayak açıklığı ve açı geri beslemesi | 0/54 | 0/54 | 54/54 | 54/54 |

Yeni duruş kontrolcüsünde medyanlar:
- Sağa itmede kararlılık penceresi 1.00 s, tepe eğim 2.08°, tepe yanal sapma 2.58 cm.
- Sola itmede kararlılık penceresi 1.00 s, tepe eğim 5.67°, tepe yanal sapma 3.77 cm.

Aynalı ONNX duruşta başarı tarafını ters çevirdi. Bu müdahale, yön farkının sabit geometriden tek başına çıkmadığını ve hazır politika ile oluşturduğu başlangıç duruşunun etkili olduğunu gösteriyor. Motor başına tekil neden belirlenmedi.

Yöne duyarlı aday itmesiz yürüyüşte 54/54. Yürüyüşte 2 N sağı 54/54, solu 54/54.

| 3 N | Yön | Aynı tohumlarda önceki | Yeni |
| --- | --- | ---: | ---: |
| Duruş | sag | 54/54 | 54/54 |
| Duruş | sol | 54/54 | 54/54 |
| Yürüyüş | sag | 32/54 | 26/54 |
| Yürüyüş | sol | 49/54 | 49/54 |

Yöne duyarlı aday yürürken sağa 3 N gerileme kontrolünü geçemedi. Yanal 4 N duruş adayı aynı bekleme örneklerinde açı geri beslemesini sınadı ve yürüyüş kontrolüne uygulanmadı.

[Toparlanma grafiği](../sonuclar/toparlanma_karsilastirma.png) · [Eşlenmiş ham IMU, eğim ve sapma](../sonuclar/eslesmis_imu_profili.csv) · [Yön deneyinin tüm satırları](../sonuclar/yon_toparlanma.csv)

## Yürüyüş, koşma ve parkur

| Hareket | Ayakta | Medyan gerçekleşen ileri hız (m/s) | En uzun uçuş (ms) |
| --- | ---: | ---: | ---: |
| normal | 4/4 | 0.089 | 0 |
| yavas | 4/4 | 0.030 | 0 |
| hizli | 4/4 | 0.111 | 0 |
| subay | 4/4 | 0.156 | 0 |
| sener-sen | 4/4 | 0.084 | 0 |
| don | 4/4 | -0.012 | 0 |
| dur | 4/4 | 0.001 | 0 |
| subay_uzanma | 4/4 | 0.133 | 0 |
| kosma | 0/4 | 0.184 | 32 |

Koşma taramasında 18 aktüatör profili denendi. Seçilen dört doğrulama koşusu kararlı ve tekrarlanan uçuş ölçütünü geçmedi. Maksimum gözlenen tork 3,23 Nm. Uzanma prototipi diz açısını küçülttü ve önceki yüksek adımın erişim/yükseklik ölçümlerini geriletti. Bu nedenle eski subay varyantı ana stil seçeneğinde kaldı.

| Parkur | Yöntem | Geçti / toplam | Ortalama RMS sapma (cm) |
| --- | --- | ---: | ---: |
| duz | goruntu | 9/9 | 3.27 |
| duz | konum | 9/9 | 3.63 |
| egik | goruntu | 9/9 | 3.16 |
| egik | konum | 9/9 | 3.58 |
| viraj | goruntu | 9/9 | 2.52 |
| viraj | konum | 9/9 | 2.47 |

## Değişiklik ve teslim

- duck_sim.py ham IMU koruması ve dans motor artıklarını uygular. moonwalk.py penceresiz doğrulama sunar.
- deneyler/ altında dört yönlü itme, temas torku, aynalama, yöne duyarlı arama, duruş araması, stil ve koşma profilleri, çevre motoru, parkur, grafik ve regresyon çalıştırıcıları yer alır.
- sunum.py ve Microduck_Sunum.command ortak sunum girişidir. Altı otomatik regresyon ve 15 aşamalı penceresiz sunum tamamlandı.
- Model ve temel hareket kodları korunarak uzak main'den bir geliştirme dalı ayrıldı. Çalışma sırasında gelen 1dc8b56 ekip değişikliği normal Git merge ile birleştirildi. Robot Shuffle seçmeli gösterime eklendi ve penceresiz çalıştı. Force push kullanılmadı.
- Canlı GUI sonucu doğrulanmadı. mjpython dönüşü -6; bağımsız Renderer deneyi invalid CoreGraphics connection. Yerel Terminal otomasyonuna erişim kapalı.
- Dört ana hedefi kapatmak için yürürken 4 N kabulü, kararlı koşma ve stillerin hedef referans doğrulaması açık. Öğrenilen adaylar deney parametresi olarak tutuldu.

[Kurulum](Calistirma.md) · [Algoritmalar ve diyagramlar](Kontrol_ve_Algoritmalar.md) · [Lisans](06_Lisans.md)

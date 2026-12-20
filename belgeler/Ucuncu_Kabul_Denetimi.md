# Microduck · Üçüncü geliştirme kabulü

**%63,6 → %79,5 → %79,5 → %79,5 (35/44).** 35 tamam, 7 kısmi ve 2 eksik. Fiziksel kamera ve OMÜ şablonu kapsam dışında. Adaylar varsayılan kontrol akışına alınmadı.

## 4 N toparlanma

Kuvvet 1 s, toparlanma gözlemi 3 s. Gövde merkezine dört yönde kuvvet uygulandı. Her karşılaştırmada yön başına 54 eşlenmiş doğrulama koşusu var. İtki adayı kütle merkezi momentum farkından ölçülen zemin temas itkisinin payını çıkarır; sonra mevcut temasla bir destek ve bir salınım ayağı seçer. Dış kuvvet etiketini aday okumaz. Darbe süzgeci kısa temas sıçramalarına karşı son beş kontrol adımının ortancasını kullanır.

| Mod ve küme | Kontrol | Öne | Arkaya | Sağa | Sola | İtmesiz |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Duruş · İtki | Önceki kontrol | 0/54 | 0/54 | 54/54 | 54/54 | 54/54 |
| Duruş · İtki | Yeni aday | 0/54 | 0/54 | 54/54 | 54/54 | 54/54 |
| Duruş · Süzgeçli | Önceki kontrol | 0/54 | 0/54 | 54/54 | 54/54 | 54/54 |
| Duruş · Süzgeçli | Yeni aday | 0/54 | 0/54 | 54/54 | 54/54 | 54/54 |
| Yürüyüş · İtki | Önceki kontrol | 0/54 | 0/54 | 0/54 | 9/54 | 54/54 |
| Yürüyüş · İtki | Yeni aday | 0/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| Yürüyüş · Süzgeçli | Önceki kontrol | 0/54 | 0/54 | 0/54 | 7/54 | 54/54 |
| Yürüyüş · Süzgeçli | Yeni aday | 0/54 | 0/54 | 0/54 | 0/54 | 54/54 |

| Yürürken yanal gerileme | Model | 2 N sağ | 2 N sol | 3 N sağ | 3 N sol |
| --- | --- | ---: | ---: | ---: | ---: |
| İtki | referans | 54/54 | 54/54 | 28/54 | 50/54 |
| İtki | momentum | 0/54 | 0/54 | 0/54 | 0/54 |
| Süzgeçli | referans | 54/54 | 54/54 | 23/54 | 50/54 |
| Süzgeçli | momentum | 49/54 | 52/54 | 0/54 | 0/54 |

İlk adayda itmesiz yürüyüşte de sorun oluştu. 2 ms temas itkisinin kontrol penceresi içinde toplanmasına rağmen temas değişimindeki artık sıçraması eşik üstüne çıkabiliyor. Süzgeçli aday yeni başlangıçlarda itmesiz 54/54'e döndü, ancak 2 N ve 3 N'da referansa göre geriledi. İki adaydan hiçbiri yürürken 4 N kabulüne alınmadı.

[İtki ham ölçüm ve adaylar](../sonuclar/ucuncu/denge_ucuncu.csv) · [Süzgeçli ham ölçüm](../sonuclar/ucuncu/denge_darbe_suz/denge_ucuncu.csv) · [Ayar araması](../sonuclar/ucuncu/denge_checkpoint.json)

## Koşma

| Aday | Ayakta | Koşma kabulü | En uzun uçuş | 20 ms ve üzeri uçuş adedi |
| --- | ---: | ---: | ---: | ---: |
| Önceki profil, eşlenmiş | 0/4 | 0/4 | 34 ms | 1 |
| Uçuş adayı | 0/4 | 0/4 | 12 ms | 0 |
| Temas tetiklemeli hibrit | 0/4 | 0/4 | 22 ms | 1 |

500 Hz fizik izlendi. Bir uçuşun 20 ms geçmesi tek başına yeterli değildir. Üç uçuş, iki destek değişimi, hız, 7 s ayakta kalma ve eğim koşulları korundu. Hazır ONNX yeniden eğitilmedi. Bu profil aramaları ayrı ve küçük aday kümelerinden oluşuyor.

[Kalkış ve iniş izi](../sonuclar/ucuncu/kosma_ucus_izi.csv) · [Hibrit doğrulama](../sonuclar/ucuncu/kosma_hibrit_test.csv)

## Stiller

| Görsel seri | Model | Ayakta | Ayak yüksekliği sol / sağ (mm) | İleri erişim sol / sağ (mm) | Diz sol / sağ (°) | Adım sol / sağ (mm) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Korumalı subay | normal | 6/6 | 7.7 / 7.3 | 6.3 / 3.1 | 85.8 / 86.3 | 51.2 / 51.9 |
| Korumalı subay | onceki_aday | 6/6 | 17.6 / 15.9 | 22.3 / 20.5 | 90.0 / 90.0 | 83.7 / 82.3 |
| Korumalı subay | korumali | 6/6 | 17.4 / 16.7 | 24.2 / 23.8 | 89.9 / 90.3 | 79.0 / 87.4 |
| Temkinli mizahi | normal | 4/4 | 7.8 / 7.3 | 6.3 / 3.2 | 85.8 / 86.3 | 51.3 / 51.9 |
| Temkinli mizahi | onceki_aday | 4/4 | 9.2 / 7.8 | 7.1 / -8.7 | 89.5 / 88.7 | 47.2 / 42.4 |
| Temkinli mizahi | yeni_aday | 4/4 | 0.8 / 12.9 | 6.2 / -3.3 | 85.1 / 89.3 | 21.3 / 49.4 |

İlk subay ritim adayı doğrulamada ayakta kalamadı. Temkinli tekrar dört koşudan üçünü tamamladı. Üçüncü subay adayı, deneysel adım artışını gövde eğimine göre azaltır. Her iki karşılaştırmanın görsel kabulü açık.

[Subay videosu](../sonuclar/ucuncu/stil_korumali/subay_korumali.avi) · [Subay diz izi](../sonuclar/ucuncu/stil_korumali/motor.png) · [Mizahi video](../sonuclar/ucuncu/stil_temkinli/sener-sen_ritim.avi) · [Mizahi motor izi](../sonuclar/ucuncu/stil_temkinli/stil_ritim_motor.png)

## IMU

Modeller yalnız faz, komut bağlamı, ivmeölçer ve jiroskop geçmişini kullanır. Yeni özellikler kısa zaman değişimini, artığın enerjisini ve faz etkileşimini ekler. Birleşim iki sabit model skorunu ayrı seçim kümesinde ağırlıklandırır. Sonuçlar 250 ms penceresinde. Yanlış alarm sütunu itmesiz koşu düzeyindedir. Gecikme başarılı erken olaylardan hesaplandı. Bu sonuçlarla aktif kontrolcü entegrasyonu yapılmadı.

| Kör küme | Algılayıcı | 4 N tespit | Kaçan | İtmesiz yanlış alarm | Gecikme medyanı |
| --- | --- | ---: | ---: | ---: | ---: |
| A | zaman | 229/288 | 59 | 7/72 | 100 ms |
| A | yenilik | 261/288 | 27 | 9/72 | 100 ms |
| B | zaman | 219/288 | 69 | 4/72 | 100 ms |
| B | yenilik | 250/288 | 38 | 4/72 | 100 ms |
| B | birlesim | 222/288 | 66 | 3/72 | 120 ms |

[Faz ve yön içeren küme A](../sonuclar/ucuncu/imu_ucuncu.csv) · [Yeniden körlenen küme B](../sonuclar/ucuncu/imu_birlesim.csv)

## Canlı sunum ve lisans

Penceresiz **15/15** bölüm. Ok gözlemleri [27, 23, 33, 50] fizik/kontrol örneğinde doğrulandı. Boş model görüntüleyici çıkışı 1, mjpython denemesi -6. Canlı pencere kabulü ve gözle görülen ok açık. Playground ve referans üreteci genel lisansı doğrulanamadı.

[Mac Terminal doğrulaması](Canli_Sunum_Teshisi.md) · [Lisans ve kaynaklar](06_Lisans.md) · [Kontrol akışları](Aday_Kontrol_Akisi.md) · [Kurulum ve tekrar](../SETUP.md) · [Ölçüm grafiği](../sonuclar/ucuncu/kabul_ucuncu.png)

## 44 kabul ölçütü

| No | Gereksinim | Önceki durum | Bu tur | Kanıt |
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
| 12 | Değişen çevre koşullarında motor hareketleri | ✅ | ✅ | 6 senaryo × 5 başlangıç. Ölçülen ve hedef açı RMS karşılaştırması. |
| 13 | Normal, kaygan, rüzgâr ve dış kuvvet deneyleri | ✅ | ✅ | Başlangıç denetiminde 300 koşu raporlandı. 30 faz eşlemeli yeni koşunun ham verisi mevcut. |
| 14 | Sapma, denge kaybı ve düşme sınırı | ✅ | ✅ | Önceki düşme zarfı ve yeni konum/eğim izleri korundu. |
| 15 | Normal yürüyüş | ✅ | ✅ | Fizik açık normal yürüyüş 4/4 ve makro provası. |
| 16 | Subay yürüyüşü | 🟡 | 🟡 | Eğim korumalı subay adayı bağımsız 6/6 ayakta. Görsel onay açık. |
| 17 | Şener Şen tarzı yürüyüş | 🟡 | 🟡 | Yeni mizahi aday temkinli seride 4/4 ayakta. Görsel onay açık. |
| 18 | Yavaş yürüyüş | ✅ | ✅ | 0,10 m/s komut, dört ayrı deney. Ayrı öğrenilmiş model yok. |
| 19 | Hızlı yürüyüş | ✅ | ✅ | Tempo 1,40 ile dört ayrı normal yürüyüş, dört ayakta. |
| 20 | Koşma | ❌ | ❌ | Hibrit profil tek koşuda 22 ms uçuş üretti. Tam koşma kabulü 0/4. |
| 21 | Dönme | ✅ | ✅ | Sol/sağ dönüş ve 180 derece makro doğrulandı. |
| 22 | Durma | ✅ | ✅ | Gözlenen düşük ileri hız ile durma 4/4 ayakta. |
| 23 | Makronun ve stildeki değişimin ayrımı | ✅ | ✅ | Faz/hız ayarı ile stil artık hedefleri ayrıldı. |
| 24 | Yürüyüşler arası motor hareketi ve parametre karşılaştırması | ✅ | ✅ | Aynı ayak basış fazına hizalanan 14 motorun hedef ve ölçüm izi. |
| 25 | Her hareketin MuJoCo doğrulaması | 🟡 | 🟡 | Mevcut hareketler duruyor. Koşma kabulü açık. |
| 26 | IMU, gyro ve ivmeölçer kullanımı | ✅ | ✅ | Kalibrasyon politikaya veriliyor, ham ivme aynı kalıyor. |
| 27 | Denge kaybının algılanması | 🟡 | 🟡 | Yeni algılayıcı iki kör kümede tespiti artırdı. Yanlış alarm ve entegrasyon açık. |
| 28 | Aktif toparlanma mekanizması | ✅ | ✅ | Deneysel aktif aday çalıştırılabiliyor. Ayrı seçenek olarak itme demosuna bağlandı. |
| 29 | Yürürken iki yönde 4 N ayakta kalma ve toparlanma | ❌ | ❌ | İtki ve darbe süzgeci adayları ayrı test edildi. Dört yön yürüyüş hedefi açık. |
| 30 | Süre, yön ve uygulama noktasının belirlenmesi | ✅ | ✅ | 4 N, 1 s, gövde kütle merkezi; fiilen uygulanan süre sütunu. |
| 31 | Farklı yönlerde 4 N testleri | ✅ | ✅ | Dört eksen, iki hız ve ayrılmış başlangıç kümeleri. |
| 32 | İtme okunun MuJoCo ekranında gösterimi | 🟡 | 🟡 | Fizik sırasında dört yön arrow geometrisi doğrulandı. Canlı ekran açık. |
| 33 | İtme öncesi ve sonrası sensör kaydı | ✅ | ✅ | Önceki ön/son IMU izi korundu, yeni eşlenmiş doğru ham veri eklendi. |
| 34 | Toparlanma süresi ve düşme eşiği | ✅ | ✅ | İlk sürekli kabul penceresinin tamamlanma zamanı ve düşme eşiği kayıtlı. |
| 35 | Tekrarlanabilir doğrulama | ✅ | ✅ | Eğitim, seçim ve holdout tohumları kodda; aynı tohumlar adaylar arasında eşleştirildi. |
| 36 | Çizgi izleme sistemi | ✅ | ✅ | Konum ve sentetik görüntü yolları ayrı doğrulandı. |
| 37 | Kamera kullanılmadan simülasyonda çizgi izleme | ✅ | ✅ | Gerçek ve sanal kameradan bağımsız konum modu, 27/27. |
| 38 | MuJoCo açık kaynak ve lisans doğrulaması | ✅ | ✅ | MuJoCo resmî Apache 2.0 dosyası doğrulandı. |
| 39 | Kullanılan projeler ve modellerin dokümantasyonu | 🟡 | 🟡 | MuJoCo/Open Duck Mini v2 Apache 2.0. Diğer dış depoların genel lisansı açık. |
| 40 | Yürüyüş çeşitlerinin teknik dokümantasyonu | ✅ | ✅ | Stil parametreleri, frekans, ayak fazı, adım ve açı karşılaştırmaları belgeli. |
| 41 | Kontrol sistemi diyagramları | ✅ | ✅ | Makro, kontrol ve itme akışı Mermaid ile belgeli. |
| 42 | Deney grafikleri ve tablolar | ✅ | ✅ | Faz grafiği, çevre ısı haritası, IMU/parkur grafiği ve deney tabloları. |
| 43 | GitHub dosyaları ve çalıştırma talimatları | ✅ | ✅ | Geliştirme dalı GitHub'a gönderildi. Ayrı uzak klonda regressions ve başlatıcı çalıştı. |
| 44 | Bütün deneylerin canlı sunum hazırlığı | 🟡 | 🟡 | 15/15 penceresiz bölüm. Mac görünür pencere CoreGraphics hatası nedeniyle açık. |

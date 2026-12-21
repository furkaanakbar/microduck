# 44 gereksinimin kabul güncellemesi

21 Aralık 2026. Önceki denetimin numaraları ve ölçütleri korunmuştur. **37 tamamlandı, 5 kısmi, 2 eksik. 37/44 = %84,1.** Yalnız #32 ve #44, [canlı prova gözlemi](Canli_Prova_Kaniti.md) ile değişti. İki ek yetenek testi bu tablonun kapsamı dışındadır.

| No | Ölçüt | Önceki | Güncel | Kanıt |
| --- | --- | --- | --- | --- |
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
| 16 | Subay yürüyüşü | 🟡 | 🟡 | Fiziksel kararlılık ölçüldü. Kullanıcı canlı karşılaştırmada belirgin fark görmedi. |
| 17 | Şener Şen tarzı yürüyüş | 🟡 | 🟡 | Fiziksel kararlılık ölçüldü. Kullanıcı canlı karşılaştırmada belirgin fark görmedi. |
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
| 32 | İtme okunun MuJoCo ekranında gösterimi | 🟡 | ✅ | Kullanıcı gerçek pencerede itme kuvveti okunu gördü. |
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
| 44 | Bütün deneylerin canlı sunum hazırlığı | 🟡 | ✅ | Kullanıcı 15 bölümü Mac üzerinde canlı tamamladı. |

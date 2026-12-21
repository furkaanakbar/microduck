# Microduck kısa sunum konuşması

Hocam merhaba. Microduck’ta Open Duck Mini v2’nin yürümesini MuJoCo’da inceleyip ölçülebilir deneyler hazırladık. İlk talebiniz için robotu yürüttük, durdurduk, döndürdük ve başlangıca geri getirdik. Canlı provada robot düşmeden başlangıca 7 santimetre yaklaştı. Motor döngüsünü, iki ayağın tek ve çift destek fazlarını ve her motorun hedef ve ölçülen açılarını çıkardık.

Kontrol tarafında IMU ve eklem verileri, hazır yürüyüş modeline gidiyor. Model 14 motor için hedef üretirken fizik motoru çevrenin ve temasın etkisini hesaplıyor. Normal, kaygan ve rüzgârlı koşulları bu akışta karşılaştırdık. Rüzgâr örneğinde robot ayakta kaldı, ancak son yanal sapma yaklaşık 56 santimetreydi. Robotun ayakta kalması ile rotada kalması farklı ölçümler.

Normal, yavaş ve hızlı yürüyüşü, dönüşü, durmayı ve dansları gösterebiliyoruz. Subay ve Şener Şen esintili hareketlerde motor verisinde fark var, fakat canlı görüntüde bizim gözlemimize göre bu fark yeterince belirgin değil. Koşmayı uçuş evresiyle sınadık. Kararlı ve tekrarlanan uçuş elde edemedik.

Dört Newton deneyinde kuvveti bir saniye uyguladık. Duruşta sağ ve sol yönlerde 54’er koşunun tamamı toparlandı. Duruşta öne ve arkaya itmelerde ve yürürken güvenilir toparlanma hedefinde eksik kaldık. Yeni PPO eğitim hattında model ağırlıklarını kaydedip eğitime geri dönebildik. Yeni ağırlıklar kör deneylerde kabulü geçmediği için çalışan kontrolü değiştirmedik. IMU algılayıcısı yanlış alarmları azalttı ve motorlara komut vermeden fizik döngüsünde denendi.

İki ek testte, 23 düşüşün hiçbirinden mevcut kontrolle kendi kendine kalkamadı. Sentetik görüntüyle çizgi izleme kısa rüzgâr ve iki Newton itme sonrasında üçer koşuda rotaya döndü. Dört Newton rota denemelerinde robot düştü.

Mac’te 15 bölümlük canlı sunumu ve kuvvet okunu doğruladık. Böylece toplam 44 ölçütün 37’si tamamlandı. Şimdi yürüyüş makrosunu ve duruşta dört Newton itmenin etkisini canlı gösterebiliriz.

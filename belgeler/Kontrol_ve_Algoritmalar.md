# Kontrol, hareket ve çevre deneylerinin teknik notları

## Makro ve motorlar

[yuru_don_geri.py](../yuru_don_geri.py) simülasyon konumu ve birikimli yaw ile yürüyüş, durma, yön dönüşü ve geri dönüşü sıralar. [duck_sim.py](../duck_sim.py) 500 Hz fiziği, her 10 fizik adımında 50 Hz politikayı çağırır. Komut, faz, gyro/ivme, temas ve eklem durumundan 14 aktüatör hedefi hesaplanır. İnsan yürüyüşünü birebir taklit eden bir hareket kütüphanesi kullanılmaz.

14 motorun gerçek adları, ölçülen açıların rolü ve faz şeması [önceki motor raporu](01_02_Yurume_ve_Kontrol.md) ve [başlangıç denetimi Ek A](Baslangic_Denetimi.md) içinde. Ayrı stillerin [faza hizalanmış ölçülen ve hedef açı CSV'si](../sonuclar/stil_faz_motor.csv), [grafiği](../sonuclar/stil_motor_faz.png) ve [ayak temaslı izi](../sonuclar/stil_motor_iz.csv) yeni üretilmiştir.

```mermaid
flowchart TD
  A["Hız, yön ve baş komutları"] --> B["DuckSim ve faz üreteci · 50 Hz"]
  S["IMU, eklem durumu ve ayak teması"] --> B
  B --> O["Kalibre gözlem ve hazır ONNX"]
  O --> P["Konum hedefi ve değişim sınırı"]
  P --> J["14 motor · MuJoCo 500 Hz"]
  J --> S
```

```mermaid
flowchart TD
  I["Ham gyro ve ivme"] --> E["Denge kestirimi"]
  F["Ayak teması ve gövde yönelimi"] --> E
  E --> R["Deneysel yanal adım veya temas kuvveti düzeltmesi"]
  O["Hazır ONNX motor hedefi"] --> M["Birleşim ve aktüatör sınırı"]
  R --> M
  M --> J["MuJoCo ve yeni sensör örneği"]
  J --> I
```

## Denge kestirimi ve 4 N deneyi

Üst kaynak kalibrasyonu ivmeölçer görünümünün ilk elemanına +1,3 ekliyordu. Yeni çalışma zamanı kalibre kopyayı politika girdisi olarak koruyup MuJoCo'nun ham sensör değerini geri yazar. Girdi kalibrasyonu ve ham kayıt regresyon testinde ayrı doğrulandı. Adaylar gyro, ivme ve gövde yöneliminden yararlanır. Temas kuvveti adayı ayrıca MuJoCo'nun ölçtüğü temas kuvvetleri ve kütle merkezi hız değişimini kullanır. Bu yöntemlerin fiziksel robota bağımsız IMU kestirimiyle taşınması henüz doğrulanmadı.

Kuvvet 4,00 N ve 1,00 s. Test başındaki yatay gövde eksenine göre dört işaret uygulanır. Yön adları kuvvet vektörünün gittiği yönü ifade eder. Kuvvet, serbest kök eklemini taşıyan gövdenin kütle merkezindeki xfrc_applied doğrusal bileşenine yazılır. Aktif toparlanma kodu bu test girdisini okumaz. Gövde yüksekliği 0,10 m altına veya eğim 60° sınırına gelirse deneme kesilir. Bu durumda fiili itme süresi daha kısa kaydedilir.

Toparlanma için düşmeme, son 1 s tepe eğimi en fazla 10,5°, ortalama mutlak yana hız en fazla 0,08 m/s, duruşta mutlak ortalama ileri hız en fazla 0,06 m/s veya yürüyüşte ortalama ileri hız 0,06–0,24 m/s. İzleme 3 s. Toparlanma zamanı, son başarılı pencereye kadar tekrar bozulmayan ilk 1 s pencerenin **tamamlandığı** andır ve kuvvet bitimine göre yazılır. Bu ölçüt önceki denetimin son pencere tanımını korur. Yürürken her yanal yön için %90 kabul hedefi korunur.

Capture deneyi, hız hatası ve gyro ile öngörülen yanal/ileri eğimden ayak konumu düzeltmesi üretir. Temas deneyi, gövde kuvveti/moment hedefini ölçülen zemin temas noktalarına sürtünme sınırlı çözümle dağıtır. Aynalama deneyi, hazır politikanın gözlem ve eylemlerine simetri uygular. Yöne duyarlı deney, hazır ONNX'i sabit tutup önceki artık motor kontrolünün orijinal ve aynalı katsayılarını eğitim ile seçer. Fizik dışı kuvvet, sabitleme ve yerçekimi değişikliği yoktur.

## Yürüyüş stilleri ve koşma

- Normal, yavaş ve hızlı modlar hazır politikayı sırasıyla 0,15, 0,10 ve 0,15 m/s ile çağırır. Hızlı profilde faz çarpanı 1,40. Bunlar bağımsız öğrenilmiş yürüyüşler değildir.
- Subay esinli mevcut stilde ayak Jacobianı üzerinden 20 mm ileri yerleştirme ve 19 mm ilave taban yüksekliği hedeflenir. İkinci prototipte salınım dizini açmaya yönelik ek bir hedef, taban açısı ve ileri erişim aynı Jacobian sisteminde bulunur. Dizde iyileşme olsa da ileri uzanma ve taban tepe yüksekliği geriledi. Varsayılan sunumda önceki daha belirgin yüksek adım tutuldu. İnsan referansı ile nicel uyum doğrulanmadı.
- Mizahi stilde 0,91 tempo, ayak ileri/yukarı sapmaları ve faza bağlı baş ritmi bulunur. Hareket özgün bir yorumdur. Video benzerliği hakkında ölçülmüş sonuç yoktur.
- Koşma profili temas sonrası süreye bağlı destek bacağı uzatması ve karşı bacak salınım hedefi ekler. Bir koşunun kabulü, düşmeden 7 s, en az üç adet 20 ms uçuş, ayak desteğinde en az iki değişim, ortalama 0,12 m/s ve en fazla 25° eğim ister. Tüm temaslar fizik adımında 2 ms ile ölçülür. Denenen profiller kabulü geçmedi.

Subay hareketi için nitel görsel hedef, dizin mümkün olduğunca açık kaldığı ve öne uzanmanın belirgin olduğu ritmik adım. İnsan videosu eklem açısı ground truth'u olarak kullanılmadı.

- [Millî Savunma Bakanlığı · Anıtkabir nöbet değişimi](https://www.youtube.com/watch?v=mpuXfEf0JoI)

## Rüzgâr, kaygan zemin ve kuvvet

30 adet fazı eşlenmiş koşu, beş bekleme ve altı senaryo. Rüzgâr, durgun havaya karşı karşılaştırılır. Kaygan zemin ve itme, nominale karşı karşılaştırılır. [Özet](../sonuclar/cevre_ozet.csv), [ham aktif fizik izi](../sonuclar/cevre_motor_iz.csv), [ölçülen ve hedef motor farkı](../sonuclar/cevre_motor_rms.csv), [grafik](../sonuclar/cevre_motor.png). Motor RMS karşılaştırması kuvvet/rüzgârın başlamasıyla eş zamanlı olan üçüncü saniye sonrasında, yalnızca iki koşunun ortak süresinde hesaplanır. Önceki 300 koşuluk düşme sınırı ayrıca başlangıç denetiminde korunuyor.

## Çizgi izleme

Görüntü modu, zemin üzerindeki çizgiyi sanal ışınlarla 96×64 gri görüntüye çevirir. Kontrolcü piksel satırlarının çizgi merkezine doğrusal uyum kullanır. Konum modu simülasyonun x/y/yaw verisinden poligon çizgisine dik uzaklığı ve ileri teğeti hesaplar. Konum modu kamerayı veya sentetik pikseli kullanmaz. Eğimli parkur, düz zemin üzerindeki açılı çizgidir. Fiziksel yokuş testi yapılmadı.

Kabul, 15 saniyede düşmemek, en az 0,65 m ileri ilerlemek ve RMS dik sapmanın en fazla 5 cm olmasıdır. Düz, açılı ve virajlı çizgi; ±5 cm ve sıfır başlangıç ofsetleri; ±16° ve sıfır başlangıç yönleri. [Ham iz](../sonuclar/parkur_iz.csv), [özet](../sonuclar/parkur_ozet.csv), [grafik](../sonuclar/parkur.png).

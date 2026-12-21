# Microduck · Kalkma, rota ve kontrol diyagramı

21 Aralık 2026 · Open Duck Mini v2 · Araştırma dalı `gelistirme/kalkma-ve-rota` · Başlangıç `b7b254f` · Kod ve ölçüm commit’i `d261fe1`

**Kabul durumu 37/44 (%84,1).** Bu rapordaki kalkma ve dış etkenli rota araştırması ayrı değerlendirilir. Doğrulama Mac ARM64, Python 3.12.7, MuJoCo 3.17.0 ve Playground `b9be205` ile yürütüldü. Hazır model `BEST_WALK_ONNX_2.onnx`, SHA-256 `3c606f9381a1710cc8fecdb7442787dcbfce3ee9bc02a6f1224774ab2b3a1067`.

## 1. Yürüme kontrol sistemi diyagramı

### Önceki durum
Motor adları teknik raporun tablosunda, kontrol çevrimi ayrı bir şemada bulunuyordu.

### Geliştirilen algoritma
Bu pakette çalışma zamanı algoritması kaynaklarla açıklanır. Makro, konum ve yönelime bakıp ileri yürüme, durma, dönme ve geri yürüme durumlarını seçer. Hazır ONNX politikası motor eylemlerini belirler. Hedef açı, aktüatör, fizik ve sensör geri beslemesi kapalı kontrol çevrimini oluşturur.

### Gerçekleştirilen deneyler
Düz sahnenin içerdiği XML’deki `position` tanımları ve bağlı eklemler çalışma zamanında derlenen modelle sıralı karşılaştırıldı. Açılan ONNX modeli gerçek simülasyon gözlemiyle çağrıldı. [Doğrulama betiği](../deneyler/kontrol_diyagrami.py) · [Aktüatör kanıtı](diyagram/Aktuator_Dogrulamasi.json)

### Sayısal sonuçlar
14/14 aktüatör eşleşti. Gözlem 101, eylem 14 elemanlı. Politika 50 Hz, fizik 500 Hz. Hedef değişimi 5,24 rad/s ile sınırlandırılır. Konum aktüatörlerinin model kazancı 13,37 N·m/rad, kuvvet üst sınırı 3,23 N·m.

### Başarılı durumlar
Diyagram, 14 gerçek adı ve görevlerini doğrudan motor bloğunda, makronun konum/yön geri beslemesiyle politikanın IMU/eklem/temas geri beslemesini ayrı hatlarda gösterir. PNG 4.500 × 2.745 piksel, PDF vektöreldir. [PNG](diyagram/Microduck_Kontrol_Diyagrami.png) · [PDF](diyagram/Microduck_Kontrol_Diyagrami.pdf)

### Başarısız durumlar
XML ve ONNX şekil karşılaştırmasında uyuşmazlık gözlenmedi.

### Teknik sınırlamalar
Tork ve kazanç, yüklenen MuJoCo modelinin değerleridir. Motor üreticisi ölçümü veya gerçek robot tork testi bu deneyde yapılmadı.

### Sonraki geliştirme önerileri
Fiziksel robot aşamasında ölçülen servo izleme hatası, gecikme ve tork karakteristikleri diyagrama eklenebilir.

### MuJoCo canlı gösterim komutları
Klasik makro için `./Microduck_Sunum.command makro`. Diyagramı yeniden üretmek için `PYTHONPATH=. ~/duck-env/bin/python deneyler/kontrol_diyagrami.py`.

### GitHub dalı ve commit bilgisi
Şema, [araştırma dalındaki](https://github.com/furkaanakbar/microduck/tree/gelistirme/kalkma-ve-rota/belgeler/diyagram) rapor ve XML kanıtıyla birlikte sürümlenir. Başlangıç raporu `b7b254f`, diyagram ve doğrulama `d261fe1`.

## 2. Düşüş sonrası kalkma

### Önceki durum
Önceki denetimde yere düşen 23 koşunun hiçbirinde mevcut yürüyüş politikası ayağa kalkamadı.

### Geliştirilen algoritma
IMU'nun yukarı ekseni ve kök yüksekliğiyle düşüş işaretlenir. İlk yatış yönü, itme öncesi gövde eksenlerine göre tahmin edilir. Jiroskopla durulma izlenir. Durulunca gövde eksenlerindeki düşey bileşenle yön yeniden sınıflandırılır. İtmenin deney etiketi hareket seçimine verilmez. Seçilen yönde eklem hedefleri toplanma, desteğe aktarım, yükselme ve dikleşme sırasıyla 20 ms’de bir güncellenir. Fizik motoru tüm hareket boyunca açık kalır. Uygun duruş oluşursa mevcut ONNX’e motor açı geçmişiyle devir yapacak iki ayrı duruş ve yürüyüş aşaması var.

İlk aday üç poz ve sabit son duruş kullandı. İkinci aday, dört yön için dört poz ve son destek pozunu da optimize etti. Çapraz entropi araması ayrı simülasyon tahminleri üzerinde yapıldı. Birincil hedef düşük gövde eğimi ve ayak temasıyla sürdürülen yükseklikti. Seçilen adaylar doğrulamada simülasyonun içinde fiziksel olarak düşürülüp çalıştırıldı. Kalkma sırasında kök durumu değiştirilmedi ve ek dış kuvvet kullanılmadı.

### Gerçekleştirilen deneyler
İki sahne, dört itme yönü ve dört görülmemiş faz ile 32 doğrulama koşusu yapıldı. Her itme yürürken 4 N ve en çok 1 s. Düşüş eşiği 10 cm yükseklik altı veya 60° eğim. A için ≥13 cm ve ≤20° koşulu kesintisiz 1 s. B için ardından 2 s boyunca ≥13 cm, ≤15°, gyro ≤3 rad/s ve yatay hız ≤0,10 m/s. C için 3 s yürüyüş ve başlangıç yönünde ≥10 cm ilerleme.

Orijinal çevreye ek olarak gövde, baş ve diz çevresindeki mevcut görsel mesh’leri sadece zemine karşı temasa açan deney sahnesi kullanıldı. Ayak tabanları, kütle ve aktüatörler aynı. İlk geometri denemesinde ilave ayak mesh’leri nominal yürüyüşü bozdu, bu nedenle son sahnede taban dışındaki ayak mesh’leri etkinleştirilmedi. [İlk geometri](../sonuclar/kalkma-rota/kalkma_geometri_ilk_ozet.csv) · [Model ve sınırlar](../sonuclar/kalkma-rota/kalkma_model.json)

### Sayısal sonuçlar

| Kabuk temaslı sahne · itme yönü | Düşüş | A / B / C | Kalkma rutini boyunca görülen en düşük eğim |
| --- | --- | --- | --- |
| Öne | 4/4 | 0 / 0 / 0 | 42,22° |
| Arkaya | 4/4 | 0 / 0 / 0 | 53,01° |
| Sola | 4/4 | 0 / 0 / 0 | 46,02° |
| Sağa | 4/4 | 0 / 0 / 0 | 43,39° |
| Orijinal sahne · dört yön | 16/16 | 0 / 0 / 0 | 104,90° |

B ve C, A’nın ön koşuluna ulaşılmadığı için devreye giremedi. Kabuklu sahnede ölçülen en iyi eğim 42,22° ve tepe aktüatör torku 3,23 N·m. Kabuklu 16 koşunun tamamında bir motor en az bir örnekte ±3,22 N·m’ye ulaştı. Ölçülen açı, hedef açı, tork, IMU ve temas 50 Hz kayıtlıdır. [Özet](../sonuclar/kalkma-rota/kalkma_ozet.csv) · [Tork](../sonuclar/kalkma-rota/kalkma_tork_ozet.csv) · [Ham iz](../sonuclar/kalkma-rota/kalkma_iz.csv) · [Motor ve IMU grafiği](../sonuclar/kalkma-rota/Kalkma_Motor_IMU.png)

![Orijinal ve deneysel temaslı sahnede aynı sağ itme başlangıcı](../sonuclar/kalkma-rota/Kalkma_Karsilastirmasi.png)

### Başarılı durumlar
Doğal düşüşte ek kabuk temasları ölçüldü. Salınımdan düşüş, yön seçimi ve sınırlandırılmış motor hareketleri tek fizik akışında çalıştı. Son aramada dört yön için toplam 2.016 aday puanlandı. [Arama izi](../sonuclar/kalkma-rota/kalkma_arama.csv) · [Seçilen hedefler](../sonuclar/kalkma-rota/kalkma_hedefleri.json)

### Başarısız durumlar
Üç pozlu ve dört pozlu adaylar doğrulamada kalkamadı. Orijinal sahnede, durulma sonunda mevcut görsel kabukların en alttaki noktaları zemin referansının 25–42 cm altına geçmişti. Kabuk temaslı sürümde bu aralık yaklaşık 0–4,1 mm’ye indi. Yanal kuvvetten sonra yuvarlanan robotun son yatış yönü bazı koşularda öne veya arkaya döndü. İtme yönü ile kalkma komutunun yön etiketi bu yüzden farklı olabilir. [İlk poz adayının kanıtı](../sonuclar/kalkma-rota/kalkma_uc_anahtar_ozet.csv)

### Teknik sınırlamalar
Ek kabuk temasları mevcut görsel geometriyi kullanıyor, gerçek kabuk sürtünmesi ve esnekliği ölçülmedi. Mekanik sınırlar ve doygunluk, denenen doğal yatışlardan destek ayağına geçişi sınırlandırıyor. Bu sonuçlar donanımda kalkmanın olanaksızlığını kanıtlamaz. PPO eğitimi başlatılmadı. Bu turda doğrudan eklem yörüngesi aramasıyla geometri ve destek koşulları sınandı.

### Sonraki geliştirme önerileri
Önce zemin temaslarını gerçek geometri ve sürtünme ölçümüyle eşleştir. Sonra çömelme ve doğrulma hareketi için ayak desteğini ve kütle merkezinin desteğe düşmesini açıkça hedefleyen temas planını optimize et. Ayakta kararlı son duruş sağlanırsa PPO veya zamanla değişen geri besleme denenebilir.

### MuJoCo canlı gösterim komutları
`./Microduck_Arge_Sunum.command kalkma --yon sag` düşüşü ve başarısız kalkma girişimini oynatır. Diğer yönler `on`, `arka`, `sol`. Orijinal sahne için `--sahne orijinal`.

### GitHub dalı ve commit bilgisi
[Dal ve deney kaydı](https://github.com/furkaanakbar/microduck/tree/gelistirme/kalkma-ve-rota/sonuclar/kalkma-rota). Birleştirme yapılmadı. Rapor tabanı `b7b254f`, kalkma kodu ve sonuçları `d261fe1`.

## 3. Dış etkenlerde çizgi izleme

### Önceki durum
Önceki ek deneyde sentetik görüntü denetleyicisi düz çizgide kısa rüzgâr ve 2 N sonrasında üçer kez geri döndü. 4 N koşuları düşüşle bitti.

### Geliştirilen algoritma
Mevcut açık çevrim, konum ve sentetik görüntü denetleyicileri birbirine eşlenmiş simülasyonlarda çalıştırıldı. Dördüncü aday, görüntü yokken kısa süre son yön komutunu ve azaltılmış hızı kullanır. Kayıp uzarsa simüle IMU yönelimine göre sağa ve sola sınırlı açılarla tarama yapar. Çizgiyi gördüğünde görüntü temelli izlemeye dönüp kısa süre düşük hızla gider. Yeni denetleyicinin kontrol girdilerine küresel x/y konumu verilmez. Simülatör konumu sentetik görüntü üretmek ve deney hatasını ölçmek için kullanılır.

### Gerçekleştirilen deneyler
Düz, düz zeminde açılı ve virajlı üç parkur, her parkurda üç başlangıç, 15 koşul ve dört denetleyici. Toplam **540 koşu**. Kayganlık 0,15, normal zemin 0,60. 8 m/s yanal rüzgâr, itmeler ve görüntü örtüsü süreleri betikte ayrı parametreler. Öne/arkaya/sağa/sola kuvvet robotun darbe başlangıcındaki eksenlerine göre. Tüm koşular en çok 15 s. Komut 10 Hz, motor politikası 50 Hz.

- **Güzergâha dönüş:** Koridordan çıktıktan sonra son etki bitimini izleyen 1 s boyunca dik hata ≤5 cm ve yön hatası ≤10°. Görüş alanı dışında başlatılan senaryoda süre deney başlangıcından ölçülür.
- **Hedef:** Ayakta 0,78 m ileri ilerleme. **Takip kabulü:** Hedef ve koşu RMS hatası ≤5 cm. **Kesintisiz yürüyüş:** Düşmeden her kayan 1 s pencerede en az 2,5 cm ileri ilerleme.
- **Güzergâhtan sonra devam:** Dönüş koridoru koşulunu ve son 1 s’de ayakta ≥4 cm ilerlemeyi birlikte gerektirir.

### Sayısal sonuçlar
Her hücre **güzergâha dönen / çizgi takip kabulünü geçen / düşen** koşu sayısıdır. Her hücrenin paydası 9. Koridordan çıkmayan bir koşu dönüş hanesine girmez.

| Koşul | Sabit yürüyüş | Konum | Görüntü | Görüntü + arama |
| --- | --- | --- | --- | --- |
| Normal zemin | 0 / 2 / 0 | 0 / 9 / 0 | 0 / 9 / 0 | 0 / 9 / 0 |
| Kaygan zemin | 0 / 1 / 0 | 4 / 8 / 0 | 4 / 9 / 0 | 4 / 9 / 0 |
| 8 m/s yanal rüzgâr | 0 / 0 / 0 | 3 / 8 / 0 | 9 / 9 / 0 | 9 / 9 / 0 |
| Sola 1 N | 0 / 0 / 0 | 1 / 9 / 0 | 3 / 9 / 0 | 3 / 9 / 0 |
| Sola 2 N | 0 / 0 / 0 | 3 / 9 / 0 | 6 / 9 / 0 | 6 / 9 / 0 |
| Sola 3 N | 0 / 0 / 8 | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 |
| Sola 4 N | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 |
| Sağa 2 N | 2 / 2 / 0 | 1 / 9 / 0 | 1 / 9 / 0 | 1 / 9 / 0 |
| Öne 2 N | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 |
| Arkaya 2 N | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 | 0 / 0 / 9 |
| Ardışık 1 ve 2 N | 0 / 2 / 0 | 7 / 9 / 0 | 6 / 9 / 0 | 6 / 9 / 0 |
| Kaygan + rüzgâr + sağa 2 N | 4 / 3 / 0 | 5 / 7 / 0 | 7 / 9 / 0 | 7 / 9 / 0 |
| 2,2 s görüntü örtüsü | 0 / 2 / 0 | 0 / 9 / 0 | 0 / 9 / 0 | 9 / 9 / 0 |
| Görüntü örtüsü + sola 2 N | 0 / 0 / 0 | 3 / 9 / 0 | 3 / 9 / 0 | 9 / 9 / 0 |
| Görüş dışında başlangıç | 0 / 0 / 0 | 5 / 0 / 0 | 0 / 0 / 0 | 5 / 0 / 0 |

Sola 2 N’de sabit yürüyüş, konum ve görüntü+arama için ortalama RMS çizgi hatası 33,79 / 4,01 / 3,32 cm, RMS yön hatası 24,08 / 5,09 / 5,01°, en büyük ölçülen dik sapma 100,99 / 7,74 / 7,58 cm. Görüntü+arama koşullarında dönen altı koşu 5,04 s ortalama dönüş süresiyle yürümeyi sürdürdü. Dokuz koşunun tamamı hedefe ulaştı ve kesintisizlik ölçütünü karşıladı. Rüzgârda 9/9 döndü, ortalama 5,45 s. Kayganlık, rüzgâr ve sağa 2 N birleşiminde 7/9 döndü, 9/9 takip kabulünü geçti.

Görüş dışı başlatmada eski görüntü yöntemi 0/9, arama 9/9 çizgiyi buldu. Arama için ilk görüş 0,4–2,8 s, ortalama 1,88 s. **Görüşü bulma**, **koridora dönme** ve **tüm koşu boyunca ≤5 cm RMS** sırasıyla 9/9, 5/9 ve 0/9. Bu başlangıç grubunda 9/9 hedefe ulaştı, 1/9 kesintisiz yürüdü. Örtü ve 2 N birleşiminde eski ve yeni yöntem örtü kalkınca 9/9 görüntüyü yeniden gördü. Koridora dönüp yürümeyi sürdürme 3/9’dan 9/9’a çıktı. Bu iki grupta yeni aramanın dönüş süresi bütün parkurlar için aynı değildi.

[Grup tablosu](../sonuclar/kalkma-rota/rota_ozet_grup.csv) · [Koşu özeti](../sonuclar/kalkma-rota/rota_ozet.csv) · [Zaman izleri CSV.gz](../sonuclar/kalkma-rota/rota_iz.csv.gz) · [İlk arama stratejisi](../sonuclar/kalkma-rota/rota_ilk_tarama_ozet.csv)

![Hedef çizgisi ve dört denetleyicinin gerçekleşen rotaları](../sonuclar/kalkma-rota/Rota_Karsilastirmasi.png)

### Başarılı durumlar
2 N yanal kuvvet ve rüzgârda görüntü geri beslemesi rotaya tekrar girebildi. Düşük sürtünmede her iki görüntü adayı tüm parkur koşularını geçti. Yeni arama, kamera çizgiyi başlangıçta hiç görmediğinde aktif şekilde yeniden görüntüye alabiliyor.

### Başarısız durumlar
Sola 3 N’da çizgi denetleyicilerinin 27/27 koşusu düştü. 4 N’da dört modun 36/36 koşusu düştü. Öne ve arkaya 2 N koşularının tamamı düştü. Düşen koşuların kısa RMS penceresi ayrı değerlendirilmelidir. Kalkma A ölçütü sağlanmadığı için düşüp kalkarak rotaya dönüş birleşik deneyi başarılı bir adayla yürütülemedi.

### Teknik sınırlamalar
15 koşul kontrollü örneklerdir. 2 N sınırı bu modeldeki yanal senaryolara aittir. Sentetik kamera değişen aydınlatma, gerçek lens, fiziksel kamera gecikmesi veya görüntü gürültüsü ölçümü içermiyor. Arama, görsel örtü kalkmadan çizgiyi gözleyemez. Aktif tarama hedefe ulaşmayı kolaylaştırırken bazı koşullarda yön RMS hatasını artırıyor.

### Sonraki geliştirme önerileri
En büyük açık sorun, 3–4 N yanal ve 2 N boyuna kuvvet altında gövdeyi ayakta tutmaktır. Görüş dışından gelen büyük sapmalar için açı taramasından çizgiye kavisle giriş ayrı bir hedef olarak değerlendirilebilir.

### MuJoCo canlı gösterim komutları
Mavi hedef, turuncu gerçekleşen iz, kırmızı kuvvet oku, dünya ekseni kuvvet bileşenleri, kuvvet büyüklüğü, uzaklık, yön hatası ve sonuç etiketi gösterilir.

```bash
cd "$HOME/Documents/ChatGPT/Microduck/Microduck-Kalkma-Rota" &&
./Microduck_Arge_Sunum.command rota-basari &&
./Microduck_Arge_Sunum.command rota-dusme &&
./Microduck_Arge_Sunum.command rota-kayip &&
./Microduck_Arge_Sunum.command kalkma --yon sag
```

`rota-basari` düz çizgide sola 2 N ve geri dönüş. `rota-dusme` 4 N ve düşüş. `rota-kayip` görüş dışından arama, yeniden bulma ve koridora dönüş. Görüş dışı örnek, bütün koşu RMS ölçütünü karşılamaz. `kalkma` başarısız kalkma girişimi. `./Microduck_Arge_Sunum.command rota --parkur viraj --kosul birlesik --denetleyici konum` ile modlar değiştirilebilir.

Dört yeni mod penceresiz çalıştırıldı. Mavi/turuncu çizgi ve kırmızı ok geometrileri `MjvScene` içinde test edildi. Agent oturumunda canlı pasif prova 134 çıkış koduyla kapandı ve ekran görüntüsü doğrulanamadı. Mac Terminal’de önce `./Microduck_Arge_Sunum.command pasif-prova` çalıştırılabilir. Önceki 15 bölümlük başlatıcı ayrı kaldı ve 15 bölüm yeniden penceresiz geçti. Beş yeni ve altı mevcut regresyon testi geçti. [Doğrulama özeti](../sonuclar/kalkma-rota/Dogrulama.txt)

### GitHub dalı ve commit bilgisi
[Bağımsız GitHub dalı](https://github.com/furkaanakbar/microduck/tree/gelistirme/kalkma-ve-rota). Kesin sürüm için dal kafasındaki `git rev-parse HEAD`. Rapor tabanı `b7b254f`, kod ve ölçüm commit’i `d261fe1`.

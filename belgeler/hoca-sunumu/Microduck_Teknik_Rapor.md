# Microduck teknik durum ve deney raporu

**OMÜ Bilgisayar Mühendisliği bitirme projesi · 21 Aralık 2026**

Open Duck Mini v2 üzerinde yürüme makrosu, geri beslemeli kontrol ve çevresel etkiler MuJoCo’da doğrulandı. Robot dururken sağa ve sola 4 N itmede toparlandı. Yürürken 4 N ve gerçek koşma hedefleri açık. Canlı Mac provası ile kuvvet oku doğrulandı ve kabul sonucu **37/44 (%84,1)** oldu. Fiziksel kamera entegrasyonu ve OMÜ LaTeX tez şablonu bu çalışmanın kapsamı dışındadır.

## 1. Yürüme makrosu ve döngüsel motor hareketleri

### Hocamızın isteği
Yürüme makrosunun ve tekrarlanan motor hareketlerinin nasıl çalıştığını açıklamak.

### Gerçekleştirdiğimiz çalışma
Yürü–dur–dön–geri makrosunu çalıştırdık. Destek evrelerini, 14 motorun ölçülen ve hedef açılarını ortak faz ekseninde kaydettik.

### Kullanılan yöntem ve algoritma
Makro konum ve biriken yönelimle durumlarını değiştirir. Başlangıçtan 1 m uzaklaşana kadar ilerler, 1 s durur, kalan açıya bağlı dönüş komutuyla yaklaşık 180° döner ve başlangıcın 10 cm çevresine yürür. Hazır ONNX, komut ve sensörlerden bir sonraki motor eylemini çıkarır. Pekiştirmeli öğrenme katmanı politika eğitiminde yer alır. Playground eğitim kodu referans harekete dayalı taklit ödülü içerir. Hazır ONNX’in kesin eğitim ayarları doğrulanamadı. Çalışma zamanında referansın fazı kullanılır. Kaynaklar [makro](../../yuru_don_geri.py), [politika bağlantısı](../../duck_sim.py) ve [yürüyüş çözümlemesi](../01_02_Yurume_ve_Kontrol.md).

### Deney koşulları
Düz zemin, 0,15 m/s ileri komutu, 10 s gözlem. Fizik 500 Hz, politika 50 Hz. Normal tempoda 27 komut adımı 0,54 s’lik bir çevrimdir.

### Ölçülen sonuçlar
500 temas örneğinde sol tek destek 125, sağ tek destek 121, çift destek 254, temassız örnek 0. Gösterilen çevrim sol → çift → sağ → çift → sol dizisini izler. Canlı makro düşmeden başlangıca 7 cm uzaklıkta tamamlandı. Aşağıdaki değerler normal yürüyüşte faza hizalanmış ölçülen ortalama eğrinin min–maks aralığıdır. [Motor verisi](../../sonuclar/stil_faz_motor.csv)

| Sol / sağ eklem adı | İşlev | Sol / sağ ölçülen aralık (°) |
| --- | --- | --- |
| left_hip_yaw / right_hip_yaw | Bacağı yön ekseninde döndürme | −0,8…3,7 / −1,1…0,5 |
| left_hip_roll / right_hip_roll | Yanal ağırlık aktarımı | −0,2…5,5 / −7,2…−2,8 |
| left_hip_pitch / right_hip_pitch | Bacağı ileri ve geri salma | −47,0…−34,7 / 36,8…48,0 |
| left_knee / right_knee | Diz bükme, salınımda ayak kaldırma | 71,0…85,9 / 71,6…87,2 |
| left_ankle / right_ankle | Taban açısı ve temas | −43,4…−29,5 / −43,2…−29,1 |
| neck_pitch / head_pitch | Boyun ve baş öne-arkaya eğimi | 9,2…11,0 / −4,8…2,5 |
| head_yaw / head_roll | Baş dönüşü ve yanal eğim | −9,6…5,9 / −5,6…1,7 |

### Grafikler ve görsel kanıtlar
![Şekil 1. Faz ekseninde ölçülen motor açıları. Komut hedefleri bağlı CSV’de](../../sonuclar/stil_motor_faz.png)

### Teknik değerlendirme
Üst katman hedef hız ve dönüşü seçer. Alt katman, tek ve çift destek geçişlerinde sensör geri beslemesine göre motor hedeflerini günceller.

### Mevcut sınırlamalar
Açı işaretleri XML eklem eksenlerine bağlıdır. Tablodaki değerler bu deneydeki eğrileri özetler ve mekanik limitleri temsil etmez. Fiziksel robot açısı ve zamanlaması ölçülmedi.

## 2. Yürüme kontrol sistemi ve çevresel etkiler

### Hocamızın isteği
Kontrol ve geri besleme zincirini çıkarmak, çevre koşullarında sapmayı, motor tepkisini ve düşme sınırını ölçmek.

### Gerçekleştirdiğimiz çalışma
Normal ve kaygan zemin, durgun hava ve rüzgâr ile 2 N ve 4 N dış kuvveti faz eşlemeli olarak karşılaştırdık. İlk denetimde 300 çevre/tarama koşusu, motor karşılaştırmasında 30 eşlenmiş koşu kaydedildi. [Başlangıç denetimi](../Baslangic_Denetimi.md) · [30 koşu](../../sonuclar/cevre_ozet.csv)

### Kullanılan yöntem ve algoritma
Jiroskop, ivmeölçer, eklem konum ve hızları, ayak temasları, faz, komutlar ve geçmiş eylemler gözlemi besler. Modelin 101 girdisi 14 eyleme dönüşür. Eylem 0,25 ile ölçeklenip nominal açıya eklenir. Hedef değişimi 5,24 rad/s sınırına tabidir. Konum aktüatörleri fizik motorunda tork oluşturur ve yeni durum tekrar gözleme girer. Ham ivme kaydı, politika girişindeki kalibrasyondan ayrıdır. [Kontrol akışı](../01_02_Yurume_ve_Kontrol.md)

### Deney koşulları
0,15 m/s komut, beş başlangıç ve en çok 10 s. Normal ve kaygan zemin sürtünmesi 0,60 ve 0,15. Rüzgâr 3. saniyeden sonra sürer. Yanal kuvvet 3–4 s aralığında programlanır. Erken düşmede fiilî uygulama kısalır.

### Ölçülen sonuçlar
| Koşul | Düşen / koşu | En büyük yanal sapmanın koşular arası aralığı |
| --- | --- | --- |
| Normal zemin | 0/5 | 8,80–15,27 cm |
| Kaygan zemin | 0/5 | 4,11–13,24 cm |
| Durgun hava | 0/5 | 9,35–15,61 cm |
| 8 m/s yanal rüzgâr | 0/5 | 53,91–61,48 cm |
| 2 N yanal itme | 0/5 | 24,85–34,35 cm |
| 4 N yanal itme | 5/5 | 30,81–34,54 cm |

Eşlenmiş ölçülen açı RMS farkında, en yüksek motor-ortalama değerleri kayganda sağ kalça roll ve sol kalça pitch (0,89°), rüzgârda sol diz (1,73°), 2 N’da sol diz (1,04°), 4 N düşme deneyinde sol diz (4,82°) oldu. Kuvvet taramasında normal zeminde 2,5 N’da 0/5 ve 3 N’da 5/5 düşme, kayganda 2,5 N’da 1/5 ve 3 N’da 4/5 düşme raporlandı. [Motor RMS ham tablo](../../sonuclar/cevre_motor_rms.csv) · [Düşme taraması](../Baslangic_Denetimi.md)

### Grafikler ve görsel kanıtlar
![Şekil 2. Kapalı kontrol döngüsü ile XML doğrulamalı 14 motorun adları ve görevleri](../diyagram/Microduck_Kontrol_Diyagrami.png)

[Bağımsız diyagram PDF](../diyagram/Microduck_Kontrol_Diyagrami.pdf) · [Aktüatör ve çalışma zamanı doğrulaması](../diyagram/Aktuator_Dogrulamasi.json)

![Şekil 3. Çevre koşullarında ölçülen motor açılarındaki RMS farkları](../../sonuclar/cevre_motor.png)

### Teknik değerlendirme
Robot rüzgâr ve 2 N altında ayakta kalırken çizgiden uzaklaşabilir. 4 N’da büyük motor sapması düşmeye yaklaşan kısa gözlem penceresinde oluştu.

### Mevcut sınırlamalar
Düşme sınırı seçilen yüzey, başlangıçlar, yön ve komut için geçerli deney aralığıdır. Görsel çevre deneyinin düşme eşiği gövde yüksekliğidir. Toparlanma deneyinde eğim de hesaba katılır.

## 3. Farklı yürüyüş ve hareket kazanımları

### Hocamızın isteği
Aynı robotta farklı yürüyüş ve hareket karakteristikleri kazandırmak.

### Gerçekleştirdiğimiz çalışma
Hız ve tempo varyantlarını, iki stil prototipini, dönüşü, durmayı ve dansları ayrı ölçtük. Koşma adaylarını gerçek zemin teması üzerinden değerlendirdik.

### Kullanılan yöntem ve algoritma
| Hareket | Üretim biçimi ve motor farkı | Fizik sonucu |
| --- | --- | --- |
| Normal | ONNX, 0,15 m/s komut ve 1,00× faz | 4/4 ayakta, yaklaşık 0,09 m/s medyan ileri hız |
| Yavaş | 0,10 m/s komut, aynı faz temposu | 4/4, yaklaşık 0,03 m/s |
| Hızlı | 0,15 m/s komut, faz 1,40× | 4/4, yaklaşık 0,11 m/s, uçuş yok |
| Subay | Salınımda ayağı yükseltme ve uzatma, diz ve bilek hedeflerine ek düzeltme | Canlı prova ayakta. Kararlı inceleme adayı 6/6 |
| Şener Şen esintili | Fazla eşzamanlı baş ve kalça salınımı, asimetrik adım hedefleri | Canlı prova ayakta. İnceleme adayı 4/4 |
| Dönme | İleri komut 0, yön komutu ±0,55 rad/s, kalça/ayak destek düzeni değişir | 4/4 ayakta. Makro kendi yönelim geri beslemesini de doğruladı |
| Durma | Hız ve yön komutu sıfır, ONNX duruş eylemleri açık | 4/4 ayakta, medyan ileri hız yaklaşık 0,00 m/s |
| Moonwalk | Geri ve yana komut, dönüş, bacak ve baş ofsetleri; ayak sürükleme hissi | Canlı koreografi tamamlandı |
| Thriller | Yanal adım, dönüş, diz bükme, gövde ve baş vurguları | Canlı koreografi tamamlandı |
| Robot Shuffle | Temas değiştirerek çapraz adım, topuk-burun ve kalça vurguları | Ayrı penceresiz fizik testinde tamamlandı |
| Koşma | Uçuş ve temas tetiklemeli profiller, ayrı PPO eğitimi | Hibrit profil 22 ms tek uçuş, 0/4 kabul. PPO 4/4 ayakta, 0 ms uçuş, medyan ileri hız 0,035 m/s |

### Deney koşulları
Hız, dönüş ve durma için fizik açıkken 7 s ve dört farklı başlangıç kullanıldı. Altı otomatik regresyon bu rapor için tekrar çalıştırıldı ve geçti. Stil adaylarının eşlenmiş koşulları ve dans provaları ayrı kaydedildi. [Hareket ölçümleri](../../sonuclar/hareket_test.csv) · [Dans kaynakları](../../moonwalk.py) · [Regresyon kaydı](../../sonuclar/hoca-ek/regresyon_ozet.txt) · [Shuffle ölçümü](../../sonuclar/hoca-ek/shuffle_olcum.json)

### Ölçülen sonuçlar
Eski faz serisinde sol diz normalde 71,0–85,9°, subay prototipinde 71,7–90,5°. Şener Şen esintili prototipte baş pitch −6,2…5,8°, normalde −4,8…2,5°. Daha sonraki korumalı subay adayında ileri ayak erişimi önceki adaydan 22,3/20,5 mm’den 24,2/23,8 mm’ye çıktı. Diz açısı yaklaşık 90° kaldı. Temkinli mizahi adayda ayak yüksekliği sol/sağ 0,8/12,9 mm oldu. [Faz izleri](../../sonuclar/stil_faz_motor.csv) · [Üçüncü kabul](../Ucuncu_Kabul_Denetimi.md)


Penceresiz fizik tekrarında Moonwalk ve Thriller’da en düşük gövde yüksekliği sırasıyla 14,64 ve 15,22 cm, tepe eğim 16,97° ve 7,34° ölçüldü. Robot Shuffle 15,42 cm ve 8,22° ile tamamlandı.

### Grafikler ve görsel kanıtlar
![Şekil 4. Normal, önceki subay adayı ve korumalı adayın yan yana fizikli pozları](../../sonuclar/ucuncu/stil_korumali/poz.png)

[Subay animasyonu](../../sonuclar/ucuncu/stil_korumali/subay_korumali.gif) · [Mizahi animasyon](../../sonuclar/ucuncu/stil_temkinli/sener-sen_ritim.gif) · [Stil motor izleri](../../sonuclar/ucuncu/stil_temkinli/stil_ritim_motor.png)

### Teknik değerlendirme
Stillerde ölçülebilir eklem ve ayak farkları var. Kullanıcı normal, subay ve Şener Şen esintili yürüyüş arasında belirgin görsel fark görmedi. Sınırlı eklem ve ayak değişimleri ile ortak temel yürüyüş dinamiği, farkın az görünmesini açıklayabilecek etkenlerdir. Görsel tanınabilirlik kabulü açık.

### Mevcut sınırlamalar
Görsel benzerlik için referans hareketle nicel karşılaştırma yapılmadı. Koşma için ≥20 ms en az üç uçuş, en az iki destek değişimi, 7 s ayakta kalma, ≥0,12 m/s ve ≤25° eğim birlikte aranıyor. Hızlı yürüyüş bu koşulları karşılamıyor.

## 4. IMU ve 4 N itme sonrası toparlanma

### Hocamızın isteği
Robotun jiroskop ve IMU geri beslemesiyle 4 N itmeden sonra ayakta kalmasını ve yeniden dengelenmesini sağlamak.

### Gerçekleştirdiğimiz çalışma
Duruşta ve yürüyüşte dört yönü ayrı denedik. Ham IMU izlerini, tepe eğimi, yönsel sapmayı, düşme anını ve kararlı pencereye dönüş süresini çıkardık. Canlı ekranda itme oku gösterildi.

### Kullanılan yöntem ve algoritma
Temel ONNX zaten IMU verisini kullanır. Duruştaki başarılı ayar ayak açıklığı, yönelim ve jiroskop geri beslemesini kullanır. Yürüyüşte yön-duyarlı artık kontrol, destek ve ayak yerleştirme, temas torku, momentum artığı, darbe süzgeci, faz ve hız düzenlemeleri ile yeni PPO artık politikaları kıyaslandı. IMU algılayıcısında kısa zaman penceresi ve zor negatif kalibrasyonu kullanıldı. Bu algılayıcı gölge testinde çalıştı ve motor komutu üretmedi. [Aday akışları](../Aday_Kontrol_Akisi.md) · [Eğitim ve IMU raporu](../Egitim_Dogrulama_Raporu.md)

### Deney koşulları
Gövde kütle merkezine ön, arka, sağ veya sol yönde 4 N, hedef olarak 1 s. Ardından 3 s gözlem. Gövde yüksekliği <0,10 m veya eğim ≥60° ile düşme kaydedilir. Kabul için robot düşmeden son 1 s kararlı kalmalıdır. Bu pencerede tepe eğim ≤10,5°, ortalama mutlak yanal hız ≤0,08 m/s ve ortalama ileri hız duruşta mutlak ≤0,06 m/s, yürüyüşte 0,06–0,24 m/s olmalıdır. Raporlanan toparlanma süresi, kuvvet kesildikten sonra kalıcı kararlı pencerenin tamamlanma anıdır. Yürüyüşte yanal yön başına hedef en az %90’dır.

### Ölçülen sonuçlar
| Mod ve yön | Kararlı toparlanma | Medyan süre / tepe eğim | Son ileri / yanal sapma, medyan |
| --- | --- | --- | --- |
| Adaptif duruş, sağa | 54/54 | 1,00 s / 2,08° | +0,05 / −0,70 cm |
| Adaptif duruş, sola | 54/54 | 1,00 s / 5,67° | +0,40 / +0,75 cm |
| Adaptif duruş, öne | 0/54 | Yok / 55,10° | +35,22 / −0,57 cm |
| Adaptif duruş, arkaya | 0/54 | Yok / 64,42° | −42,76 / −7,41 cm |

Duruşta sağ ve sol için medyan **tepe** yanal sapma 2,58 ve 3,77 cm. Ön ve arkada koşu düşme eşiğinde erken kesildi ve medyan fiilî kuvvet süresi 0,50 s oldu. Eğimin 60° altında olduğu bir koşuda da yükseklik eşiği düşmeyi işaretleyebilir. [Duruş ham verisi](../../sonuclar/durus_toparlanma.csv)

| Yürüyüş, 4 N yönü | Hazır ONNX kabulü | Hazır ONNX medyan gözlem / tepe eğim | Son ileri / yanal sapma, medyan |
| --- | --- | --- | --- |
| Öne | 0/54 | 0,52 s / 61,67° | +44,11 / −1,02 cm |
| Arkaya | 0/54 | 0,46 s / 62,65° | −39,43 / −0,28 cm |
| Sağa | 0/54 | 0,65 s / 63,31° | −1,79 / −41,53 cm |
| Sola | 0/54 | 0,65 s / 62,62° | −3,10 / +41,36 cm |

İlk PPO yürüyüş ve karma adaylarında itmesiz yürüyüş 0/54. Bu kör kümede yön-duyarlı referans sola 6/54, diğer yönlerde 0/54. Eşikli PPO itmesiz yürüyüşte ve her iki yanal 2 N itmede 54/54, dört yönde 4 N’da ve iki yanal 3 N yönünde 0/54 aldı. Eşikli adayın kör kümesindeki yön-duyarlı referans sola 5/54. Karma PPO duruşta her iki yanda 53/54’e geriledi. IMU kalibrasyonu 250 ms içinde 348/384’ten 349/384’e çıktı. Yanlış alarm 10/96’dan 6/96’ya düştü ve medyan gecikme 100 ms kaldı. 50 gölge fizik testinde motor hedefleri bit düzeyinde aynı kaldı. [Karma PPO](../../sonuclar/egitim/balance4-dogrula/kor_test.csv) · [Eşikli PPO](../../sonuclar/egitim/walk4-gated-dogrula/kor_test.csv) · [IMU doğrulaması](../../sonuclar/imu-guvenlik/kalibre_kor_test.csv)

### Grafikler ve görsel kanıtlar
![Şekil 5. Eşlenmiş itme koşullarında IMU, gövde eğimi ve sapma profilleri](../../sonuclar/eslesmis_imu_profili.png)

Kırmızı kuvvet oku gövde merkezinde ve itmenin yönünde çizilir. Gerçek Mac ekranında kullanıcı oku gördü. [Canlı prova kanıtı](Canli_Prova_Kaniti.md)

### Teknik değerlendirme
Yanal 4 N duruş toparlanması tekrar edilebildi. Ön-arka duruş ve yürürken 4 N hâlâ yetersiz. Ayakta kalma, kararlı yürüyüşe dönme ve hedef güzergâha dönme ayrı sonuçlardır.

### Mevcut sınırlamalar
Gösterilen ölçümler simülasyon içindir. IMU kalibrasyonunun 35 erken tespiti kaçırması ve yeni yürüyüş politikasının 4 N kabulünü geçmemesi nedeniyle aktif entegrasyon doğrulanmadı.

## 5. Çizgi izleme

### Hocamızın isteği
Çizgiye göre yürüyüşü ve geri besleme mekanizmasını göstermek.

### Gerçekleştirdiğimiz çalışma
Düz, açılı ve virajlı parkurlarda konum ve sentetik görüntü yöntemlerini karşılaştırdık.

### Kullanılan yöntem ve algoritma
Konum yöntemi robotun hedef çoklu çizgisine işaretli dik uzaklığını ve ilerideki teğet yönünü hesaplar. Açı hatası ve yanal hata ile dönüş komutu üretilir. Sentetik yöntem 96×64 gri görüntü oluşturur, koyu çizgi satır merkezlerini doğrusal uyumla birleştirir ve görüntü ofseti ile eğiminden dönüş üretir. İki modda komut 10 Hz güncellenir ve dönüş ±0,60 rad/s ile sınırlanır. Çizgi kaybında görüntü modu sıfır hız komutu verir. [Parkur kodu](../../deneyler/parkur.py) · [Görüntü algoritması](../../microduck-bitirme/cizgi_izleme.py)

### Deney koşulları
Her parkur/mod için ±5 cm ve 0 başlangıç ofseti ile ±16° ve 0 yön farkının dokuz bileşimi. Süre 15 s, kabul düşmeden ≥0,65 m ilerleme ve RMS dik sapma ≤5 cm.

### Ölçülen sonuçlar
| Parkur | Konum, geçiş / ortalama RMS | Sentetik görüntü, geçiş / ortalama RMS |
| --- | --- | --- |
| Düz | 9/9 · 3,63 cm | 9/9 · 3,27 cm |
| Açılı | 9/9 · 3,58 cm | 9/9 · 3,16 cm |
| Virajlı | 9/9 · 2,47 cm | 9/9 · 2,52 cm |

### Grafikler ve görsel kanıtlar
![Şekil 6. Parkurlarda hedef çizgi ve ölçülen güzergâhlar](../../sonuclar/parkur.png)

### Teknik değerlendirme
İki yöntem de toplam 27/27 geçti. Açılı parkur düz zemin üzerindeki eğik çizgidir. Yeni haricî kuvvet sonrası güzergâha dönüş sonuçları Bölüm 7’dedir. [Ham parkur tablosu](../../sonuclar/parkur_ozet.csv)

### Mevcut sınırlamalar
Görüntü sentetik ışın modelinden gelir. Gerçek kamera gürültüsü, aydınlatma ve yere eğim etkisi ölçülmedi.

## 6. Açık kaynak ve teknik altyapı

### Hocamızın isteği
Kullanılan model, simülasyon, eğitim altyapısı ve ortak geliştirme düzenini belgelemek.

### Gerçekleştirdiğimiz çalışma
Model kökenini, lisans kanıtını, eğitim checkpoint’lerini ve tekrar komutlarını kaydettik. Ekip görevleri ayrı Git dallarında takip edildi.

### Kullanılan yöntem ve algoritma
MuJoCo ve Open Duck Mini v2 depo lisans metinleri Apache 2.0. İncelenen Open Duck Playground ve Open Duck Reference Motion Generator revizyonlarında depo geneli lisans teyit edilemedi. Playground’daki bazı kaynak dosyaları Apache 2.0 bildiriyor. Polinom katsayısına özgü lisans doğrulanamadı. [Lisans incelemesi](../06_Lisans.md) · [MuJoCo lisansı](https://github.com/google-deepmind/mujoco/blob/main/LICENSE) · [Open Duck Mini v2 lisansı](https://github.com/apirrone/Open_Duck_Mini/blob/v2/LICENSE)

### Deney koşulları
Apple Silicon ARM64, 8 mantıksal CPU, 16 GiB RAM, Python 3.12.7, MuJoCo 3.17.0, NumPy 2.5.4, ONNX Runtime 1.31.1, JAX 0.12.0.1, Optax 0.2.8. Kullanılan hazır model BEST_WALK_ONNX_2.onnx. Ortamda upstream runner TensorFlow ve eski çarpışma API’si uyumsuzluğu nedeniyle doğrudan tamamlanamadı. [Ortam probu](../../sonuclar/egitim/ortam.json)

### Ölçülen sonuçlar
Native MuJoCo ve CPU JAX/Optax ile dört PPO koşusunda 557.056 kontrol geçişi işlendi. 21 ağırlık/optimizer dosya çifti kaydedildi. Duman denemesinde 1.024 adımlık checkpoint’ten 1.536 adıma devam edildi. Hazır ONNX ağırlıkları sabit tutuldu, PPO bacak eylemlerine eklenen ayrı bir politika öğrendi. Hazır ONNX’in birebir eğitim checkpoint’i doğrulanamadı. [Model envanteri](../proje-yonetimi/MODEL_INVENTORY.md) · [Eğitim raporu](../Egitim_Dogrulama_Raporu.md)

### Grafikler ve görsel kanıtlar
![Şekil 7. CPU PPO koşularında eğitim ödülünün kayıtlı hareketli medyanı](../../sonuclar/egitim/ilerleme.png)

### Teknik değerlendirme
Checkpoint kaydetme ve yeniden yükleme çalıştı. Eğitim ödülü, kör 4 N veya koşma kabulünün yerine geçmez. Kaynak ve kanıtlar [GitHub kaydı](https://github.com/furkaanakbar/microduck/tree/gelistirme/model-egitimi-raporu), [kurulum](../../SETUP.md) ve [devir belgesi](../proje-yonetimi/HANDOFF.md) üzerinden paylaşılır.

### Mevcut sınırlamalar
GPU/Metal üzerinde tam eğitim ölçülmedi. Donanım gerçek robot deneyleri bu rapora dahil değildir. Teyit edilemeyen dış lisanslar açık kalıyor.

## 7. Ek yetenek testleri

### Hocamızın isteği
Düşme sonrasında kalkma ve ayaktayken sapma sonrası güzergâha dönüşü mevcut kontrolcülerle ayrı sınamak.

### Gerçekleştirdiğimiz çalışma
Dört itme yönünde iki yürüyüş kontrolünü fizik açıkken düşme sonrasında da sürdürdük. Düz çizgide sabit komutu, konum ve görüntü tabanlı çizgi izlemeyi eşlenmiş bozulmalarda karşılaştırdık.

### Kullanılan yöntem ve algoritma
Düşme deneyi yükseklik ve gövde eğimiyle işaretlenir. Aynı simülasyon durumunda 0,15 m/s komutu sürer. Güzergâh deneyinde Bölüm 5’teki mevcut denetleyiciler çalışır. Özel kalkış durumu veya ek rota kontrolcüsü eklenmedi.

### Deney koşulları
**A. Kalkma.** Dört yön, her yönde üç faz ve iki model. Düşmede kuvveti kestik ve mevcut fizik durumuna dokunmadan 8 s izledik. Kalkma, 1 s boyunca z ≥0,13 m ve eğim ≤20°. Tekrar yürüyüş, bu pencere içinde ≥5 cm ileri ilerleme.

**B. Güzergâh.** Üç kontrol × beş koşul × üç başlangıç. Hedef y=0 ve +x yönü. Kayganlık sürekli. Rüzgâr ve itme 3–4 s, ölçüm en çok 12 s. Koridor dışına çıktıktan sonra güzergâha dönüş, 4 s sonrasında 1 s boyunca |y| ≤5 cm ve |yön hatası| ≤10°. Bir koşu son 1 s içinde ayakta ≥5 cm ilerlerse kontrollü ilerleme ayrıca kaydedilir. [Önceden kaydedilen protokol](Ek_Test_Protokolu.md)

### Ölçülen sonuçlar
**A. Kalkma.** Temel politika ile 12/12, yön-duyarlı politika ile 11/12 koşu düştü. 23 düşüşün **0/23’ünde kalkma veya yeniden yürüyüş** görüldü. Yön-duyarlı sol itmelerden biri ayakta kaldı ve kalkma paydasına girmedi. [Kalkma tablosu](../../sonuclar/hoca-ek/kalkma_ozet.csv) · [Ham iz](../../sonuclar/hoca-ek/kalkma_iz.csv)

**B. Güzergâh.** Her hücre **güzergâha dönen / koridordan çıkan / kontrollü ilerleyen** koşu sayısıdır. Her senaryo ve kontrol üç kez koşuldu.

| Koşul | Normal yürüyüş | Konumla izleme | Sentetik görüntüyle izleme |
| --- | --- | --- | --- |
| Normal zemin | 0 / 3 / 3 | 0 / 0 / 3 | 0 / 0 / 3 |
| Kaygan zemin | 0 / 3 / 3 | 1 / 3 / 3 | 1 / 1 / 3 |
| Kısa 8 m/s rüzgâr | 0 / 3 / 3 | 0 / 3 / 3 | 3 / 3 / 3 |
| 2 N itme | 0 / 3 / 3 | 0 / 3 / 3 | 3 / 3 / 3 |
| 4 N itme | 0 / 3 / 0 | 0 / 3 / 0 | 0 / 3 / 0 |

Üç modelde 4 N koşularının tamamı düştü (9/9). 2 N öncesi/sırası/sonrası ortalama yanal RMS, normal yürüyüşte 1,76/6,75/28,30 cm ve görüntü modunda 1,18/4,71/4,46 cm. Aynı pencerelerde yön RMS normalde 1,83/9,80/20,62°, görüntüde 1,35/3,86/6,48°. Görüntü modunda 2 N sonrası koridor koşulu etkinin bitiminden 3,86–5,16 s sonra tamamlandı. Tüm koşullar için üç pencerenin RMS değerleri [güzergâh özetinde](../../sonuclar/hoca-ek/guzergah_ozet.csv) ve [ham konum/yön izinde](../../sonuclar/hoca-ek/guzergah_iz.csv) bulunur.

### Grafikler ve görsel kanıtlar
![Şekil 8. Dört itme yönünde düşüş sonrası gövde yüksekliği](../../sonuclar/hoca-ek/kalkma.png)

![Şekil 9. Hedef çizgi ve gerçekleşen güzergâhlar, ilk eşlenmiş başlangıç](../../sonuclar/hoca-ek/guzergah.png)

### Teknik değerlendirme
Düşme algılama deneyi durdurabilen bir sınır kontrolüdür. İncelenen yürüyüş kodunda otomatik ayağa kalkış rutini bulunmadı. Sabit hız komutu itme ve rüzgârda ileri hareketi sürdürebildi. Çizgiye geri dönmek için mevcut görüntü geri beslemesi, bu kısa rüzgâr ve 2 N örneklerinde işe yaradı.

### Mevcut sınırlamalar
Bazı düşüşlerde kök yüksekliği zemin referansının altına indi. Kalkış bulgusu mevcut sahne ve temas modeliyle sınırlıdır. Güzergâh sonuçları doğrusal y=0 parkuruna ve üç eşlenmiş başlangıca aittir. Kaygan zemin tüm deney boyunca etkili olduğundan son pencere zemin normale döndükten sonraki bir ölçüm değildir. Bu testler 44 ölçütlük kabul hesabının dışında tutuldu.

## 8. Son Mac canlı sunum provası

### Hocamızın isteği
Çalışmaların MacBook’ta canlı gösterilmesi ve gözlenen sonucun sayısal koşuldan ayrılması.

### Gerçekleştirdiğimiz çalışma
Ekip üyesi Microduck_Sunum.command ile pasif prova ve 15 bölümlük canlı oturumu tamamladı. İtme okunu doğrudan ekranda gördü.

### Kullanılan yöntem ve algoritma
Mac’te mjpython, launch_passive, fizik adımı ve viewer.sync döngüsü kullanıldı. Kuvvet oku yalnız etkin kuvvet vektörü bulunduğunda sahneye çizilir. [Başlatıcı](../../Microduck_Sunum.command) · [Sunum kodu](../../sunum.py)

### Deney koşulları
MuJoCo 3.17.0 ve etkileşimli Mac Terminal. Duruşta sağ/sol 4 N ayrı, ardından varsayılan 15 bölüm.

### Ölçülen sonuçlar
Terminal kaydında makro düşmedi ve başlangıca 7 cm kaldı. Normal, yavaş, hızlı, dönüş, durma ve iki stil düşmeden tamamlandı. Duruşta her iki yönde toparlanma 1 s. Kayganda son sapma −5,19 cm (tepe 6,00 cm), 8 m/s rüzgârda +55,69 cm (tepe 55,79 cm). Yürüyüş itmesinde düşüşle 0,88 s’de kesilme kaydedildi. Moonwalk ve Thriller tamamlandı, koşma deneyi düştü. Oturum kabuk istemine geri döndü. [Kişisel yollar çıkarılmış prova kaydı](Canli_Prova_Kaniti.md)

### Grafikler ve görsel kanıtlar
**Ekran gözlemi.** Kullanıcı canlı 15 bölümü ve kuvvet okunu doğruladı. İki stilin normal yürüyüşten görsel olarak belirgin ayrılmadığını bildirdi. **Terminal kanıtı.** Süre, sapma, düşme durumu ve koreografi bitişi kaydedildi.

### Teknik değerlendirme
#32 kuvvet oku ve #44 canlı sunum kısmi durumdan tamamlanmışa geçti. Fiziksel olarak kararlı çalışan iki stil görsel kabul maddelerini açık bıraktı.

### Mevcut sınırlamalar
Canlı prova kullanıcı gözlemi ve Terminal kaydıyla belgelendi. Ekran videosu, okun dört yönünün tümü için ayrıca puanlama ve bağımsız stil gözlemcisi yok.

## Sonuç ve sunum kararı

| Hocanın dört ana maddesi | Durum | Karar gerekçesi |
| --- | --- | --- |
| Yürüme makrosu ve motor döngüleri | Tamam | Durum geçişleri, 14 motor ve ayak temas fazları ölçüldü |
| Yürüme kontrol sistemi ve çevre | Tamam, simülasyon kapsamında | Geri besleme, faz eşlemeli motor farkı ve düşme taraması belgelendi |
| Farklı hareketler | Kısmi | Kontrol ve danslar çalışıyor. İki stilin görsel ayrımı ile gerçek koşma açık |
| IMU ve 4 N | Kısmi | Duruşta iki yanal yön tekrarlandı. Ön/arka duruş, yürürken 4 N ve etkin IMU entegrasyonu açık |

**Kabul kaydı.** Başlangıç %63,6 → ilk geliştirme %79,5 → ikinci geliştirme %79,5 → üçüncü geliştirme %79,5 → canlı prova güncellemesi **%84,1**. Mevcut dağılım 37 tamam, 5 kısmi ve 2 eksik. Eksik iki ölçüt gerçek koşma ve yürürken 4 N toparlanmadır. [44 maddelik karşılaştırma](Kabul_Guncellemesi.md) · [İlk geliştirme denetimi](../Kabul_Denetimi.md) · [İkinci denetim](../Ikinci_Kabul_Denetimi.md) · [Üçüncü denetim](../Ucuncu_Kabul_Denetimi.md)

**Başarılı gösterimler.** Yürü-dön-geri, normal/yavaş/hızlı yürüyüş, dönüş, durma, çizgi izleme, kaygan ve rüzgârlı ortamda ayakta kalma, duruşta sağ/sol 4 N ve kuvvet oku. Moonwalk ve Thriller canlı tamamlandı. Subay ve mizahi stil prototipleri fizik açıkken gösterilebilir. Görsel ayrım gözlemi sunumda belirtilmelidir.

**Başarısız veya açık deneyler.** Duruşta ön/arka 4 N, yürürken güvenilir 4 N, kararlı koşma ve düşüşten kalkma. Güzergâha dönüş yalnız bazı kuvvet ve kontrol kombinasyonlarında ölçüldü. IMU’nun aktif kontrol bağlantısı ile iki dış deponun genel lisansı açık.

**Eğitim ilerlemesi.** Native CPU PPO’da öğrenme, kayıt, yükleme ve kör değerlendirme hattı çalıştı. Yeni modeller kabulü geçmediği için varsayılan kontrolcüler korundu.

**Sonraki hedefler.** Yürürken dört yönlü itmede ve ön/arka duruşta toparlanma, koşmada tekrarlanan uçuş, güvenli IMU tetikleme ve ayırt edilebilir görsel stil. Düşüş sonrası kalkış ayrı hareket denetimi olarak ele alınabilir. Güzergâha dönüşün farklı başlangıç, kuvvet ve yönlerde doğrulanması ayrı çalışma kalemidir.


## Sonraki araştırma eki

Aktif kalkma adaylarını ve dış etkenli rota denetleyicisini kapsayan ayrı çalışma [kalkma ve rota sonuç raporunda](../Kalkma_Rota_Gelistirme.md) yer alır. Bu araştırma başlıkları 44 ölçütlük kabul hesabının dışında tutuldu.

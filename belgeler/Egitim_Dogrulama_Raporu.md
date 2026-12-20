# Microduck · Politika eğitimi ve bütünleşik doğrulama

Üç hedef ve eşik denetimli bir tekrar için MuJoCo ortamında PPO eğitimleri tamamlandı. Hazır ONNX öğretmen olarak sabit tutuldu. Yeni adaylar varsayılan kontrolcüye alınmadan önce farklı başlangıçlarla ölçüldü. Sonuçları eğitim ödülünden ayrı değerlendiriyoruz.

[Eğitim kaynağı, ortam, donanım ve komutlar](Model_Egitimi.md) · [CPU/JAX/MuJoCo ölçümü](../sonuclar/egitim/ortam.json) · [Eğitim eğrileri](../sonuclar/egitim/ilerleme.png)

| Eğitim | Kontrol geçişi | Süre | Ortalama geçiş/sn | Kör test için seçilen checkpoint |
| --- | ---: | ---: | ---: | --- |
| walk4 | 196,608 | 509.7 s | 386 | [adim_00196608.npz](../sonuclar/egitim/walk4/adim_00196608.npz) |
| balance4 | 131,072 | 374.2 s | 350 | [adim_00065536.npz](../sonuclar/egitim/balance4/adim_00065536.npz) |
| run | 196,608 | 603.7 s | 326 | [adim_00131072.npz](../sonuclar/egitim/run/adim_00131072.npz) |
| walk4-gated | 32,768 | 34.7 s | 944 | [adim_00016384.npz](../sonuclar/egitim/walk4-gated/adim_00016384.npz) |

İlk üç çalıştırmanın ölçülen uçtan uca hızları 326–386 kontrol geçişi/s. Aynı hız doğrusal sürse 1 milyon geçiş 0.72–0.85 saat, 10 milyon 7.2–8.5 saat. Upstream runner’daki 150 milyon geçiş sayısına sadece yerel CPU hattının hızını uygularsak 4.5–5.3 gün çıkar. Bu değer upstream MJX hızını, aynı genelleme düzeyini veya gerekli eğitim bütçesini ölçmez. İlk 1.024 adım ve optimizer dosyasından 1.536'ya devam etme kanıtı [duman çıktısında](../sonuclar/egitim/duman/progress.jsonl).

## 4 N bağımsız doğrulaması

1 s itme ve 3 s toparlanma korunuyor. Eğitime ve checkpoint seçimine katılmayan iki tohumda her yön ve kontrol için 54 eşlenmiş koşu kullanıldı.

| Eğitim | Hız | Kontrol | İtmesiz | Öne | Arkaya | Sağa | Sola |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| walk4 | 0.15 m/s | onnx | 54/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| walk4 | 0.15 m/s | ppo | 0/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| walk4 | 0.15 m/s | yon_referans | 54/54 | 0/54 | 0/54 | 0/54 | 6/54 |
| balance4 | 0.00 m/s | onnx | 54/54 | 0/54 | 0/54 | 54/54 | 54/54 |
| balance4 | 0.00 m/s | ppo | 54/54 | 0/54 | 0/54 | 53/54 | 53/54 |
| balance4 | 0.15 m/s | onnx | 54/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| balance4 | 0.15 m/s | ppo | 0/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| balance4 | 0.15 m/s | yon_referans | 54/54 | 0/54 | 0/54 | 0/54 | 6/54 |
| walk4-gated | 0.15 m/s | onnx | 54/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| walk4-gated | 0.15 m/s | ppo | 54/54 | 0/54 | 0/54 | 0/54 | 0/54 |
| walk4-gated | 0.15 m/s | yon_referans | 54/54 | 0/54 | 0/54 | 0/54 | 5/54 |

| Eğitim / koşul | 2 N sağ | 2 N sol | 3 N sağ | 3 N sol |
| --- | ---: | ---: | ---: | ---: |
| walk4 / yon_referans | 54/54 | 54/54 | 24/54 | 50/54 |
| walk4 / ppo | 0/54 | 0/54 | 0/54 | 0/54 |
| balance4 / yon_referans | 54/54 | 54/54 | 24/54 | 50/54 |
| balance4 / ppo | 8/54 | 0/54 | 0/54 | 0/54 |
| walk4-gated / yon_referans | 54/54 | 54/54 | 30/54 | 49/54 |
| walk4-gated / ppo | 54/54 | 54/54 | 0/54 | 0/54 |

İlk yürüyüş ve karma PPO adayları itmesiz yürüyüşte regresyon gösterdi. Yeni walk4-gated eğitiminde aktörün katkısı, ölçülen gövde eğimi ve hız nominal bölgeden uzaklaşınca devreye girecek biçimde baştan yeniden eğitildi. Ayrı seçim ve kör tohumları kullanıldı. [Eşikli PPO ham kabul](../sonuclar/egitim/walk4-gated-dogrula/kor_test.csv)

[Yürüyüş ham kabul](../sonuclar/egitim/walk4-dogrula/kor_test.csv) · [Dört yön ham kabul](../sonuclar/egitim/balance4-dogrula/kor_test.csv)

## Koşma bağımsız doğrulaması

| Kontrol | Ayakta | Koşma kabulü | Medyan ileri hız | ≥20 ms uçuşların toplamı | En uzun uçuş |
| --- | ---: | ---: | ---: | ---: | ---: |
| onnx | 4/4 | 0/4 | 0.111 m/s | 0 | 0 ms |
| ppo | 4/4 | 0/4 | 0.035 m/s | 0 | 0 ms |

Seçilen koşma adayı ayakta kaldı fakat ileri hız ve uçuş üretmedi. Eğitim ödülünde ayakta kalmak pozitif katkı veriyor ve uçuş kabulü zorunlu bir bölüm sonu şartı olarak kodlanmadı. Bu nedenle eğitim ödülü tek başına kararlı koşmaya kanıt oluşturmaz.

[Koşma ham kabul](../sonuclar/egitim/run-dogrula/kor_test.csv)

## IMU emniyet eşiği

Adaylar iki yeni test kümesinde karşılaştırıldı. ‘Erken’ 250 ms içinde. Yanlış alarm itmesiz koşu düzeyinde, gecikme sadece erken algılanan koşuların medyanı.

| Yöntem | Model | 4 N erken algılama | İtmesiz yanlış alarm | Gecikme |
| --- | --- | ---: | ---: | ---: |
| Koruma kapısı | mevcut | 347/384 | 6/96 | 100 ms |
| Koruma kapısı | guard | 297/384 | 4/96 | 100 ms |
| Zor negatif kalibrasyonu | mevcut | 348/384 | 10/96 | 100 ms |
| Zor negatif kalibrasyonu | kalibre | 349/384 | 6/96 | 100 ms |

Yeni IMU kararı aktif kontrol akışına geçirilmedi. 50 eşlenmiş fizik koşusunda çevrim içi skorlar toplu skorlarla eşleşti ve motor hedefleri bit düzeyinde aynı kaldı. Kapı bir bölümde tek olaya izin veriyor, sakin pencere dolmadan yeniden kurulmuyor ve bölüm sıfırlamasında geçmişi temizliyor. [Kapı kör testi](../sonuclar/imu-guvenlik/kor_test.csv) · [Kalibrasyon kör testi](../sonuclar/imu-guvenlik/kalibre_kor_test.csv) · [Gölge fizik testi](../sonuclar/imu-guvenlik/golge_test.csv)

## Stiller, canlı prova ve ortak çalışma

Mevcut iki kararlı aday korundu ve yeni stil optimizasyonu yapılmadı. [Subay videosu](../sonuclar/ucuncu/stil_korumali/subay_korumali.gif) · [Subay motor grafiği](../sonuclar/ucuncu/stil_korumali/motor.png) · [Mizahi video](../sonuclar/ucuncu/stil_temkinli/sener-sen_ritim.gif) · [Mizahi motor grafiği](../sonuclar/ucuncu/stil_temkinli/stil_ritim_motor.png)

Kullanıcı Mac Terminal’de pasif küre penceresini doğruladı. Microduck başlatıcısına aynı pasif akış için seçmeli prova eklendi. 15 penceresiz bölüm ve mevcut regresyonlar tekrar çalıştı. Canlı Macro, robot, kuvvet oku ve tam 15 bölüm kullanıcı Terminal provası bekliyor. [Tek blok canlı prova](Canli_Sunum_Teshisi.md#kullanıcı-testi-ve-microduck-pasif-prova-yolu)

Eğitim, IMU, sunum ve rapor ayrı dallarda ve çalışma dizinlerinde yürütüldü. Aktif Moonwalk kodu çalışma kapsamı dışında kaldı.

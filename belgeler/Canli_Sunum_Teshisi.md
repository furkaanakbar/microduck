# MacBook canlı MuJoCo sunumu

Apple Silicon üzerinde sanal ortamın Python’u MuJoCo 3.17.0’ı yükledi. Boş XML modeli oluşturuldu. Hata bu boş modelin 32×32 görüntüleyicisi açılırken `CGLChoosePixelFormat` içinde `invalid CoreGraphics connection` olarak tekrarlandı. Aynı oturumdaki `mjpython sunum.py --sure .2 normal` denemesinde süreç SIGABRT (6) ile kapandı. Böylece hata robot XML’i, ONNX veya itme okuna gerek kalmadan yeniden üretildi. Mac ekran oturumu üzerinden etkileşimli Terminal denemesi yapılmadığı için CoreGraphics bağlantısının temel nedeni kesinleşmedi.

- [MuJoCo Python viewer ve macOS gereksinimi](https://mujoco.readthedocs.io/en/stable/python.html)

## Mac üzerinde etkileşimli prova

Mac’in fiziksel ekranındaki açık kullanıcı oturumunda Terminal ile depo klasörüne geç.

```bash
cd "$HOME/Documents/ChatGPT/Microduck/Microduck-Gelistirme"
"$HOME/duck-env/bin/python" -m pip show mujoco
file "$HOME/duck-env/bin/python" "$HOME/duck-env/bin/mjpython"
./Microduck_Sunum.command --liste
./Microduck_Sunum.command --sure 3 normal
./Microduck_Sunum.command --durus --kontrol durus-adaptif --yon sol itme
./Microduck_Sunum.command
```

Önce normal demosunda bir MuJoCo penceresi açılmasını kontrol et. Duruş demosunda kırmızı okun sol yönlü 4 N sırasında görünmesini ve kuvvet kalkınca kaybolmasını kontrol et. Ardından başlatıcıdaki 15 bölümü varsayılan sırayla çalıştır. Yürü–dön–geri bölümü tamamlanınca sonraki bölüme geçmek için o pencereyi kapat.

Normal pencere Terminal’de de açılamazsa `"$HOME/duck-env/bin/mjpython" -m mujoco.viewer` ile MuJoCo’nun kendi boş görüntüleyicisini aç. Bu test de çökerse hata proje dışında tekrarlanmış olur. Python ve MuJoCo’nun ARM64 kurulumunu kontrol et ve hatayı Mac Terminal çıktısıyla kaydet. Varsayılan 15 bölüm ve kuvvet oku için canlı kabul bu kontrollerden sonraya kalır. Karşılaştırma GIF ve AVI’leri CPU’da MuJoCo gövde geometrilerinden üretildi.

## Üçüncü paket prova kaydı

`deneyler/sunum_kontrol.py` normal başlatıcının 15 bölüm sırasını ve dört yönde fizik adımları sırasında üretilen `MjvScene` okunun tipini, eksenini ve kuvvet kesilince silinmesini doğruluyor. Boş modelin 32×32 görüntüleyicisi ve kısa `mjpython` denemesi ayrı süreçlerde ölçülüyor. [Ölçüm çıktısı](../sonuclar/ucuncu/sunum_ucuncu.json).

Gerçek Mac Terminal'inde sırasıyla şu komutlarla ekran kanıtını kaydet:

```bash
./Microduck_Sunum.command --liste
./Microduck_Sunum.command --sure 3 normal
./Microduck_Sunum.command --durus --kontrol durus-adaptif --yon sag itme
./Microduck_Sunum.command --durus --kontrol durus-adaptif --yon sol itme
./Microduck_Sunum.command
```

Normal pencere açılırsa sağ ve sol itme sırasında kırmızı okun kuvvet yönünde çıktığını, kuvvet kesildikten sonra kaybolduğunu ve tam gösterimde 15 bölümün açıldığını gözle. Terminal çıktısı ile kısa ekran kaydını aynı deney notuna ekle. Boş model de açılamazsa ilk hata metnini ve macOS/Python mimarisini kaydet.

## Kullanıcı testi ve Microduck pasif prova yolu

Furkan'ın etkileşimli Mac Terminal testinde MuJoCo 3.17.0 üzerinde `viewer.launch()` çağrısı `RuntimeError: Caught an unknown exception!` ile durdu. Aynı makinede `mjpython`, `viewer.launch_passive(model, data)`, `mj_step()` ve `viewer.sync()` ile kırmızı küre ekranda hareket etti. Bu, en azından pasif görüntülemenin o ekran oturumunda çalıştığını doğrular. Önceki CoreGraphics hatası render bağlamı açılamayan otomasyon sürecinde boş modelle üretildi. Yönetilen `launch()` istisnasının temel nedeni kesinleşmedi. İki hata çıktısı farklı başlatma yollarından geldi.

Microduck girişinde normal sahneler, ayrı süreçteki makro ve mevcut danslar pasif pencere kullanıyor. Yeni `pasif-prova` bölümü aynı başlatıcı ve pencere yoluyla kırmızı küre çalıştırır. Varsayılan 15 bölümün içine eklenmedi. Önceki otomasyon sonucu canlı kabul yerine kullanılamaz.

Etkileşimli Mac Terminal'de proje dizini bu çalışma alanındaysa aşağıdaki bloğu tek seferde kullan. Her komut başarıyla dönerse sıradaki açılır.

```bash
cd "$HOME/Documents/ChatGPT/Microduck/Microduck-Egitim-Rapor" &&
./Microduck_Sunum.command --sure 4 pasif-prova &&
./Microduck_Sunum.command --sure 4 normal &&
./Microduck_Sunum.command --durus --kontrol durus-adaptif --yon sag itme &&
./Microduck_Sunum.command --durus --kontrol durus-adaptif --yon sol itme &&
./Microduck_Sunum.command
```

1. Kürede hareketi gör. Pasif pencere açılmazsa hata proje sahnesi ve ONNX olmadan aynı başlatıcıda tekrarlanmıştır.
2. Normal bölümde robotun görülmesini ve ilerlemesini kontrol et. Küre çalışıp burada hata olursa ilk hata metniyle Microduck sahnesi, model yükleme ve çizim yolunu ayırabiliriz.
3. Duruş testlerinde 4 N sırasında okun görünüp doğru yöne bakmasını ve kuvvet bitince kaybolmasını gözle.
4. Tam akışta makro bitince pencereyi kapat ve 15 bölümün açılışını kaydet. Terminalin bölüm başlıkları sıra kanıtıdır; pencereyi ve oku doğrulamak için ekrandaki davranışı ayrıca not et.

- [MuJoCo pasif viewer, macOS ve mjpython](https://mujoco.readthedocs.io/en/stable/python.html)

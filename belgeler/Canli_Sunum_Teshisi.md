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

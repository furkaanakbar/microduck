# Model eğitimi: kaynak, çalıştırma ve kabul sınırları

## Hazır politikanın kökeni

`BEST_WALK_ONNX_2.onnx` dosyası Open Duck Mini v2 deposunda var. Bu kaynak ağacında dosyayı ekleyen commit `981750b`. ONNX Runtime incelemesinde giriş `obs [1,101]`, çıkış `continuous_actions [1,14]`, özel model metadata anahtarları boş çıktı. Çalışılan depo ağaçlarında bu ağırlıkla eşleşen Orbax eğitim checkpoint'i, optimizer durumu, eğitim tohumu ve birebir eğitim konfigürasyonu bulunmadı. `polynomial_coefficients.pkl` referans hareket verisi. Microduck deney NPZ’leri kontrolcü artıklarıdır. İkisi de bu hazır ONNX’in eğitim checkpoint’i olarak kullanılmaz.

Open Duck Playground `b9be205` içinde v2 `runner.py`, joystick ve standing ortamları ve Brax PPO temelli `common/runner.py` mevcut. Bu, açıkça görülebilen bir eğitim hattı. Hazır ONNX'i üreten çalıştırmayla birebir aynı konfigürasyon olduğu doğrulanmadı. Ortak runner Berkeley Humanoid PPO ayarını seçiyor, `--restore_checkpoint_path` ile Orbax snapshot istiyor ve checkpoint anında TensorFlow/tf2onnx export çağırıyor. Son üç geliştirme turunda hazır politika bu nedenle ve upstream eğitim hattı doğrulanmadığı için dondurulup deneysel kontrolcü katmanları kıyaslandı. Yeni CPU hattı bu deneylerden farklı olarak fizik ortamında gradient ile politika ağırlıklarını güncelliyor.

## MacBook üzerindeki deneyler

- Apple Silicon ARM64, 8 mantıksal CPU, 16 GiB RAM, Python 3.12.7. JAX 0.12.0.1 sistemde `CpuDevice(id=0)` gördü. Basit JIT işlemi doğru sonucu verdi ve MuJoCo 3.17.0 model adımı ilerledi. MJX CPU'da boş düşüş modelinde 32 adım çalıştı; ilk derleme dahil 6,287 s, sonraki 31 adım 0,058 s. Bu, tam robot MJX eğitimi hızını ölçmez. [Makine probu](../sonuclar/egitim/ortam.json) · [MJX duman testi](../sonuclar/egitim/mjx_duman.json).
- Upstream runner, değiştirilmemiş geçici kaynak kopyasında TensorFlow importunda durdu. Joystick ortamını doğrudan import etmek de bu kurulumda `mujoco_playground._src.collision` modülü yok diye durdu. Brax, MJX, JAX ve MuJoCo import edilebildi. Bu iki hata simülasyonun veya CPU'nun çalışmadığı anlamına gelmez.
- Kaynak paketin `pyproject.toml` dosyası `jax[cuda12]` talep ediyor. Mac ARM64 için NVIDIA CUDA arka ucu yok. Apple Metal desteği resmî JAX tablosunda deneysel ve kullanılan JAX/MJX ile çalıştırılmadı. CUDA ve Metal performansı bu raporda ölçülmüş kabul edilmez. Upstream temiz kurulum denemesi bu oturumda paket dizininden setuptools getirilemediği için bağımlılık çözümüne kadar ilerlemedi.
- **Uygulanan eğitim:** MuJoCo native fizik CPU'da deney çalıştırıyor. JAX/Optax CPU, PPO ile durum-bağımlı 10 bacak çıkışlı MLP öğreniyor. Hazır ONNX öğretmen hedefi sabit ve öğrenilen eylem sınırlı bir artık politika olarak ekleniyor. Eğitilen nesne ayrı bir politika checkpoint'i. Önceki kazanç taraması ve orijinal ONNX'i birebir sürdürme işlemi ayrı yöntemlerdir.
- 20 ms politika adımında MuJoCo 2 ms fizik alt adımları kullanılıyor. Yürüyüş/duruşta kuvvet büyüklükleri 0, 2, 3 ve 4 N, yönler dört eksen ve 1 s etki, başlangıçlar farklı fazlardan. Actor kuvvetin test etiketini almaz. Koşma ödülü temas yokluğu boyunca uçuş ve destek ayağı değişimini izler. Başarı değerlendirmesi mevcut 7 s, en az üç 20 ms uçuş, en az iki destek değişimi, hız ve eğim ölçütlerine göre yapılır.
- Duman testi 1.024 adımda ağırlık hareketini kaydetti; optimizer dosyasından 1.536 adıma devam edildi. Resume eğitim adımını, ağırlıkları ve optimizer durumunu geri yükler. Simülasyon bölümü yeniden başlar; bit düzeyinde aynı rastgele akış garanti edilmez.
- Her 32.768 kontrolde ağırlık `.npz` ve optimizer `.opt` eşleştirilerek kaydedildi. Kontrol adımı ve fizik alt adımı farklı birimlerdir. Bağımsız kabul sonuçları ve ölçülen hızdan yapılan hesaplama tahmini nihai rapordadır. Pilotun adım sayısı üretim eğitiminin yeterli olacağını göstermez.

Resmî kaynaklar:

- [Open Duck Playground kaynak ağacı](https://github.com/apirrone/Open_Duck_Playground/tree/b9be205ac64488c23504ca42e5ec790337adeec3)
- [Open Duck Mini v2 kaynak ağacı](https://github.com/apirrone/Open_Duck_Mini/tree/b23317a485b3cec7d8417f352478778b3475173c)
- [JAX desteklenen platformlar](https://docs.jax.dev/en/latest/installation.html#supported-platforms)
- [Apple Metal eklentisi](https://developer.apple.com/metal/jax/)

## Tekrar çalıştırma

Eğitim ve değerlendirme, ayrı çalışma ağacından yapılır. Model/PRM yolları [SETUP.md](../SETUP.md) ve [envanterde](proje-yonetimi/MODEL_INVENTORY.md). Checkpoint kayıtlarına yazılmasını istemiyorsan farklı bir çıktı dizini seç.

```bash
export JAX_PLATFORMS=cpu OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="${TMPDIR:-/tmp}/microduck-matplotlib"
python="$HOME/duck-env/bin/python"
"$python" -m pip install --dry-run --no-index -r egitim/requirements-cpu.txt
"$python" egitim/ortam.py
"$python" egitim/ppo_cpu.py walk4 --steps 1024 --save-every 512 --out /tmp/microduck-ppo-smoke
"$python" egitim/ppo_cpu.py walk4 --steps 1536 --save-every 512 --out /tmp/microduck-ppo-smoke --resume /tmp/microduck-ppo-smoke/adim_00001024.npz
```

Tam eğitimler aynı betikte yürüyüş için `walk4 --steps 196608 --envs 4 --save-every 32768`, karma dört yön için `balance4 --steps 131072 --envs 4 --save-every 32768 --seed 41009` ve koşma için `run --steps 196608 --envs 4 --save-every 32768 --seed 41017` ile çalıştırılır. Her çalıştırmada `--out` ayrı klasör alır. Araya başka bir bayrak girmedikçe varsayılan yürüyüş tohumu 41001'dir.

```bash
"$python" egitim/ppo_dogrula.py walk4 sonuclar/egitim/walk4 --out /tmp/microduck-walk-kabul
"$python" egitim/ppo_dogrula.py balance4 sonuclar/egitim/balance4 --out /tmp/microduck-balance-kabul
"$python" egitim/ppo_dogrula.py run sonuclar/egitim/run --out /tmp/microduck-run-kabul
```

Seçim, bağımsız kabul setini kullanmadan ayrı tohum ve bekleme sürelerinde yapılır. Koşu ile 4 N sayılarının yorumunda etki süresi ve kabul ölçütleri [önceki deney kaydındaki](proje-yonetimi/EXPERIMENTS.md) gibidir. Aktif IMU entegrasyonu, algılayıcının bağımsız testte erken hassasiyeti korumasından ve yanlış alarmlardaki değişimin doğrulanmasından sonra ele alınır.

İlk yürüyüş ve karma adaylarında itmesiz doğrulama geriledikten sonra yeni bir `walk4 --gated --steps 32768 --save-every 16384 --seed 41071` eğitimi açıldı. Aktörün katkısı sakin yürüyüşte gövde eğimi ve hızdan sınırlandı. Bu koşu ayrı `walk4-gated` çıktı dizininde yer alır. Değerlendirme için `ppo_dogrula.py walk4 sonuclar/egitim/walk4-gated --selection-seed 412109 --blind-seeds 412141 412149 --out /tmp/microduck-gated-kabul` kullanılır.

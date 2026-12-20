# Microduck

## Geliştirme ve deney paketi

- [Sonuç ve 44 maddelik kabul denetimi](belgeler/Kabul_Denetimi.md)
- [Kurulum, deneylerin yeniden çalıştırılması ve birleşik sunum](belgeler/Calistirma.md)
- [Kontrol sistemi, motor verisi, IMU, yürüyüş stilleri ve parkur algoritmaları](belgeler/Kontrol_ve_Algoritmalar.md)
- [Orijinal teknik denetim](belgeler/Baslangic_Denetimi.md)
- [Lisans doğrulamaları](belgeler/06_Lisans.md)

Aşağıdaki bölüm, ilk uzak dalın mimari incelemesini korur.

## İçindekiler

- [Yürüme Sistemi ve Kontrol Mimarisi](#yürüme-sistemi-ve-kontrol-mimarisi)
  - [1. Yürüme Makrosunun İçeriği](#1-yürüme-makrosunun-içeriği)
  - [2. Yürüme Çeşitleri (Gait / Walking Modes)](#2-yürüme-çeşitleri-gait--walking-modes)
  - [3. Kontrol Sistemi Diyagramı](#3-kontrol-sistemi-diyagramı)
  - [4. Kontrol Sistemindeki Motorlar](#4-kontrol-sistemindeki-motorlar)
  - [Yorum ve Kapsam Notları](#yorum-ve-kapsam-notları)

## Yürüme Sistemi ve Kontrol Mimarisi

Bu bölüm, `furkaanakbar/microduck` deposundaki yürüme/locomotion akışını ve bu akışı kullanan “makro” betiklerini açıklar. Analiz sırasında depo `main` dalında, `2f9de74` commit’inde ve `origin/main` ile aynı durumdaydı.

Dış bağımlılıkların analiz edilen yerel sürümleri:

| Bileşen | Yerel konum / dosya | Commit / not |
|---|---|---|
| Microduck betikleri | `~/microduck` | `2f9de74`, `origin/main` ile aynı |
| MuJoCo + ONNX çalışma zamanı | `~/Open_Duck_Playground/playground/open_duck_mini_v2` | `b9be205` |
| Eğitim / referans deposu | `~/Open_Duck_Mini` | `b23317a`, `v2` dalı |
| Yürüme politikası | `~/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx` | Sunum betiğinde varsayılan politika |

> Terim notu: Kodda `walk_macro()` gibi tek bir makro fonksiyonu yoktur. Burada “yürüme makrosu”, `yuru_don_geri.py` içindeki sıralı yürüme akışını, onu görselleştiren wrapper’ı ve üst seviye sunum betiğini kapsayan orkestrasyon olarak ele alınmıştır.

### 1. Yürüme Makrosunun İçeriği

#### 1.1 Depo içindeki bileşenler

| Bileşen / değişken / parametre / fonksiyon | Tür | Dosya:satır | Değer / imza | Görev |
|---|---|---|---|---|
| `DuckSim` | sınıf | `duck_sim.py:19` | `class DuckSim` | ONNX yürüme politikasını MuJoCo içinde çalıştıran temel API. |
| `DuckSim.__init__(playground_dir, onnx_path)` | metod | `duck_sim.py:20-42` | `playground_dir`, `onnx_path` | Playground yolunu `sys.path`’e ekler, `MjInfer` oluşturur, floating-base ve baş eklem adreslerini saklar. |
| `MjInfer(..., standing=False)` | çağrı | `duck_sim.py:25-30` | `standing=False` | Projeyi yürüme modunda başlatır; ayakta-duruş modunu devre dışı bırakır. |
| `_qadr` | öznitelik | `duck_sim.py:35` | floating-base qpos adresi | Robotun dünya konum/yaw verisine `qpos` içinden erişim sağlar. |
| `_yaw_prev`, `yaw_total` | öznitelik | `duck_sim.py:36-37` | radyan | quaternion yaw’unu sarılmaz (unwrapped) toplam açıya çevirir; 180° dönüş kontrolünde kullanılır. |
| `_counter` | öznitelik | `duck_sim.py:38` | tamsayı | Policy tick zamanlaması için simülasyon adım sayacı. |
| `head_joint_ids` | sözlük | `duck_sim.py:39-42` | `neck_pitch`, `head_pitch`, `head_yaw`, `head_roll` | Baş eklemlerinin `qpos` adreslerini tutar. |
| `_yaw()` | metod | `duck_sim.py:45-47` | quaternion → yaw | Gövde yönünü (yaw) okur. |
| `time` | özellik | `duck_sim.py:49-51` | `mj.data.time` | Simülasyon zamanını döndürür. |
| `pose()` | metod | `duck_sim.py:53-56` | `(x, y, z, yaw_total)` | Makro kararlarının girdisi olan konum, yükseklik ve yön ölçümü. |
| `head()` | metod | `duck_sim.py:58-60` | baş eklem qpos değerleri | Baş durumunu okuma yardımcısı. |
| `DuckSim.step(...)` | metod | `duck_sim.py:63-77` | `vx=0, vy=0, wz=0`, 4 baş komutu, `seconds=0.02` | Komut vektörünü yazar, MuJoCo adımını ilerletir, `decimation` aralığında policy çalıştırır, yaw birikimini günceller. |
| `m.commands[:]` | komut vektörü | `duck_sim.py:67` | `[vx, vy, wz, neck_pitch, head_pitch, head_yaw, head_roll]` | Yürüme ve baş komutlarını `MjInfer`’a aktarır. |
| `_policy_tick()` | metod | `duck_sim.py:79-99` | gözlem → eylem → `data.ctrl` | Gait fazını ilerletir, ONNX çıkarımı yapar, motor hedeflerini hız sınırıyla uygular. |
| `head_offsets` | sınıf özniteliği | `duck_sim.py:101` | `None` | Ayarlanırsa `ctrl[5:9]` üzerine eklenen baş offset’i; repo demoları bunu ayarlamaz. |
| `run(seconds, **cmd)` | metod | `duck_sim.py:103-106` | süre + komutlar | Belirtilen süre boyunca `step()` çağrısını tekrarlar. |
| `demo(playground_dir, onnx_path)` | fonksiyon | `duck_sim.py:109-121` | `plan = [ileri, sola don, saga don, dur]` | En az komut setiyle ileri/dönüş/durma demosu çalıştırır. |
| `main(playground, onnx, mesafe=1.0)` | fonksiyon | `yuru_don_geri.py:14-54` | `mesafe=1.0 m` | Ana yürüme makrosu: ileri git, dur, 180° dön, başlangıça dön. |
| `yaz(ad, t0)` | iç fonksiyon | `yuru_don_geri.py:20-22` | adım adı, başlangıç zamanı | Aşama süresini, göreli x/y’yi ve derece cinsinden yönü yazdırır. |
| `dustu()` | iç fonksiyon | `yuru_don_geri.py:24-25` | `pose()[2] < 0.10` | Düşme tespiti; makro döngülerini sonlandırır. |
| `mesafe` | parametre | `yuru_don_geri.py:14`, `:29` | varsayılan `1.0 m` | İleri yürüme hedef uzaklığı. |
| `init(self, *a, **k)` | monkey-patch | `yuru_don_geri_pencere.py:16-21` | viewer açar | `DuckSim.__init__` sonrası pasif viewer, kamera ve zaman referansı kurar. |
| `step(self, *a, **k)` | monkey-patch | `yuru_don_geri_pencere.py:24-34` | orijinal `step` + görselleştirme | Kamerayı robota göre günceller, viewer senkronizasyonu ve gerçek zaman temposu sağlar. |
| `_init`, `_step` | global | `yuru_don_geri_pencere.py:13` | orijinal metodlar | Monkey-patch sırasında eski metodları saklar. |
| `DuckSim.son` | global | `yuru_don_geri_pencere.py:18`, `:43` | son `DuckSim` örneği | Makro bitince viewer’ın açık kalmasını sağlar. |
| `UP, DOWN, LEFT, RIGHT, Z` | sabit | `klavye_pencere.py:20` | `265, 264, 263, 262, 90` | MuJoCo viewer tuş kodları. |
| `cmd` | global sözlük | `klavye_pencere.py:21` | `dict(vx=0.0, wz=0.0)` | Kilitlenen (latched) klavye komutu. |
| `tus(key)` | fonksiyon | `klavye_pencere.py:24-37` | tuş kodu | Ok tuşlarıyla `vx`/`wz` artırıp azaltır, `Z` ile durdurur. |
| `max_sn` | parametre | `klavye_pencere.py:40`, `:46` | `None` veya saniye | İsteğe bağlı simulasyon süresi sınırı. |
| `DT` | sabit | `microduck_gorsel_deney.py:14` | `0.02 s` | Deney adımı; her adımda `step(seconds=DT)` çağrılır. |
| `DUSME_Z` | sabit | `microduck_gorsel_deney.py:15` | `0.10 m` | Düşme eşiği. |
| `ETKI_BASLANGICI` | sabit | `microduck_gorsel_deney.py:16` | adım `150` | İtme/rüzgâr etkisinin başladığı adım. |
| `ITME_BITISI` | sabit | `microduck_gorsel_deney.py:17` | adım `200` | Yanal itmenin bittiği adım. |
| `ADIM_SAYISI` | sabit | `microduck_gorsel_deney.py:18` | `500` | Bir denemenin azami adım sayısı. |
| `BEKLEMELER` | sabit | `microduck_gorsel_deney.py:19` | `(1.00, 1.12, 1.24, 1.36, 1.48)` | Politikanın ayaga kalkıp dengeye gelmesi için beklenen süreler; toplu taramada kullanılır. |
| `Kosul` | dataclass | `microduck_gorsel_deney.py:22-27` | `ad, surtunme=0.60, itme=0.0, ruzgar=None` | Bir görsel deneme koşulunu tanımlar. |
| `DEMOLAR` | sözlük | `microduck_gorsel_deney.py:30-45` | 12 adlandırılmış `Kosul` | `--goster` ile seçilebilir zemin/itme/rüzgâr senaryoları. |
| `geometri(...)` | fonksiyon | `microduck_gorsel_deney.py:48-53` | sahne geometrisi | Viewer üzerine kutu/ok gibi yardımcı geometri çizer. |
| `baglanti(...)` | fonksiyon | `microduck_gorsel_deney.py:56-58` | iki nokta + kalınlık | Referans rota ve iz çizgilerini oluşturur. |
| `DeneyGorunumu` | sınıf | `microduck_gorsel_deney.py:61-126` | `__init__`, `guncelle` | Yürüme rotasını, sapmayı, itme/rüzgâr oklarını ve metinleri görselleştirir. |
| `dene(...)` | fonksiyon | `microduck_gorsel_deney.py:129-183` | `sim, kosul, bekleme, pencere=None, iz=None` | Bir denemeyi çalıştırır, ölçüm sözlüğü döndürür. |
| `sim.step(vx=0.15, seconds=DT)` | komut | `microduck_gorsel_deney.py:157` | sabit ileri hiz | Tüm görsel denemelerde yürüme komutu budur. |
| `main()` | fonksiyon | `microduck_gorsel_deney.py:186-227` | CLI | Tek demo (`--goster`) veya tüm koşullar + itme taraması için CSV üretir. |
| `yeni_sim()` | iç fonksiyon | `microduck_gorsel_deney.py:198-199` | `DuckSim(...)` | Her deneme için yeni simülasyon örneği oluşturur. |
| `tarama` | generator | `microduck_gorsel_deney.py:211-216` | `mu ∈ {0.60, 0.15}`, `yon ∈ {-1,+1}`, `yarim ∈ 1..12` | İtme büyüklüğü taraması: `yon * yarim / 2`. |
| `Tespit` | dataclass | `arayuz.py:13-18` | `t, gorunur, x=0.0, y=0.0` | Görüş modülü ile denetleyici arasındaki veri sözleşmesi; mevcut yürüme demolarında henüz kullanılmıyor. |
| `proje`, `playground`, `politika` | shell değişkeni | `Microduck_Sunum.command:4-6` | `$HOME/...` yolları | Sunum için proje, Playground ve ONNX politika yolları. |
| `deney`, `mjpython` | shell değişkeni | `Microduck_Sunum.command:8-9` | betik ve interpreter yolu | Görsel deney betiği ve macOS `mjpython` yolu. |
| dosya varlık kontrolü | shell döngüsü | `Microduck_Sunum.command:11-16` | gerekli 5 dosya | Eksik dosya varsa sunumu durdurur. |
| `deney_ac()` | shell fonksiyonu | `Microduck_Sunum.command:24-27` | etiket + demo adı | `microduck_gorsel_deney.py --goster <mod>` çağrısını kısaltır. |

#### 1.2 Makro aşamaları

| Aşama | Tetikleme / koşul | Komut | Dosya:satır |
|---|---|---|---|
| Isınma / denge | Sabit `1.0 s` | `sim.run(1.0)` → varsayılan sıfır komutlar | `yuru_don_geri.py:16` |
| İleri yürüme | Başlangıçtan uzaklık `< mesafe`, süre `< 30 s`, düşme yok | `sim.step(vx=0.15)` | `yuru_don_geri.py:27-31` |
| Durma | Sabit `1.0 s` | `sim.run(1.0)` | `yuru_don_geri.py:33-36` |
| 180° dönüş | Kalan açı `> 0.10 rad`, süre `< 15 s`, düşme yok | `sim.step(wz=clip(kalan*2.0, 0.3, 1.0))`; ardından `sim.run(0.5)` | `yuru_don_geri.py:38-45` |
| Başlangıça dönüş | Uzaklık `> 0.10 m`, süre `< 30 s`, düşme yok | `sim.step(vx=0.15)`; ardından `sim.run(0.5)` | `yuru_don_geri.py:47-52` |
| Rapor | Makro bitimi | düşme bayrağı ve başa uzaklık yazdırılır | `yuru_don_geri.py:53-54` |

#### 1.3 Çekirdek policy katmanı (dış bağımlılık)

| Bileşen | Dosya:satır | Değer / davranış | Görev |
|---|---|---|---|
| `MJInferBase.__init__` | `~/Open_Duck_Playground/playground/open_duck_mini_v2/mujoco_infer_base.py:8-128` | `sim_dt=0.002`, `decimation=10`, `model.opt.timestep=0.002` | MuJoCo modelini kurar, 50 Hz kontrol çözünürlüğü sağlar (`0.002 * 10 = 0.02 s`). |
| `actuator_names` | `mujoco_infer_base.py:29-31` | XML’deki 14 aktüatör adı | Motor sırasını belirler. |
| `default_actuator` | `mujoco_infer_base.py:121-128` | `home` keyframe `ctrl` değeri | Policy eyleminin eklendiği nötr pozisyon. |
| `MjInfer.__init__` | `~/Open_Duck_Playground/playground/open_duck_mini_v2/mujoco_infer.py:17-65` | `standing`, `action_scale=0.25`, `dof_vel_scale=0.05`, `max_motor_velocity=5.24 rad/s` | Policy parametrelerini ve komut aralıklarını kurar. |
| `PolyReferenceMotion` | `mujoco_infer.py:35-36` | yalnızca `standing=False` ise oluşturulur | Referans hareket katsayılarını yükler. |
| `OnnxInfer(onnx_model_path, awd=True)` | `mujoco_infer.py:38` | `obs` girdi adı | ONNX politikasını CPU üzerinde çalıştırır. |
| `action_filter` | `mujoco_infer.py:33`, `:205-206` | `LowPassActionFilter(50, cutoff=37.5)` | Tanımlıdır ancak inference’daki `push/get_filtered_action` çağrıları yorum satırıdır; eylem filtrelenmeden kullanılır. |
| `COMMANDS_RANGE_X` | `mujoco_infer.py:40` | `[-0.15, 0.15] m/s` | İleri/geri hiz komutu aralığı. |
| `COMMANDS_RANGE_Y` | `mujoco_infer.py:41` | `[-0.2, 0.2] m/s` | Yanal hiz komutu aralığı. |
| `COMMANDS_RANGE_THETA` | `mujoco_infer.py:42` | `[-1.0, 1.0] rad/s` | Dönme hizi komutu aralığı. |
| Baş komut aralıkları | `mujoco_infer.py:44-47` | neck `[-0.34, 1.1]`, pitch `[-0.78, 0.78]`, yaw `[-1.5, 1.5]`, roll `[-0.5, 0.5]` | Klavye baş-kontrol modunda kullanılır. |
| `get_obs(data, command)` | `mujoco_infer.py:67-103` | gyro + accelerometer + komut + eklem durumları + eylem geçmişi + motor hedefleri + temas + faz | ONNX politikasının gözlem vektörünü oluşturur. |
| `accelerometer[0] += 1.3` | `mujoco_infer.py:74` | sabit ofset | İvme ölçümünü eğitim dağılımına yaklaştırır. |
| `imitation_i` | `mujoco_infer.py:54`, `:176-179` | `phase_frequency_factor` ile artar, `PRM.nb_steps_in_period` modunda sarar | Gait fazı indeksi. |
| `imitation_phase` | `mujoco_infer.py:55`, `:182-197` | `[cos(2πi/N), sin(2πi/N)]` | Gözleme eklenen dönemsel faz işareti. |
| `phase_frequency_factor` | `mujoco_infer.py:60`, `:126-128` | varsayılan `1.0`; `p` ile `+0.1`, `m` ile `-0.1` | GaitTempo’yu klavye ile ayarlar. |
| `policy.infer(obs)` | `mujoco_infer.py:203`, `duck_sim.py:85` | eylem vektörü | 14 motor için hedef sapması üretir. |
| `motor_targets = default_actuator + action * action_scale` | `mujoco_infer.py:212-214`, `duck_sim.py:89` | `action_scale=0.25` | Policy çıkışını motor hedef pozisyonuna çevirir. |
| Hız sınırı | `mujoco_infer.py:14`, `:216-227`, `duck_sim.py:90-92` | `USE_MOTOR_SPEED_LIMITS = True`; `5.24 * (0.002 * 10) = 0.1048 rad/tick` | Hedeflerde ani sıçramayı engeller; `DuckSim._policy_tick()` bu sınırı koşulsuz uygular. |
| `data.ctrl` | `mujoco_infer.py:231`, `duck_sim.py:93` | 14 motor hedefi | MuJoCo position actuator’larına komut verir. |
| PRM verisi | `poly_reference_motion_numpy.py:5-119` | `period=0.54 s`, `fps=50`, `nb_steps_in_period=27`, `startend_double_support_ratio=1.0` | Referans hareket aralıklarını ve faz uzunluğunu tanımlar. |
| PRM hız ızgarası | yerel `.pkl` üzerinden okundu | `dx: [-0.148, 0.222]`, `dy: [-0.111, 0.111]`, `dtheta: [-1.111, 1.222]` | Eğitimde kullanılan hız ızgarasını gösterir. |
| `PRM.get_reference_motion(...)` | `mujoco_infer.py:81-82`, `:97` | yorum satırı | Referans hareket hesaplanıyor ama inference gözlemine eklenmiyor; yalnızca faz kullanılıyor. |
| `home` keyframe | `scene_flat_terrain.xml:39-75` | 14 `ctrl` değeri | Başlangıç motor hedefleri: `0.002, 0.053, -0.63, 1.368, -0.784, 0, 0, 0, 0, -0.003, -0.065, 0.635, 1.379, -0.796`. |

### 2. Yürüme Çeşitleri (Gait / Walking Modes)

Sistemde ayrı ayrı eğitilmiş yürüyüş stilleri yoktur. Tek ONNX politikası, `vx/vy/wz` komutları ve `imitation_phase` girdisiyle hareket üretir. Aşağıdaki “modlar” komut uzayının kullanım biçimleridir.

| Mod / komut | Komut değeri | Policy aralığı | Tetiklenme / çağrılma | Kullanıldığı yer | Not |
|---|---:|---|---|---|---|
| İleri yürüme | `vx > 0` | `[-0.15, 0.15]` | `sim.step(vx=0.15)` veya klavye UP | `duck_sim.py:112`, `yuru_don_geri.py:30`, `microduck_gorsel_deney.py:157`, `klavye_pencere.py:25-26` | Makro ve tüm görsel denemeler sabit `0.15` kullanır. |
| Geri yürüme | `vx < 0` | `[-0.15, 0.15]` | Klavye DOWN ile `vx -= 0.15` | `klavye_pencere.py:27-28` | `yuru_don_geri.py` içindeki “geri yuru” aşaması teknik olarak negatif `vx` değil, 180° dönüşten sonra pozitif `vx` komutudur. |
| Yanal kayma | `vy ≠ 0` | `[-0.2, 0.2]` | `MjInfer.key_callback` klavye modunda | `mujoco_infer.py:117-120`, `:152-154` | Bu depodaki `klavye_pencere.py` yalnızca `vx/wz` gönderir; `vy` kullanılmaz. |
| Sola dönüş | `wz > 0` | `[-1.0, 1.0]` | `sim.step(wz=1.0)` veya klavye LEFT | `duck_sim.py:113`, `klavye_pencere.py:29-30` | Makroda `wz=clip(kalan*2.0, 0.3, 1.0)` ile kapanır. |
| Sağa dönüş | `wz < 0` | `[-1.0, 1.0]` | `sim.step(wz=-1.0)` veya klavye RIGHT | `duck_sim.py:114`, `klavye_pencere.py:31-32` | Makroda 180° dönüş tek yöndeki `wz` ile yapılır. |
| Dur / denge | tüm komutlar `0` | — | `sim.run(...)` varsayılan komutla veya klavye `Z` | `duck_sim.py:115`, `klavye_pencere.py:33-34` | Duruş, `1.0 s` ısınma ve aşama aralarındaki `0.5 s` oturtma süreleriyle kullanılır. |
| Baş kontrolü | `neck_pitch/head_pitch/head_yaw/head_roll` | `mujoco_infer.py:44-47` | `MjInfer` klavye callback’inde `h` ile mod değişimi | `mujoco_infer.py:105-154`, `duck_sim.py:63-67`, `:98-99` | Bu depodaki demolar baş komutu göndermez; `head_offsets` elle ayarlanmadığı sürece baş komutları yalnızca gözleme girer. |
| Ayakta-duruş modu | `standing=True` | — | `MjInfer(..., standing=True)` | `mujoco_infer.py:23-24`, `:35-36`, `:175` | `DuckSim` bunu kullanmaz; `False` ile yürüme modunda çalışır. |
| Gait fazı hızlandırma/yavaşlatma | `phase_frequency_factor ±= 0.1` | varsayılan `1.0` | `MjInfer` klavye `p` / `m` | `mujoco_infer.py:60`, `:126-128`, `:176` | Faz indeksinin ilerleme hızını değiştirir. |

#### Görsel deney koşulları

Bunlar ayrı yürüyüş stilleri değil; aynı `vx=0.15` yürüme komutunun altında uygulanan çevre/bozucu senaryolardır.

| `DEMOLAR` anahtarı | `sürtünme` | `itme` | `rüzgar` | Etki / tetikleme | Dosya:satır |
|---|---:|---:|---:|---|---|
| `normal` | 0.60 | 0.0 | `None` | Referans yürüyüş; bozucu yok | `microduck_gorsel_deney.py:32` |
| `zemin_030` | 0.30 | 0.0 | `None` | Zemin sürtünmesi 0.30 | `:33`, `:133` |
| `kaygan` | 0.15 | 0.0 | `None` | Kaygan zemin; görsel mavi alan çizilir | `:34`, `:69`, `:88-91`, `:133` |
| `cok_kaygan` | 0.08 | 0.0 | `None` | Çok kaygan zemin | `:35`, `:133` |
| `itme` | 0.60 | 2.0 | `None` | Adım 150–199 arası yanal kuvvet | `:36`, `:153-154` |
| `kaygan_itme` | 0.15 | 2.0 | `None` | Kaygan zemin + yanal itme | `:37`, `:133`, `:153-154` |
| `dusme` | 0.60 | 4.0 | `None` | Daha güçlü yanal itme; düşme senaryosu | `:38`, `:153-154` |
| `durgun_hava` | 0.60 | 0.0 | 0.0 | Rüzgâr ortamı açılır ama hız sıfırdır | `:39`, `:134-136`, `:155-156` |
| `ruzgar_4` | 0.60 | 0.0 | 4.0 | Adım 150’den itibaren yanal rüzgâr | `:40`, `:155-156` |
| `ruzgar` | 0.60 | 0.0 | 8.0 | Adım 150’den itibaren güçlü yanal rüzgâr | `:41`, `:155-156` |
| `ters_ruzgar` | 0.60 | 0.0 | -8.0 | Rüzgâr yönü tersine çevrilir | `:42`, `:104`, `:156` |
| `kaygan_ruzgar` | 0.15 | 0.0 | 8.0 | Kaygan zemin + yanal rüzgâr | `:43`, `:133-136`, `:155-156` |

#### Sunum makrosunun çalıştırma sırası

| Sıra | Etiket | Çağrı | Dosya:satır |
|---:|---|---|---|
| 1/7 | `Yürü, dön ve geri gel` | `PYTHONPATH=. "$mjpython" yuru_don_geri_pencere.py "$playground" "$politika"` | `Microduck_Sunum.command:21-22` |
| 2/7 | `Normal yürüyüş` | `--goster normal` | `:29` |
| 3/7 | `Kaygan zemin` | `--goster kaygan` | `:30` |
| 4/7 | `2 N yanal itme` | `--goster itme` | `:31` |
| 5/7 | `Kaygan zemin ve 2 N yanal itme` | `--goster kaygan_itme` | `:32` |
| 6/7 | `Yanal hava akışı` | `--goster ruzgar` | `:33` |
| 7/7 | `4 N itme ile düşme` | `--goster dusme` | `:34` |

### 3. Kontrol Sistemi Diyagramı

```mermaid
flowchart LR
    subgraph Girdi["1. Girdi / tetikleyici"]
        A1["CLI argumanlari<br/>playground, ONNX, mesafe"]
        A2["Klavye tuslari<br/>UP, DOWN, LEFT, RIGHT, Z"]
        A3["Deney kosullari<br/>surtunme, itme, ruzgar"]
    end

    subgraph Makro["2. Makro / durum makinesi"]
        B1["yuru_don_geri.main()<br/>ileri -> dur -> 180 don -> geri"]
        B2["microduck_gorsel_deney.dene()<br/>500 adim, vx=0.15"]
        B3["DuckSim.run() / step()<br/>komut vektoru uretir"]
    end

    subgraph Kontrol["3. Kontrol / policy"]
        C1["MjInfer.commands<br/>vx, vy, wz, neck, head_pitch,<br/>head_yaw, head_roll"]
        C2["get_obs()<br/>gyro, accelerometer, komut, qpos/qvel,<br/>eylem gecmisi, motor hedefleri,<br/>temas, imitation_phase"]
        C3["OnnxInfer.infer(obs)<br/>BEST_WALK_ONNX_2.onnx"]
        C4["motor_targets = default_actuator<br/>+ action * action_scale"]
        C5["hiz limiti: 5.24 * 0.02 rad/tick<br/>head_offsets varsa bas hedeflerine eklenir"]
    end

    subgraph Fizik["4. MuJoCo / cikti"]
        D1["data.ctrl<br/>14 position actuator"]
        D2["eklem qpos/qvel,<br/>taban pose, ayak temasi"]
    end

    subgraph Geri["5. Geri bildirim"]
        E1["_yaw() -> yaw_total"]
        E2["pose() -> mesafe / dusme esigi 0.10"]
        E3["get_gyro / get_accelerometer<br/>get_feet_contacts"]
        E4["imitation_i -> cos/sin faz"]
    end

    A1 --> B1
    A2 --> B3
    A3 --> B2
    B1 --> B3
    B2 --> B3
    B3 --> C1
    C1 --> C2
    C2 --> C3
    C3 --> C4
    C4 --> C5
    C5 --> D1
    D1 --> D2

    D2 --> E1
    D2 --> E2
    D2 --> E3
    D2 --> E4
    E1 --> B1
    E2 --> B1
    E2 --> B2
    E3 --> C2
    E4 --> C2
```

### 4. Kontrol Sistemindeki Motorlar

Aktüatör sırası XML’deki `<actuator>` blokundan gelir ve `duck_sim.py` / `mujoco_infer.py` bu sırayı doğrudan `data.ctrl` üzerine yazar. Tüm aktüatörler `position` tipindedir ve `inheritrange="1"` olduğu için kontrol aralığı bağlı eklemin `range` değerinden alınır.

Ortak sınıf parametreleri (`open_duck_mini_v2.xml:43-50`): `kp=13.37`, `kv=0`, `forcerange="-3.23 3.23"`, `damping=0.56`, `frictionloss=0.068`, `armature=0.027`. Politika tarafındaki ek sınırlar: `action_scale=0.25` (`mujoco_infer.py:31`) ve `max_motor_velocity=5.24 rad/s` (`mujoco_infer.py:58`), yani tick başına azami hedef değişimi `0.1048 rad`’dır.

| # | Tam motor / aktüatör adı | Bağlı eklem / eksen | Görev ve etki | Kontrol yeri | Limit / parametre |
|---:|---|---|---|---|---|
| 1 | `left_hip_yaw` | `left_hip_yaw`, sol kalça yaw | Sol bacağın yatay düzlemde yön/adım genişliğini ayarlar. | `DuckSim._policy_tick()` → `data.ctrl[0]` | Eklem aralığı `[-0.5236, 0.5236] rad` (~±30°); `kp=13.37`, kuvvet `±3.23`. |
| 2 | `left_hip_roll` | `left_hip_roll`, sol kalça roll | Sol bacakta frontal düzlemde ağırlık aktarımı ve denge. | `DuckSim._policy_tick()` → `data.ctrl[1]` | `[-0.4363, 0.4363] rad` (~±25°). |
| 3 | `left_hip_pitch` | `left_hip_pitch`, sol kalça pitch | Sol bacağın ileri-geri salınımı; adım atışı ve gövde desteği. | `DuckSim._policy_tick()` → `data.ctrl[2]` | `[-1.2217, 0.5236] rad` (~-70°…+30°). |
| 4 | `left_knee` | `left_knee`, sol diz | Sol diz fleksiyonu; swing fazında ayak yüksekliği ve inişte yumuşatma. | `DuckSim._policy_tick()` → `data.ctrl[3]` | `[-1.5708, 1.5708] rad` (~±90°). |
| 5 | `left_ankle` | `left_ankle`, sol ayak bileği | Sol ayağın yer teması, topuk-ayak parmağı geçişi ve itme. | `DuckSim._policy_tick()` → `data.ctrl[4]` | `[-1.5708, 1.5708] rad` (~±90°). |
| 6 | `neck_pitch` | `neck_pitch`, boyun pitch | Baş/boynun öne-arkaya eğilmesi; yürüme demolarında komut verilmez. | `DuckSim._policy_tick()` → `data.ctrl[5]`; `head_offsets` ayarlanırsa `duck_sim.py:98-99` | Eklem `[-0.3491, 1.1345] rad`; `MjInfer` komut aralığı `[-0.34, 1.1]`. |
| 7 | `head_pitch` | `head_pitch`, baş pitch | Başın öne-arkaya bakışı. | `DuckSim._policy_tick()` → `data.ctrl[6]`; `head_offsets` varsa eklenir | Eklem `[-0.7854, 0.7854] rad`; `MjInfer` aralığı `[-0.78, 0.78]`. |
| 8 | `head_yaw` | `head_yaw`, baş yaw | Başın sağa-sola dönüşü; görsel deneylerde yön vurgusu için kullanılabilir. | `DuckSim._policy_tick()` → `data.ctrl[7]`; `head_offsets` varsa eklenir | Eklem `[-2.7925, 2.7925] rad`; `MjInfer` komut aralığı `[-1.5, 1.5]`. |
| 9 | `head_roll` | `head_roll`, baş roll | Başın yana eğilmesi. | `DuckSim._policy_tick()` → `data.ctrl[8]`; `head_offsets` varsa eklenir | Eklem `[-0.5236, 0.5236] rad`; `MjInfer` aralığı `[-0.5, 0.5]`. |
| 10 | `right_hip_yaw` | `right_hip_yaw`, sağ kalça yaw | Sağ bacağın yatay düzlemde yön/adım genişliğini ayarlar. | `DuckSim._policy_tick()` → `data.ctrl[9]` | `[-0.5236, 0.5236] rad` (~±30°). |
| 11 | `right_hip_roll` | `right_hip_roll`, sağ kalça roll | Sağ bacakta frontal denge ve ağırlık aktarımı. | `DuckSim._policy_tick()` → `data.ctrl[10]` | `[-0.4363, 0.4363] rad` (~±25°). |
| 12 | `right_hip_pitch` | `right_hip_pitch`, sağ kalça pitch | Sağ bacağın ileri-geri salınımı; adım atışı ve gövde desteği. | `DuckSim._policy_tick()` → `data.ctrl[11]` | `[-0.5236, 1.2217] rad` (~-30°…+70°). |
| 13 | `right_knee` | `right_knee`, sağ diz | Sağ diz fleksiyonu; swing yüksekliği ve iniş yumuşatması. | `DuckSim._policy_tick()` → `data.ctrl[12]` | `[-1.5708, 1.5708] rad` (~±90°). |
| 14 | `right_ankle` | `right_ankle`, sağ ayak bileği | Sağ ayağın temas/topuk-parmak geçişi ve itme. | `DuckSim._policy_tick()` → `data.ctrl[13]` | `[-1.5708, 1.5708] rad` (~±90°). |

Aktüatör tanımlarının kaynağı: `~/Open_Duck_Playground/playground/open_duck_mini_v2/xmls/open_duck_mini_v2.xml:486-500`. Eklem aralıkları aynı dosyada sol bacak için `:117-194`, boyun/baş için `:223-266`, sağ bacak için `:322-399` satırlarındadır.

### Yorum ve Kapsam Notları

- Kodda “yürüme makrosu” adlı tek bir sembol bulunmadığından, bu terim yukarıda `yuru_don_geri.py` + `yuru_don_geri_pencere.py` + `Microduck_Sunum.command` orkestrasyonu olarak tanımlanmıştır.
- `yuru_don_geri.py:47-51` içindeki “geri yuru” aşaması, gövde 180° döndükten sonra hâlâ `vx=0.15` komutudur; negatif `vx` kullanılmaz.
- `arayuz.py` içindeki `Tespit`, görüş–denetleyici sözleşmesidir; mevcut yürüme demolarında okunmaz veya yazılmaz.
- `head_offsets` mekanizması `duck_sim.py:98-99` içinde vardır, ancak bu depodaki hiçbir yürüme demosu bunu ayarlamaz.
- `mujoco_infer.py:81-82` ve `:97` içindeki `PRM.get_reference_motion(...)` çağrıları yorum satırıdır; inference sırasında referans hareket vektörü değil, yalnızca `imitation_phase` gözleme eklenir.
- `joints_properties.xml` alternatif varsayılanlar (`kp=17.8`, `forcerange ±3.35`) içerir; ancak `scene_flat_terrain.xml`, `open_duck_mini_v2.xml` dosyasını include ettiği için çalışan modelde `open_duck_mini_v2.xml:43-50` değerleri geçerlidir.
- `Microduck_Sunum.command:4` proje yolunu `$HOME/duck-proje` olarak sabitler; bu analiz `~/microduck` kopyasında yapıldı. Betiği çalıştırmadan önce `proje` değişkeninin kullanılacak kopyayı gösterdiği doğrulanmalıdır.
- `mujoco_infer.py:33` içindeki `LowPassActionFilter` tanımlı olsa da `:205-206` satırlarında kullanımı yorum satırıdır; dolayısıyla mevcut yürüme akışında eylem filtrelenmez.
- Satır numaraları, analiz sırasındaki yerel repo/commit durumuna aittir; dış bağımlılıklar güncellenirse kaydırılabilir.

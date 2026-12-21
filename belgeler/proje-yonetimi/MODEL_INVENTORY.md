# Model, varlık ve checkpoint envanteri

| Varlık | Kaynak ve kimlik | Rol |
| --- | --- | --- |
| Open Duck Mini v2 ONNX | `~/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx`, kaynak revizyonu `b23317a485b3cec7d8417f352478778b3475173c`. SHA-256 `3c606f9381a1710cc8fecdb7442787dcbfce3ee9bc02a6f1224774ab2b3a1067`. | Hazır 14 eylemli yürüyüş politikası. Denenen katmanlar bu ağı sabit tuttu. Bu ONNX’in tam eğitim koşulları ve orijinal checkpoint’i doğrulanmadı. |
| Playground v2 sahnesi | `~/Open_Duck_Playground/playground/open_duck_mini_v2/xmls/scene_flat_terrain.xml`, `b9be205ac64488c23504ca42e5ec790337adeec3`. | XML, sensör ve aktüatörler, 50 Hz politika ve 500 Hz fizik düzeni. |
| Referans katsayı verisi | Aynı Playground revizyonunda `playground/open_duck_mini_v2/data/polynomial_coefficients.pkl`. SHA-256 `5850c0610ed89e2860e7047f9ee27d8412462e1199752952c3c2a0efd2cb7a25`. | Faz ve referans hareket. Doğrulanmış upstream kopyadan okunur. |
| Referans hareket üreteci | [Open_Duck_reference_motion_generator](https://github.com/apirrone/Open_Duck_reference_motion_generator), lisans denetimi `3d7bc6fd80e6c35587b2a5279314d946cf63456b`. | Kaynak incelemesi. Simülasyon Playground’daki katsayı dosyasını okur. |

Dış ONNX ve PKL Microduck deposunda kopya olarak yer almaz. Open Duck Mini v2 ve MuJoCo Apache-2.0 kaynak dosyaları doğrulandı. Playground ve üreteç için depo düzeyindeki lisans ile katsayıya özel lisans açık. [Lisans ayrıntıları](../06_Lisans.md).

| Sürüm / deney | Depoda izlenen checkpoint | Tip ve durum |
| --- | --- | --- |
| Önceki duruş ve yürüyüş artığı | [itme_secilen_0.00.npz](../../microduck-bitirme/olcum/itme/itme_secilen_0.00.npz), [itme_secilen_0.15.npz](../../microduck-bitirme/olcum/itme/itme_secilen_0.15.npz) | `agirliklar(12,7)`, `yan_adim(2,6)`. Önceki kontrol referansı. |
| Erken kapanış ve son kontrol | [Kapanış duruş](../../itme-toparlama/egitim/kapanis-durus/secilen.npz), [kapanış yürüyüş](../../itme-toparlama/egitim/kapanis-yuruyus/secilen.npz), [son kontrol 0,00](../../itme-toparlama/egitim/son-kontrol/secilen_vx_0.00.npz), [son kontrol 0,15](../../itme-toparlama/egitim/son-kontrol/secilen_vx_0.15.npz) | Kapanışta 12×7 ağırlık + 2×6 yan adım. Son kontrolde 12×7 ağırlık + skaler eşik. Tarihsel adaylar. |
| Birinci geliştirme | [Capture](../../sonuclar/toparlanma_ayar.json), [temas torku](../../sonuclar/temas_ayar.json), [yön artığı](../../sonuclar/yon_ayar.json), [duruş](../../sonuclar/durus_ayar.json), [hareket](../../sonuclar/hareket_ayar.json) | Deney kazançları ve hareket profilleri. Yanal duruş ayarı sunumda seçmeli. |
| İkinci denge | [Faz](../../sonuclar/ikinci/faz_checkpoint.json), [komut](../../sonuclar/ikinci/komut_checkpoint.json) | Aday taramaları ve seçim noktaları. Yürüyüş varsayılanına alınmadı. |
| İkinci koşma ve stil | [Koşma](../../sonuclar/ikinci/kosma_checkpoint.json), [stil](../../sonuclar/ikinci/stil_checkpoint.json) | Profil, arama, seçim; farklı başlangıçlardaki doğrulama ayrı CSV’de. |
| İkinci IMU | [Faz artığı](../../sonuclar/ikinci/imu_checkpoint.json), [zaman penceresi](../../sonuclar/ikinci/imu_zaman_checkpoint.json) | Faz şablonları, eşikler, tohumlar ve zaman modeli ağırlıkları. Gözlem için, aktüatör kontrolcüye bağlı değil. |

Kimlik özetleri ve NPZ anahtarları devir sırasında yerel varlıklardan kontrol edildi. Protokol, tohumlar ve kanıt dosyaları [EXPERIMENTS.md](EXPERIMENTS.md) içinde. Adayı kullanırken snapshot commit’i ve checkpoint yolunu birlikte kaydet.

Üçüncü turda ONNX ve PRM dosyaları korundu. Yeni arama kayıtları [denge](../../sonuclar/ucuncu/denge_checkpoint.json), [süzgeçli denge](../../sonuclar/ucuncu/denge_darbe_suz/denge_checkpoint.json), [uçuş](../../sonuclar/ucuncu/kosma_ucus_checkpoint.json), [hibrit koşma](../../sonuclar/ucuncu/kosma_hibrit_checkpoint.json), [stil](../../sonuclar/ucuncu/stil_ritim_checkpoint.json), [IMU ağırlıkları](../../sonuclar/ucuncu/imu_fit.json) ve [IMU birleşimi](../../sonuclar/ucuncu/imu_birlesim_checkpoint.json) olarak saklandı. Aday katsayıları deneylere aittir.

Yeni CPU PPO politikaları ve optimizer durumları [eğitim çıktı dizininde](../../sonuclar/egitim). Hazır 101 girdili ve 14 çıkışlı ONNX korunur. Eğitim varlıkları [yerel PPO betiği](../../egitim/ppo_cpu.py), öğrenilmiş bacak artığı ve optimizer durumudur. [Kaynak ve tekrar bilgisi](../Model_Egitimi.md).

# Aşama 6 · Lisans dosyası denetimi

| Bağımlılık | Dosyada doğrulanan |
| --- | --- |
| MuJoCo 3.17.0 | Kurulu paketin `mujoco-3.17.0.dist-info/licenses/LICENSE` dosyası Apache License 2.0. Resmî deponun LICENSE dosyası da aynı başlığı taşır. |
| apirrone/Open_Duck_Mini v2, b23317a | Yerel ve resmî v2 LICENSE dosyası Apache License 2.0. |
| apirrone/Open_Duck_Playground, b9be205 | Yerel Git ağacında depo düzeyinde LICENSE/COPYING/NOTICE bulunmadı. Kamuya açık depo ana listesinde de LICENSE görülmedi. `joystick.py` dosya başlığında Apache 2.0 bildirimi var. Depo geneli için lisans doğrulanmadı. |
| apirrone/Open_Duck_reference_motion_generator | Yerel kaynak kopyası mevcut çalışma alanında bulunmadı. Kamuya açık ana dosya listesinde LICENSE görülmedi. Depo geneli için lisans doğrulanmadı. |
| `polynomial_coefficients.pkl` | Yerel Playground kopyasında veri mevcut. Bu varlığa özel lisans dosyası doğrulanmadı. |

Kaynak dosyaları ve kamuya açık depo listeleri:

- [MuJoCo LICENSE](https://github.com/google-deepmind/mujoco/blob/main/LICENSE)
- [Open Duck Mini v2 LICENSE](https://github.com/apirrone/Open_Duck_Mini/blob/v2/LICENSE)
- [Open Duck Playground](https://github.com/apirrone/Open_Duck_Playground)
- [Open Duck reference motion generator](https://github.com/apirrone/Open_Duck_reference_motion_generator)

## İkinci denetim

İki projenin resmî GitHub depoları sığ klonlanıp ağaçları **LICENSE, LICENCE, COPYING, NOTICE** adlarıyla tarandı. Open Duck Playground için `b9be205ac64488c23504ca42e5ec790337adeec3`, referans hareket üreteci için `3d7bc6fd80e6c35587b2a5279314d946cf63456b` incelendi. İki ağaçta da depo düzeyinde lisans dosyası bulunmadı. Playground’da `standing.py`, `base.py`, `joystick.py`, `constants.py` ve `common/randomize.py` kendi başlıklarında Apache 2.0 bildiriyor. Bu bildirimler dosya bazında kaydedildi. Katsayı dosyası ve iki projenin depo düzeyindeki lisans durumu doğrulanmayı bekliyor.

- [Playground incelenen revizyon](https://github.com/apirrone/Open_Duck_Playground/tree/b9be205ac64488c23504ca42e5ec790337adeec3)
- [Referans hareket üreteci incelenen revizyon](https://github.com/apirrone/Open_Duck_reference_motion_generator/tree/3d7bc6fd80e6c35587b2a5279314d946cf63456b)

## Üçüncü denetim

Resmî depoların HEAD referansları yine Playground için `b9be205ac64488c23504ca42e5ec790337adeec3`, üreteç için `3d7bc6fd80e6c35587b2a5279314d946cf63456b` olarak alındı. Resmî depo dosya listelerinde genel lisans için yeni bir kanıt bulunamadı. Open Duck Mini v2 ve MuJoCo'nun resmî LICENSE dosyaları Apache 2.0 bildiriyor. Genel lisans veya katsayı dosyasına özgü izin kanıtı doğrulanana kadar Playground ile üretecin durumu kısmi kalıyor.

# Microduck mimarisi

```mermaid
flowchart TD
    U["Makro, klavye, çizgi veya demo"] --> C["Hız, dönüş ve baş komutları"]
    C --> D["DuckSim ve faz üreteci"]
    D --> P["Gözlem ve ONNX çıkarımı · 50 Hz"]
    P --> T["14 motor konum hedefi ve hız sınırı"]
    T --> M["MuJoCo fizik adımı · 500 Hz"]
    M --> S["IMU, eklem durumu ve ayak teması"]
    S --> P
    M --> V["Ölçüm, grafik ve canlı gösterim"]
```

| Parça | Normal giriş | Sorumluluk |
| --- | --- | --- |
| Yürüyüş çalışma zamanı | [duck_sim.py](../../duck_sim.py) | 2 ms fizik, 20 ms politika, ONNX gözlemi, faz, hedef değişim sınırı, ham ivmeölçerin korunması. |
| Üst düzey davranış | [yuru_don_geri.py](../../yuru_don_geri.py), [yuru_don_geri_pencere.py](../../yuru_don_geri_pencere.py), [klavye_pencere.py](../../klavye_pencere.py) | Hız ve yön komutları. Pencereli makro ayrı süreçte çalışır. |
| Ortak sunum | [Microduck_Sunum.command](../../Microduck_Sunum.command), [sunum.py](../../sunum.py) | Çalıştırıcı seçimi, 15 bölüm, görsel katman, kuvvet oku, ayrı müdahale seçimi ve Robot Shuffle. |
| Çevre ve parkur | [microduck_gorsel_deney.py](../../microduck_gorsel_deney.py), [deneyler/cevre_motor.py](../../deneyler/cevre_motor.py), [deneyler/parkur.py](../../deneyler/parkur.py) | Zemin ve kuvvet deneyleri, ölçülen/hedef aktüatör izleri, sanal çizgi kontrolü. |
| Araştırma demoları | [Microduck_Arge_Sunum.command](../../Microduck_Arge_Sunum.command) | Düşüş/kalkma adayı ve dış etkenli parkur. |
| Stil adayları | [subay-yuruyusu/](../../subay-yuruyusu), [microduck-bitirme/yuruyus_stilleri.py](../../microduck-bitirme/yuruyus_stilleri.py), [deneyler/stil_karsilastir.py](../../deneyler/stil_karsilastir.py) | Varsayılan stiller, faza bağlı artık hedefler ve karşılaştırma görüntüleri. |
| Deney ve denetim | [deneyler/](../../deneyler), [sonuclar/](../../sonuclar), [belgeler/](..) | Deney düzenekleri, izler, adaylar ve 44 satırlık karar kayıtları. |

Aktüatörler iki bacakta kalça yaw/roll/pitch, diz ve ayak bileği ile boyun pitch ve baş pitch/yaw/roll olmak üzere 14 kanaldır. Gerçek motor adları ve açı izleri [motor ve kontrol belgesinde](../01_02_Yurume_ve_Kontrol.md). Yaklaşık 0,54 s referans döngüsü 27 politika adımıdır. ONNX girdi vektöründe IMU, komutlar, eklem durumları, geçmiş eylemler, temas bitleri ve faz bulunur. Kütle merkezi, destek poligonu ve temas kuvvetleri bazı deneysel adaylarda ayrı simülasyon ölçümleridir.

Gyro/ivmeölçer verisi ve kuvvet enjeksiyonu iki farklı arayüzdür. `trial()` test kuvvetini gövdeye `xfrc_applied` ile ekler. IMU adayları bu kuvvet etiketini çalışırken kullanmaz. Deney katmanı sonucu kaydeder. ONNX ağına ve varsayılan motor hedeflerine yapılan değişikliklerin etki alanı bütün demolar olduğundan ortak çalışma zamanı [HANDOFF.md](HANDOFF.md) üzerinden eşgüdümlenir.

[Geniş kontrol ve çevre notları](../Kontrol_ve_Algoritmalar.md) · [14 motorlu kontrol diyagramı PDF](../diyagram/Microduck_Kontrol_Diyagrami.pdf) · [Diyagram kaynağı](../diyagram/kontrol_sistemi.mmd) · [İtme akışı](../diyagram/itme_ani.mmd)

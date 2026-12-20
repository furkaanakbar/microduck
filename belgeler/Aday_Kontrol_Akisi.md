# Üçüncü paket deney adayı akışları

```mermaid
flowchart TD
    A["Faz, jiroskop ve ivmeölçer"] --> B["Faz artığı ve nedensel pencere"]
    B --> C["Olasılık ve ardışık eşik"]
    C --> D["Doğrulama kaydı"]
    Z["Gövde momentumu ve temas kuvvetleri"] --> E["Yatay itki artığı"]
    E --> F["Darbe süzgeci ve destek ayağı seçimi"]
    F --> G["Sınırlı deneysel eklem hedefi"]
    H["Hazır ONNX hedefi"] --> G
    G --> J["Deney MuJoCo adımı ve kabul ölçümü"]
```

IMU akışının çıktısı değerlendirme kaydıdır. Momentumu hesaplayan seçenek, deney MuJoCo’sundan kütle merkezi ve temas kuvveti okur. Bu sinyaller fiziksel robottaki IMU sinyallerinden ayrıdır. Deneysel hareket hedefleri yalnız ayrı aday sınıflarındadır. Kabul tablosu, kullanıma alınan davranış ile deneysel adayları ayrı değerlendirir.

Koşmada iki deney akışı var. Uçuş adayı destek ayağında gecikmeli itiş ve hava sırasında ayak toplama hedefi ekler. Hibrit aday hazırlık → sıkışma → itiş → salınım dizisini zemin teması ve süreyle geçirir. Uçuş, fizik adımlarında tüm zemin temaslarının yokluğu olarak ölçülür.

Stilde normal referans, önceki prototip ve aday aynı kamera açısıyla alınır. Fiziksel ölçüm; destek ve ayak yüksekliği, açılar, ileri erişim, adım boyu ve gövde eğimini kapsar. Görsel kabul kullanıcıya aittir.

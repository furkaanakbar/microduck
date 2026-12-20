# Microduck güncel kabul durumu

Bu belge üçüncü geliştirme denetimini ve `38107d5` kabul dayanağını kaydeder. Aynı 44 gereksinim eşit ağırlıklı. Yalnız ✅ tam puan getirir. Fiziksel kamera ile OMÜ LaTeX şablonu paydada yoktur.

| Denetim | ✅ | 🟡 | ❌ | Tamamlama | Esas kanıt |
| --- | ---: | ---: | ---: | ---: | --- |
| Başlangıç | 28 | 14 | 2 | %63,6 | [Başlangıç denetimi](belgeler/Baslangic_Denetimi.md) |
| İlk geliştirme | 35 | 7 | 2 | %79,5 | [Kabul denetimi](belgeler/Kabul_Denetimi.md), dal ucu `ef4a258` |
| İkinci geliştirme | 35 | 7 | 2 | %79,5 | [İkinci kabul](belgeler/Ikinci_Kabul_Denetimi.md), `38107d5` |
| Üçüncü geliştirme | 35 | 7 | 2 | %79,5 | [Üçüncü kabul](belgeler/Ucuncu_Kabul_Denetimi.md), `gelistirme/ucuncu-kabul` |

| Alan | Başlangıç | İlk geliştirme | İkinci geliştirme | Üçüncü geliştirme |
| --- | ---: | ---: | ---: | ---: |
| Yürüme makrosu | 7/7 | 7/7 | 7/7 | 7/7 |
| Kontrol sistemi | 6/7 | 7/7 | 7/7 | 7/7 |
| Yürüyüş ve koşma | 6/11 | 7/11 | 7/11 | 7/11 |
| IMU ve 4 N | 5/10 | 7/10 | 7/10 | 7/10 |
| Ek gereksinimler | 4/9 | 7/9 | 7/9 | 7/9 |

### Çalışan davranış

- Yürü–dur–dön–geri, normal/yavaş/hızlı yürüyüş, dönüş ve durma. Hız modları aynı politikaya dayanır.
- Fizik açık iki stil prototipi ve Moonwalk, Thriller, seçmeli Robot Shuffle. İki stil için görsel kabul kullanıcıya ait.
- Duruşta yanal 4 N toparlanması, her iki yönde 54/54. Öne ve arkaya duruşta iki yönde de 0/54.
- Sanal çizgi takibi, doğrudan konum ve sentetik görüntü yöntemlerinde 27/27’şer koşu. Kaygan zemin, rüzgâr, kuvvet ve motor izleri mevcut.
- Altı otomatik regresyon ve 15 bölümlük penceresiz prova doğrulandı. Canlı Mac oturumu bekliyor.

### Açık dokuz kabul satırı

| No | Durum | Kanıt ve kalan iş |
| ---: | :---: | --- |
| 16 | 🟡 | Korumalı subay adayı ayakta 6/6. Görsel kabul bekliyor. |
| 17 | 🟡 | Temkinli mizahi aday ayakta 4/4. Kullanıcı görsel kabulü bekliyor. |
| 20 | ❌ | Koşma 0/4. Üçüncü tur hibrit adayında 22 ms olan tek uçuş ölçüldü. |
| 25 | 🟡 | Kalan doğrulama koşma. Diğer hareketler fizik açıkken koşuldu. |
| 27 | 🟡 | Yeni IMU adayı kör küme A'da 261/288 erken tespit ve 9/72 yanlış alarm verdi. Küme B'de 250/288 ve 4/72. Kontrol döngüsüne alınmadı. |
| 29 | ❌ | Yeni momentum ve darbe süzgeci adayları dört yönlü yürüyüş hedefini geçmedi. |
| 32 | 🟡 | Dört yönlü ok geometrisi test edildi. Canlı ekran görüntüsü doğrulanmadı. |
| 39 | 🟡 | İki dış depoda genel lisans doğrulanamadı. |
| 44 | 🟡 | 15 bölümün penceresiz provası var. Canlı pencere CoreGraphics bağlantısında kesiliyor. |

Duruş sağ/sol 54/54 değeri simülasyon sonucudur. Kapsamı ve farklı tohum kümelerinin nasıl kıyaslandığını [deney kaydı](EXPERIMENTS.md) açıklar. Görevler [TASKS.md](TASKS.md) içinde.

Aktif çalışma ve görev devirleri [ortak ekip panosunda](TEAM_BOARD.md) izlenir. Pano durumları simülasyon kabul puanını kendi başına değiştirmez.

## Politika eğitimi ve pasif pencere güncellemesi

CPU PPO eğitimleri ve kör doğrulama [eğitim raporunda](belgeler/Egitim_Dogrulama_Raporu.md). Pilot politikalar varsayılan kontrolcüye alınmadı. Furkan'ın Mac Terminal'deki kırmızı küre testi pasif viewer yolunu doğruladı. Microduck'un tam 15 bölümü ve gerçek ekrandaki kuvvet oku [ayrı doğrulama](belgeler/Canli_Sunum_Teshisi.md#kullanıcı-testi-ve-microduck-pasif-prova-yolu) bekliyor.

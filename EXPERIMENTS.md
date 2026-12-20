# Deney protokolleri ve sonuç kaydı

## Sabit ölçümler

| Protokol | Parametre ve kabul |
| --- | --- |
| Dört yön 4 N | Kök gövdenin kütle merkezine 4,00 N / 1,00 s. Her yön test başındaki gövde eksenlerine göre. Ardından 3,00 s gözlem. Erken düşüşte fiili kuvvet süresi ayrı kaydedilir. |
| Düşme ve toparlanma | Yükseklik <0,10 m veya eğim ≥60°. Son 1 s’de tepe eğim ≤10,5°, ortalama mutlak yanal hız ≤0,08 m/s. Duruşta mutlak ortalama ileri hız ≤0,06 m/s, yürüyüşte ortalama 0,06–0,24 m/s. Toparlanma zamanı kuvvet sonundan itibaren son kararlı dizinin ilk tamamlanan 1 s penceresi. Önceki hedef yürüyüşün iki yanında ayrı ≥%90. |
| Koşma | Fizik 2 ms. 7 s ayakta, her biri ≥20 ms en az üç uçuş, en az iki destek tarafı değişimi, ileri hız ≥0,12 m/s, tepe eğim ≤25°. |
| Çizgi | Düz, düz zeminde açılı ve virajlı çizgi. ±5 cm ve sıfır başlangıç ofseti, ±16° ve sıfır başlangıç yönü. 15 s ayakta, ≥0,65 m ilerleme, RMS dik sapma ≤5 cm. |
| IMU | Kuvvet başlangıcından sonra ilk 250 ms. 2 N, 4 N ve itmesiz koşular, iki düz hız ve iki dönüş komutu. Erken yanlış alarmı, ilk 250 ms kaçırmasını ve tespit eden koşulun gecikmesini ayrı say. |
| Stil | Fizik açık, aynı kamera geometrisi. Motor açıları, diz, ileri uzanma, tepe ayak yüksekliği, gövde eğimi ve ayakta kalma. Görsel kabul ayrı kullanıcı kararı. |

## Uygulanan yöntemler

| Yöntem | Ana ölçüm | Betik ve saklanan sonuç |
| --- | --- | --- |
| Makro ve çevre | 7 cm dönüş hatası. Çevre deneyi ilk denetimde 300 koşu, sonra 6 koşul × 5 başlangıç ile motor izleri. | [Makro](yuru_don_geri.py), [çevre karşılaştırması](sonuclar/cevre_motor_rms.csv), [başlangıç denetimi](belgeler/Baslangic_Denetimi.md). |
| Orijinal ONNX, ayak yerleştirme ve temas torku | Yürüyüşte iki yanda 4 N kabulü geçmedi. Önceki artık kontrol bir ayrı tohum kümesinde yürürken sola 11/54. | [Capture deneyi](deneyler/toparlanma.py), [temas deneyi](deneyler/temas_denge.py), [ayar](sonuclar/toparlanma_ayar.json), [temas ayarı](sonuclar/temas_ayar.json), [ölçüm](sonuclar/toparlanma_test.csv). |
| Aynalanmış politika | Duruşta başarı tarafı sağ 54/54 → sol 54/54 olarak tersine döndü. Yürüyüş kabulü sağlanmadı. | [Aynalama](deneyler/aynalama.py), [ölçüm](sonuclar/ayna_test.csv). |
| Yön-duyarlı artık | Eşlenmiş ilk geliştirme yürüyüşünde sola 7/54 → 7/54 ve sağa 0/54. Sağa 3 N’da 32/54 → 26/54. | [Yön ayarı](sonuclar/yon_ayar.json), [4 N ölçümü](sonuclar/yon_toparlanma.csv), [3 N ölçümü](sonuclar/yon_3N_gerileme.csv). |
| Ayak açıklığı ve açı geri beslemesi | Bağımsız duruşta yanal 54/54 + 54/54, öne/arkaya 0/54 + 0/54. | [Duruş](deneyler/durus_denge.py), [ayar](sonuclar/durus_ayar.json), [ölçüm](sonuclar/durus_toparlanma.csv). |
| Faz/destek ve acil komut | İkinci geliştirme yürüyüşünde faz adayı dört yönde 0/54. Aynı turda yön-duyarlı kontrol sola 6/54 ve diğer üç yön 0/54. Acil komut araması yürüyüş için temel politikayı seçti. Duruşta adaylar yanal 54/54’ü korudu, ön/arka 0/54. | [Faz testi](sonuclar/ikinci/faz_test.csv), [komut testi](sonuclar/ikinci/komut_test.csv), [destek poligonu](sonuclar/ikinci/destek_poligon.csv). |
| Koşma profilleri | Eski ayrı kümede en çok 32 ms. Yeni eşlenmiş dört koşuda önceki 2/4 ayakta ve 16 ms, tek destek adayı 4/4 ayakta ve 2 ms. İkisi de 0/4 kabul. | [Eski ayar](sonuclar/hareket_ayar.json), [ikinci ölçüm](sonuclar/ikinci/kosma_test.csv), [500 Hz iz](sonuclar/ikinci/kosma_iz.csv). |
| Subay ve mizahi adaylar | Her ikisi 4/4 ayakta. Subay ileri erişimi 18,7/16,7 mm’den 22,3/19,6 mm’ye çıktı. Taban yüksekliği düştü. Mizahi baş/gövde ritmi değişti. Görsel kabul açık. | [Stil ölçümü](sonuclar/ikinci/stil_test.csv), [motorlar](sonuclar/ikinci/stil_motor.png), [subay](sonuclar/ikinci/subay_karsilastirma.gif), [mizahi](sonuclar/ikinci/sener-sen_karsilastirma.gif). |
| IMU faz artığı ve zaman penceresi | 4 N erken tespit 85/288 → 209/288, kaçan 203 → 79. Yanlış alarm 3/72 → 2/72. Erken tespit medyanı 200 → 120 ms. | [Eski model deneyi](sonuclar/ikinci/imu_test.csv), [yeni test](sonuclar/ikinci/imu_zaman_test.csv), [zaman eşlemesi](sonuclar/ikinci/imu_zaman_modeli.png). |
| Çizgi izleme | Sentetik görüntü 27/27, konum 27/27, grupların RMS ortalamaları 2,47–3,63 cm. | [Parkur](deneyler/parkur.py), [ölçüm](sonuclar/parkur_ozet.csv). |
| Sunum | Penceresiz 15 bölüm tamamlandı. Kuvvet oku dört yönde geometri testi geçti. Canlı CoreGraphics bağlantısı açık. | [Sunum](sunum.py), [otomatik regresyon](deneyler/dogrula.py), [canlı prova](belgeler/Canli_Sunum_Teshisi.md). |

## Tohumlar ve karşılaştırma

| Deney | Uydurma/eğitim | Aday seçimi | Bağımsız test |
| --- | ---: | ---: | --- |
| Capture, temas | 927101 | 927117 | 927131, 927133 |
| Yön-duyarlı | 951101 | 951109 | 951141, 951149 |
| Duruş | 953101 | 953109 | 953141, 953149 |
| Faz / destek | 170301 | 170309 | 170341, 170349 |
| Acil komut | 170514 | 170522 | 170341, 170349 |
| IMU iki yaklaşım | 170501 | 170509 | 170541, 170549 |

İkinci koşma karşılaştırmasında kör beklemeler 1,04 / 1,22 / 1,36 / 1,48 s. Stil doğrulamasında 1,00 / 1,20 / 1,38 / 1,48 s. Tam aday ayarları ve seçim sıraları [ikinci paket içindeki checkpoint’lerde](sonuclar/ikinci/). Farklı başlangıç kümelerinin sayıları kendi koşullarıyla kıyaslanır.

Yeni bir deneyde tarih, dal ve commit, çalışma ağacı farkı, model özeti, bağımlılıklar, tam çalıştırma komutu, aday ayarı, başlangıç kümesi, metrik, sonuç ve başarısız koşuları sakla. Kabul edilen sonuç tabloları ham çıktıya işaret eder. [Çıktı izolasyonu](HANDOFF.md#deney-çıktıları-ve-inceleme).

## Üçüncü geliştirme paketi

[Üçüncü kabul raporu](belgeler/Ucuncu_Kabul_Denetimi.md) iki 4 N momentum araması ve gerileme testlerini, iki koşma adayını, üç stil aramasını, iki ayrık IMU karşılaştırmasını ve canlı görüntüleme tanısını bir araya getirir. Tohumlar eğitim/arama, seçim ve bağımsız test olarak yeni checkpoint dosyalarında yazılı. Sonuç olarak seçilen adaylar ve tüm bağımsız başarısız koşular `sonuclar/ucuncu/` altında tutulur.

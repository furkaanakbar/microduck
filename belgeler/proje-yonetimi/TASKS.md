# Birbirinden bağımsız görev kartları

Furkan ve Sıla her kartı üstlenebilir. Alttaki teknik kartlar bekleyen çalışma kapsamlarını tanımlar. Güncel üstlenme, durum, dosya yolları ve dal bilgisi [görev panosunda](TEAM_BOARD.md) tutulur. Kart tablosundaki dal ve dizin adları örnektir. Fiilî dal ve yerel dizin kişi ve görev adıyla ayrılır. [Git akışı](HANDOFF.md).

| Kart | Dal | Çalışma dizini | Birincil dosya alanı | Çıkış |
| --- | --- | --- | --- | --- |
| MD-BAL | `gelistirme/4n-toparlanma` | `denge` | Yeni toparlanma adayı ve görev çıktıları | Duruş/yürüyüş dört yön, eşlenmiş başlangıç, gerileme tablosu |
| MD-RUN | `gelistirme/gercek-kosma` | `kosma` | Yeni koşma profili ve koşma ölçümleri | Uçuş, iniş, tork ve tekrar doğrulaması |
| MD-STYLE | `gelistirme/yuruyus-stilleri` | `stiller` | Yeni stil adayları ve medya | Aynı açıdan video, motor izleri, kullanıcı kararı |
| MD-LIVE | `gelistirme/canli-sunum` | `sunum` | Shell başlatıcı, görüntüleme ve canlı kayıt | Mac penceresinde 15 bölüm ve kuvvet oku |
| MD-IMU | `gelistirme/imu-algilama` | `imu` | IMU algılama, gecikme ve hata ölçümleri | Bağımsız karışıklık sayıları ve eşlenmiş iz |
| MD-QA | `test/kabul-dogrulama` | `test` | Test çalıştırma ve bağımsız ham kanıt | Sabit commit ve modelle regresyon |
| MD-AUD | `denetim/44-olcut` | `denetim` | Kabul tablosu ve rapor | Aynı 44 gereksinim, dosya/deney kanıtı |
| MD-LIC | `dokumantasyon/lisans-kaynaklari` | `lisans` | Lisans ve dış varlık envanteri | Dosya veya varlık düzeyinde doğrulanmış kaynak |

**MD-BAL.** Önce faz, temas ve destek poligonu izlerinden yeni destek adımını değerlendir. Duruşta sağ ve sol 54/54’ü koru. Öne/arkaya duruş ve yürüyüşün dört yönünü aynı anlık durumlarda referansla karşılaştır. Ayakta kalma ve toparlanma ayrı sayılsın. 4 N / 1 s / 3 s korunur. Yürürken iki yandaki önceki %90 hedefi ve 2 N / 3 N gerileme kontrolleri geçerli. Yeni bir ön/arka eşik gerekiyorsa sonuçlardan önce ayrıca tanımlanır. MD-IMU adayına bağımlı kalmadan mevcut sensör/temas arayüzüyle ilerle.

**MD-RUN.** Aynı model ve fizik sınırlarında yeni kalkış, uçuş ve iniş profili üret. Mevcut 7 s, üç uçuş, 20 ms, iki destek değişimi, 0,12 m/s ve 25° sınırını değiştirme. Düşen ve kısa uçuş üreten koşuları kaydet. Akışı başlatıcıdaki varsayılan demoya bağlama işi kabul sonrasına ait.

**MD-STYLE.** Subay ve mizahi adaylarını hazır stillerle paralel geliştir. İleri uzanma, diz, taban, gövde, adım ritmi ve ayakta kalma değerlerini ayrı ölç. Normal/eski/yeni videolar aynı kamera geometrisini kullansın. Görsel kabul kararını ve dayandığı karşılaştırmayı kayda geçir.

**MD-LIVE.** Aqua oturumlu Mac Terminal’de önce boş viewer, sonra normal, kuvvet oku ve tam sunumu dene. CoreGraphics bağlam hatasını MuJoCo’nun kendi viewer’ı ile ayır. Açılış, 15 bölümlük geçiş ve gerçek pencere kanıtı tut. Penceresiz testleri de koru.

**MD-IMU.** İlk 250 ms için duyarlılık ve yanlış alarmı yön, kuvvet, hareket ve başlangıç fazına göre ayır. Karar anını motor ve sensör izleriyle eşle. Kontrolcüye bağlama ayrı bir entegrasyon kararıdır.

**MD-QA / MD-AUD.** Geliştiricinin çalışma ağacına yazma. Test işinde aday commit’ini ve donanımı kaydet. Denetimde kabul satırını kanıta bağla, kısmi/başarısız sonuçların puanını değiştirme. Lisans kartında resmî revizyon, dosya ve varlık kapsamını belirt.

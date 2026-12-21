# Microduck proje bağlamı

Microduck, Ondokuz Mayıs Üniversitesi Bilgisayar Mühendisliği bitirme projesidir. Platform Open Duck Mini **v2**, geliştirme ortamı Open Duck Playground ve MuJoCo’dur. Ana çalışmalar macOS Apple Silicon üzerinde yürütülür. Furkan ve Sıla projeyi birlikte geliştirir. İkisi de her alandaki işi üstlenebilir. Görev üstlenmeleri o işin kapsamı ve süresiyle sınırlıdır. Mevcut teslim kapsamı simülasyondur. Fiziksel kamera entegrasyonu ve OMÜ LaTeX şablonu ertelendi. Simülasyondaki çizgi izleme doğrulamaları mevcut kanıta dahildir.

Danışmanın dört ana hedefi şunlardır.

1. Yürüme makrosunu ve döngüsel motor hareketlerini açıklamak.
2. Sensör, politika, aktüatör ve fizik döngüsünü çıkarmak. Nominal yürüyüş ile kaygan zemin, rüzgâr ve dış kuvveti karşılaştırmak.
3. Yavaş/hızlı hareketleri, dönüşü, durmayı ve ayrı yürüyüş stillerini göstermek. Koşmayı tekrarlanan uçuşla doğrulamak.
4. IMU ve denge verileriyle 4 N itme sonrası kontrollü duruş veya yürüyüşe dönüş sağlamak.

Projede ilk doğrulanan makro ileri yürüyüş, durma, yaklaşık 180° dönme ve geri yürüyüştür. Önceki provada başlangıca 7 cm kala bitirmiştir. Makro hazır ONNX politikasını kullanır. Kontrolcüler, stiller ve eğitimle seçilen artık katsayıları bağımsız adaylar olarak incelenir.

Asıl kabul metrikleri [EXPERIMENTS.md](EXPERIMENTS.md), güncel sonuçlar [CURRENT_STATUS.md](CURRENT_STATUS.md), model kimlikleri [MODEL_INVENTORY.md](MODEL_INVENTORY.md), ortak çalışma ve güncel görevler [HANDOFF.md](HANDOFF.md) ve [TASKS.md](TASKS.md) içinde. GitHub projesi [furkaanakbar/microduck](https://github.com/furkaanakbar/microduck).

# Koşma kabul ölçütleri

Bu dosya eğitimden önce yazıldı (26 Aralık 2026). Sonuca bakıp değiştirilmez.

**Uçuş:** robotun hiçbir noktasının zemine değmediği aralık. 500 Hz fizik adımlarından ölçülür.
Araya giren tek bir 2 ms'lik temas uçuşu ikiye böler.

## 1. Önceki ölçüt (aynen korunur, `deneyler/hareketler.py`)

Koşma komutundan sonraki 7 s içinde:

- düşme yok (gövde yüksekliği 10 cm'nin, eğim 60°'nin güvenli tarafında),
- 20 ms veya daha uzun en az 3 uçuş, en az 2 kez ayak değiştirerek,
- ortalama ileri hız en az 0,12 m/s, en büyük gövde eğimi en çok 25°.

## 2. Gerçek koşma (daha sıkı)

10 s'lik koşuda; ilk 2 s yürüyüşten koşmaya geçiştir, kalan 8 s'de:

- düşme yok ve gövde eğimi en çok 25°,
- adımların en az %90'ında ayak değişiminden önce 20 ms veya daha uzun uçuş,
- her ayağın yerde kalma oranı %50'nin altında,
- ortalama ileri hız en az 0,20 m/s,
- yön sapması en çok 30°.

Uçuşsuz hızlı yürüyüş (`ucussuz`) ayrı etiketlenir ve koşma sayılmaz.

## 3. Güvenilirlik

Aday, eğitimde kullanılmayan 54 yürüyüş başlangıcı (27 faz × 2 tohum) ve 54 duruş başlangıcıyla
sınanır. "Başarılı" denmesi için iki kümede de 54/54 gerekir. Tork sınırı (3,23 N·m), hedef hız
sınırı (5,24 rad/s), kütle, zemin ve sürtünme (0,6) hazır yürüyüştekiyle aynıdır.

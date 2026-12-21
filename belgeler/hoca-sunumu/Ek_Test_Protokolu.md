# Ek yetenek testlerinin önceden belirlenen protokolü

Bu iki deney yalnız mevcut denetleyicileri çağırır. 44 maddelik kabul tablosunun kapsamı ayrıdır.

## A. Düşme sonrası kalkma

0,15 m/s ileri komutla başlayan robot için gövde kütle merkezine dört olası yönde 4 N kuvvet en fazla 1 s uygulanır. Her yön üç farklı başlangıç fazında, düz yürüyüş ve daha önce ölçülen yön-duyarlı yürüyüş ile denenir. Düşme ilk kez yükseklik <0,10 m veya gövde eğimi ≥60° ile işaretlenir. Kuvvet düşme anında kesilir ve aynı fizik durumu, aynı ileri komutla 8 s daha yürütülür. Durum sıfırlama, tutma ve ayağa kaldırma yoktur. Düşmeyen koşular kalkma paydasına girmez. Kalkma ölçütü yükseklik ≥0,13 m ve eğim ≤20° koşullarının kesintisiz 1 s sağlanmasıdır. Yeniden yürüyüş, bu pencere içinde en az 5 cm ileri yer değiştirme olarak ayrıca ölçülür. Düşme yönü nominal kuvvet yönü ve ilk düşmede ölçülen baskın yatış bileşeni olarak ayrı kaydedilir.

## B. Güzergâha geri dönme

Hedef düz çizgi dünya koordinatında y=0, hedef yön +x. Normal yürüyüş 0,15 m/s sabit hız komutuyla, konum ve sentetik görüntü yöntemleri mevcut çizgi denetleyicileriyle çalışır. Üç eşlenmiş başlangıçta normal zemin, tüm koşu boyunca kaygan zemin (zemin parametresi 0,15), 8 m/s yanal hava, 2 N ve 4 N yanal itme ayrı ayrı sınanır. Rüzgâr ve itme 3–4 s aralığındadır. Rüzgâr ortamında yoğunluk 1,2 kg/m³ ve viskozite 0,00002 Pa·s. Normal zemin parametresi 0,60. Koşu 12 s veya ilk düşmeye kadar sürer.

Etki öncesi, etki sırası ve sonrasında dik sapma ve yön hatası kaydedilir. Güzergâha dönüş için etki sırasında veya sonrasında en az bir kez 5 cm veya 10° koridorunun dışına çıkmak ve 4 s sonrasında 1 s boyunca |y| ≤5 cm ve |yaw| ≤10° ile kalmak gerekir. Koridordan çıkmayan ayaktaki koşular ayrı raporlanır. Kaygan zemin kalıcı olduğu için 4 s sonrası referans izleme penceresidir. Kontrollü ileri ilerleme ayrı bir ölçüttür. Son 1 s’de ileri ilerleme ≥5 cm ve robot ayakta olmalıdır.

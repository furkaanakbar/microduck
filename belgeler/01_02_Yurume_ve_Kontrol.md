# Aşama 1 ve 2 · Yürüme makrosu ve kontrol sistemi

## Aşama 1 · Amaç, yöntem ve sonuç

Düz zeminde 0,15 m/s komutuyla 10 saniye veri toplandı. Fizik 500 Hz, politika ve bu kayıt 50 Hz. Referans 27 örnekten oluşur ve tempo çarpanı 1,0 iken 0,54 s sürer. 10 saniyede 0 temassız, 125 sol tek destek, 121 sağ tek destek ve 254 çift destek örneği ölçüldü. Gösterilen tek döngüde bu sayılar sırasıyla 0, 7, 7, 13. Tek destekte bir ayak yere basarken öteki salınır. Çift destekte iki ayak da zemindedir. Olaylar 20 ms çözünürlükle sınıflandırılır.

Örnek döngüde temas örneklerinin ileriye doğru 20 ms tuttuğu varsayılan zaman aralıkları 4.40–4.46 s sol, 4.46–4.60 s çift, 4.60–4.74 s sağ, 4.74–4.86 s çift, 4.86–4.94 s sol.

Yürüme makrosu için kaynaklar iki katmandadır. Polinom referans üreteci, eğitim ortamına hareket ve temas hedefleri sağlar. `joystick.py` içindeki taklit ödülü, `custom_rewards.py` üzerinden bu referansı kullanır. `mujoco_infer.py:get_obs` çalışırken açık referans eklem vektörünü gözleme ekleyen satır yorumdadır. Polinom verisinin periyodu, gözlemdeki sinüs ve kosinüs fazını belirlemek için kullanılır. Eğitilmiş ONNX politika, bu faz ile komut ve sensör verisini motor eylemine çevirir. `BEST_WALK_ONNX_2.onnx` modelinin eğitim geçmişi yerel deneyle doğrulanamadığı için kaynak koddaki taklit ayarlarının bu dosyanın eğitiminde kullanıldığı ayrıca ileri sürülmez.

Statik yürüyüşte destek çokgeni üzerinde yavaş ve dengeli ağırlık aktarımı hedeflenir. Dinamik yürüyüşte gövde hızı ve ardışık temaslarla denge korunur. Çift destek tipik bir yürüyüş evresidir. Koşmada tekrar eden uçuş evresi bulunabilir. Bu prototipte uçuşu ayırt etmek için motor komutuyla birlikte fiziksel zemin teması ölçülür.

Değişen dosya `yuruyus_olcum.py`. Çıktılar `olcum/v15.csv`, `olcum/yuruyus_ozeti.json` ve `olcum/motor_dongusu.png`. Sonuçlar bu sahne ve komutlar içindir. Mevcut ONNX başlangıç yedeğine alındı. Polinom verisi kaynak deposunda korundu.

## Aşama 2 · Kontrol akışı

`duck_sim.py` komutları ileri hız, yanal hız, dönüş hızı ve dört baş/boyun girişinden oluşturur. Politikanın gözleminde gyro, ivmeölçer, eklem açıları ve hızları, üç geçmiş eylem, önceki hedef, iki ayak temas bilgisi ve döngü fazının sinüs/kosinüsü bulunur. İncelenen çıkarım kodu ivmeölçerin ilk bileşenine 1,3 ekler ve eklem hızlarını 0,05 ile ölçekler. Varsayılan eklem açısına politikanın 0,25 ile ölçeklenen çıktısı eklenir. Hedef açı değişimi bir 20 ms güncellemede 5,24 rad/s çarpanı ile sınırlanır. XML konum aktüatörleri hedefleri, fizik adımlarındaki kuvvetlere çevirir. Şemadaki motor sırası XML ve çalışma zamanı çıktısından alınmıştır.

```mermaid
flowchart TD
  A["Hız, dönüş ve baş komutları"] --> O["Gözlem vektörü"]
  P["Referans dönemi ve döngü fazı"] --> O
  S["IMU, eklem durumları, ayak teması"] --> O
  O --> N["ONNX yürüyüş politikası · 50 Hz"]
  N --> C["Eklem açı hedefi ve değişim sınırı"]
  C --> B["Konum aktüatörleri ve MuJoCo · 500 Hz"]
  B --> S
  C --> L["left_hip_yaw · left_hip_roll · left_hip_pitch / left_knee · left_ankle"]
  C --> R["right_hip_yaw · right_hip_roll · right_hip_pitch / right_knee · right_ankle"]
  C --> H["neck_pitch · head_pitch · head_yaw · head_roll"]
```

```mermaid
flowchart TD
  F["Gövdeye 1 saniyelik yanal kuvvet"] --> D["Gövde eğimi, açısal hız ve ayak teması değişir"]
  D --> I["IMU gyro ve ivmeölçer · temas geri beslemesi"]
  I --> N["Yürüyüş politikası motor hedeflerini günceller"]
  I --> E["Deneysel yan destek kontrolü"]
  E --> A["Yana hız, geçici yavaşlama ve ayak konumu"]
  N --> M["Kalça, diz ve ayak bileği hedefleri"]
  A --> M
  M --> T["Destek değişimi ve yeni IMU ölçümü"]
  T --> I
```

Motor tepkisi politikadan dağıtık biçimde gelir. Belirli bir motorun itme algılayıcısı olduğu çıkarımı yapılmaz. Eğitim adayındaki ek yan destek denetleyicisi, yerdeki ayağın kalça yuvarlanmasına ve havadaki ayağın konumuna ayrı düzeltme ekler.

| 10 saniyelik bağımsız senaryo | İleri dünya ekseninde yer değiştirme (m) | Yön değişimi (°) | Tepe gövde eğimi (°) |
| --- | ---: | ---: | ---: |
| 0,05 m/s | 0,000 | -0,29 | 5,29 |
| 0,10 m/s | 0,312 | 5,34 | 5,29 |
| 0,15 m/s | 0,923 | 2,64 | 5,29 |
| 0,10 m/s ve +0,5 rad/s | -0,219 | 227,77 | 5,29 |
| 0,10 m/s ve −0,5 rad/s | -0,202 | −247,47 | 5,29 |
| 0,15 m/s ve sola 2 N | 0,872 | 18,80 | 8,40 |
| 0,15 m/s ve sağa 2 N | 0,921 | −3,47 | 6,78 |

Dönüş satırlarında ileri dünya ekseni, robotun her andaki yerel ileri ekseninden farklıdır. Bu iki satır dönüş boyunca biriken açıları gösterir. Motor açıları, hedefler, eklem hızları ve aktüatör kuvvetleri yedi ayrı CSV izinde bulunur.

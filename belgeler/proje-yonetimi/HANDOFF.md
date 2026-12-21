# Microduck devralma

Başlangıç paketi [ortak görev panosu](TEAM_BOARD.md), [bağlam](PROJECT_CONTEXT.md), [güncel durum](CURRENT_STATUS.md), [kurulum](../../SETUP.md) ve [görev kartları](TASKS.md). 44 kabul satırının son kararı [Mac canlı prova güncellemesinde](../hoca-sunumu/Kabul_Guncellemesi.md). Politika ve veri özetleri [model envanterinde](MODEL_INVENTORY.md).

## 21 Aralık hoca sunumu paketi

`rapor/hoca-sunumu-2026-12-21` dalı model eğitimi raporunun `1d1570d` commit’inden ayrıldı. Deney öncesi protokol `fda47ed` commit’inde kayıtlı. Bu dal teknik raporu, yeni test düzeneğini ve ölçümleri içerir. Mevcut yürüme, dans, toparlanma ve sunum algoritmaları önceki çalışma tabanından gelir. Moonwalk için ayrı ekip kaydı [panoda](TEAM_BOARD.md).

- [Teknik rapor](../hoca-sunumu/Microduck_Teknik_Rapor.md) · [Kısa konuşma](../hoca-sunumu/Microduck_Sunum_Konusmasi.md) · [Canlı prova ve görsel kullanıcı kararı](../hoca-sunumu/Canli_Prova_Kaniti.md).
- [Ek deney protokolü](../hoca-sunumu/Ek_Test_Protokolu.md) · [Ham veri ve grafikler](../../sonuclar/hoca-ek). Düşüşten kalkma 0/23. Kesintili dış etkilerde güzergâh sonucu kontrol moduna bağlı.
- Canlı prova ve kuvvet oku maddeleri tamamlandı. Stillerin görsel kabulü açık. Kabul 37/44. Ek yetenek testleri kabul paydasını değiştirmedi.

```bash
PYTHONPATH=. ~/duck-env/bin/python deneyler/hoca_ek_test.py --output /tmp/microduck-hoca-ek-tekrar
```

## Kalkma ve rota dalını devralma

Dal `gelistirme/kalkma-ve-rota`, rapor tabanı `b7b254f`, kod ve ölçüm `d261fe1`. Dalı ayrı worktree’de aç. [Araştırma raporu](../Kalkma_Rota_Gelistirme.md) koşulları ve limitleri, [Dogrulama.txt](../../sonuclar/kalkma-rota/Dogrulama.txt) gerçekleşen sonuçları, [model notları](../../sonuclar/kalkma-rota/kalkma_model.json) mekanik sınırları içerir.

```bash
git fetch origin gelistirme/kalkma-ve-rota
git worktree add --detach ../Microduck-Kalkma-Rota-Inceleme FETCH_HEAD
cd ../Microduck-Kalkma-Rota-Inceleme
export PYTHONPATH=.
export MPLCONFIGDIR="${TMPDIR:-/tmp}/microduck-matplotlib"
~/duck-env/bin/python deneyler/kalkma_rota_dogrula.py
./Microduck_Arge_Sunum.command pasif-prova
```

Yeniden üretimde çalışma ağacındaki kanıtlara yazmak yerine bağımsız çıktı dizini kullan.

```bash
arge_out="$(mktemp -d)"
~/duck-env/bin/python deneyler/kalkma.py --output "$arge_out" --targets sonuclar/kalkma-rota/kalkma_hedefleri.json
~/duck-env/bin/python deneyler/etkenli_rota.py --output "$arge_out"
~/duck-env/bin/python deneyler/kalkma_rota_grafikleri.py --output "$arge_out"
```

Kalkma aramasını tekrarlamak için ilk Python komutunda `--targets` yerine `--search --candidates 56 --iterations 9` kullan. Hazır ONNX ve Playground yolları [SETUP.md](../../SETUP.md) içindeki gibi. Yeni görev simülasyonunda kuvvet protokolünü, yön sınıflandırmasını ve kalmış sonuçları karşılaştır. Sonraki çalışma, destek ayağı ve kararlı doğrulma. Görsel doğrulamayı mevcut 15 bölümlük kabul kaydından ayrı tut. Moonwalk için aktif ekip kaydı [TEAM_BOARD.md](TEAM_BOARD.md) içinde.

## Yerel proje ve GitHub

20 Aralık 2026’da `git ls-remote --heads origin` ile GitHub dalları doğrudan kontrol edildi. Sayılar burada belirtilen noktalara göre ve **sola/sağa özgü commit** sayısıdır. Belge dalı, anlık görüntü alındıktan sonra ayrı açıldı.

| Karşılaştırma | Yerel veya ilk uç | Uzak veya ikinci uç | Sola / sağa özgü | Yorum |
| --- | --- | --- | ---: | --- |
| Eski çalışma kopyası / güncel GitHub main | `~/duck-proje` · `2f9de74` | `main` · `1dc8b56` | 0 / 3 | Eski kopya temiz. Kendi `origin/main` takip bilgisi eski. GitHub’da README, Moonwalk ve Robot Shuffle ekleri var. |
| Geliştirme klonunun yerel main’i / GitHub main | `57ea322` | `1dc8b56` | 0 / 1 | Son ekip koreografisi GitHub main’de. |
| GitHub main / ikinci deney dalı | `1dc8b56` | `gelistirme/toparlanma-ve-dogrulama` · `38107d5` | 0 / 5 | Simülasyon deneyleri ve kabul kanıtları geliştirme tarihinde. Ekip commit’i `4d417ec` birleştirmesiyle içeride. |
| Birinci deney dalı / ikinci deney dalı | `gelistirme/deney-ve-sunum` · `ef4a258` | `gelistirme/toparlanma-ve-dogrulama` · `38107d5` | 0 / 1 | İkinci deney paketi, ilk paket ve Robot Shuffle üzerine eklenmiş. |
| Etkin geliştirme kopyası / aynı uzak dal | `38107d5` | `38107d5` | 0 / 0 | Devir dalı açılmadan önce kod ve kanıtlar eşlenmiş ve çalışma ağacı temizdi. |

Ana çalışma kopyası `Microduck-Gelistirme/`. Üst klasördeki önceki ZIP ve çalışma klasörleri tarihsel iş alanıdır. Eski `~/duck-proje` durumunu değiştirmeden yeni işleri doğrulanmış geliştirme commit’inden başlat. O kopyada sadece `git pull` çalıştırmak deney dallarındaki içeriği getirmez.

## Git dalı ve çalışma dizini

Furkan ve Sıla kendi bilgisayarında, ayrı depo klonunda ve ayrı görev dalında çalışır. Aynı bilgisayarda paralel iş gerekirse her iş için ayrı worktree açılır. Geliştirme, test ve denetim rollerini göreve göre ikisi de üstlenebilir. Çalışılacak başlangıç commit’ini ve dosya kapsamını [TEAM_BOARD.md](TEAM_BOARD.md) üzerinde paylaşın.

### Başlangıç ve dal açma

Yeni klon için:

```bash
git clone https://github.com/furkaanakbar/microduck.git Microduck-Gelistirme
cd Microduck-Gelistirme
git fetch --prune origin
git switch --detach origin/dokumantasyon/devir-altyapisi
```

Bu konum güncel devir belgelerini ve kabul dayanağını içerir. **Yeni bir kart** için aşağıdaki örnekte `kisi` ve `kart` alanlarını değiştir. Zaten çalışan bir dal varsa onun üzerinde kal, önce mevcut commit'i ve çalışma ağacını kontrol et. Örneğin Sıla'nın Moonwalk dalı kendi başlangıç geçmişini korur.

```bash
git status --short --branch
git switch -c gelistirme/kisi/kart origin/dokumantasyon/devir-altyapisi
```

Aynı bilgisayarda başka iş açık kalacaksa, yeni bir `switch` yerine ayrı dizin kullan:

```bash
worktrees="$(dirname "$PWD")/Microduck-Worktrees"
mkdir -p "$worktrees"
git worktree add -b gelistirme/kisi/kart "$worktrees/kisi-kart" origin/dokumantasyon/devir-altyapisi
git worktree list
```

Bağımsız testçi, incelemeye verilen dalın tam commit'inden ayrı bir worktree açar:

```bash
git worktree add --detach "$worktrees/test-kart" aday_commit_kimligi
```

Venv ve sabit dış modeller aynı bilgisayarda okunabilir biçimde paylaşılabilir. Bağımlılık denemesinde göreve özel venv kullanılabilir. Kabul dayanağı `38107d5`; güncel kurulumu [SETUP.md](../../SETUP.md) açıklar. İki geliştiricinin özel depoya kendi hesabıyla erişmesi gerekir.

### GitHub'dan alma ve gönderme

```bash
git status --short --branch
git fetch --prune origin
git log --left-right --oneline HEAD...@{upstream}
git merge --ff-only '@{upstream}'
```

Son iki komutu yalnız kendi dalının uzak takibi kurulduktan sonra çalıştır. Hızlı ileri alma mümkün değilse kendi yerel commit'lerin ile gelen uzak commit'leri incele ve dalı paylaşan kişiyle birleştirmeyi kararlaştır. Görev dalının başka bir adayla birleştirilmesi aşağıdaki ayrı entegrasyon akışına aittir.

Değişikliği göndermeden önce dosya listesini ve staged farkı incele. İşe ait dosyaları seçerek ekle, test et, commit oluştur ve kontrol et:

```bash
git diff --check
git diff --cached --check
git status --short --branch
git push -u origin HEAD
```

`git push` kendi görev dalında çalıştırılır. `main`e doğrudan gönderim yapılmaz. GitHub'da PR açarken hedef dalı ve taban commit'ini açıkça kontrol et. Görev kapanış kayıtları gerektiğinde belge dalına ayrı bir kısa PR ile teslim edilir. [Ortak görev panosu](TEAM_BOARD.md).

### Çakışma ve birleştirme

- Başlamadan önce panoda aktif dosya ve özellik kapsamını karşılaştır. Örtüşme varsa dosyaları veya test çıktısını ayır. Ayrılamıyorsa aynı dosya için biri değişikliği bitirip commit'i paylaşır, diğeri o commit'in üzerine kendi işini kurar. Ortak bir dalı eşzamanlı yazmak yerine aday dallar ve PR kullan.
- Özellikle Moonwalk, `duck_sim.py`, `sunum.py`, ortak testler ve sabit çıktı yolları için kapsamı önceden paylaş. Bir dosyanın o an bir işte olması kalıcı dosya sahipliği oluşturmaz.
- İki aday birlikte denenirken üzerinde anlaşılmış çalışma tabanından **ayrı bir entegrasyon dalı** ve temiz worktree oluştur. Her iki adayın kesin commit kimliğini kaydet. Örnekteki iki yer tutucuyu o commit'lerle değiştir.

```bash
git fetch --prune origin
git worktree add -b entegrasyon/kart-a-kart-b "$worktrees/entegrasyon" origin/dokumantasyon/devir-altyapisi
cd "$worktrees/entegrasyon"
git merge --no-ff birinci_aday_commit_kimligi
git merge --no-ff ikinci_aday_commit_kimligi
git diff --check
git status --short --branch
```

- Çakışmada `git status` ile dosyaları bul, her iki değişikliğin amacını birleştir ve çözümü birlikte incele. Çözüm netleşmediyse o birleştirmeyi temiz başlangıçlı entegrasyon ağacında `git merge --abort` ile durdur. Paylaşılan dalları sıfırlama veya force push yapma.
- Birleşen değişiklikleri temiz aday commit'inde dene. [SETUP.md](../../SETUP.md) regresyonlarını ve kartın kabul testlerini çalıştır. Her iki işin değişikliği ve kabul kanıtı görünüyorsa önceden kararlaştırılan geliştirme dalına PR aç. Test veya denetim işinde uygulama dalının çalışma ağacına yazma.

### Deney çıktıları ve inceleme

- Çıktı yolu kabul eden betiğe görev dizini geçir. Örnek: `~/duck-env/bin/python deneyler/toparlanma.py --output /tmp/microduck-denge-run1`. Grafikleri ve komut satırını aynı kayıtla ilişkilendir.
- Bazı betikler `sonuclar/` veya `sonuclar/ikinci/` altına sabit adla yazar. Bu betikleri yalnız ilgili worktree’de çalıştır. Paralel iki koşu ayrı worktree kullanır. Başlangıç raporlarına yazan yeniden üretim adımlarını da ayrı çalıştır. Ham dosyaları görev adı ve koşu kimliğiyle arşivle. Varsayılan çıktıların taşıma veya Git’e ekleme işini hangi kanıtın kabul için gerektiğine bakarak yap.
- Birini eski çıktıya karşı şaşırtmamak için PR’da önceki/yeni model, parametre, commit, tohum, test, sonuç ve açık sorun birlikte yer alsın. Ortak çalışma zamanına (`duck_sim.py`), başlatıcıya (`sunum.py`) veya iki çalışmanın ortak veri dizinine dokunulacaksa o anda ilgili kartlar üzerinde çalışanlar önce değişikliği koordine eder. Kontrol ve stil deneyleri kendi çalıştırıcılarında kalır.
- Testi üstlenen kişi aday commit’ini temiz durumda doğrular. Denetimi üstlenen kişi kanıtı aynı 44 ölçüte bağlar. Tamamlanan her işten sonra [pano ve ortak belgeler](TEAM_BOARD.md#kapatma-kontrolü) güncellenir. Deney çıktıları ve checkpoint’ler teslimde korunur.

## Bir oturumu devret

1. Repo yolu, dal ve commit, temiz/kirli durumu. Erişim için PAT veya parola paylaşımı gerekmez.
2. Açık görev kartı, yapılan son değişiklik ve doğrulanmış davranışa etkisi.
3. Uygulanan komut, model kimliği, aday/checkpoint, başlangıçlar, ham CSV ve grafik yolu.
4. Karşılaştırma sayıları, başarısız deneme, doğrulanamayan adım ve sıradaki bağımsız test.
5. Gerçek ekran veya kullanıcı görsel kabulü gerekiyorsa kayda alınan durum.

İnsan, Codex veya Claude devir alırken aynı yerel depo ve görev dalındaki bu dosyayı, panoyu, son commit’i ve varsa kaydedilmemiş farkı birlikte okur. Asistan değiştirmeden önce mevcut dalı, son denenen komutu ve kaldığın adımı panoya veya ilgili PR’a yaz. Yeni asistan bu kayıt üzerinden işi sürdürür.

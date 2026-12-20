# Microduck devralma

Başlangıç paketi [bağlam](PROJECT_CONTEXT.md), [güncel durum](CURRENT_STATUS.md), [kurulum](SETUP.md) ve [görev kartları](TASKS.md). 44 kabul satırının son kararı [ikinci kabul raporunda](belgeler/Ikinci_Kabul_Denetimi.md). Politika ve veri özetleri [model envanterinde](MODEL_INVENTORY.md).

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

Her geliştirici kişi veya araç bazında kendi dalını ve worktree’sini alır. Aynı görev iki kişi tarafından yürütülüyorsa dal ve dizin sonuna kişiyi belirten kısa bir ek koyun. Geliştirme dalları `38107d5` kabul dayanağından başlar. Belge commit’i ayrıca incelemeye alınabilir. Test dalı adayın incelemeye sunulan **tam commit kimliğine** bağlanır. Denetim dalı bu commit ve bağımsız test kanıtıyla karar kaydını günceller.

Aşağıdaki komutlar **depo kökünde** çalışır. İlk dört komuttan ihtiyacın olan dalı aç. Dallar önceden varsa `-b` ile yeniden oluşturmak yerine doğru dalın nerede açık olduğunu `git worktree list` ile kontrol et.

```bash
base=38107d57e2cd281c3bb842174f61890245d845ca
worktrees="$(dirname "$PWD")/Microduck-Worktrees"
mkdir -p "$worktrees"

git worktree add -b gelistirme/4n-toparlanma "$worktrees/denge" "$base"
git worktree add -b gelistirme/gercek-kosma "$worktrees/kosma" "$base"
git worktree add -b gelistirme/yuruyus-stilleri "$worktrees/stiller" "$base"
git worktree add -b gelistirme/canli-sunum "$worktrees/sunum" "$base"

git worktree list
```

Bağımsız testçi aşağıdaki komuttaki `aday_commit_kimligi` yerine incelemeye verilen commit’i yazar. Aynı geliştirme dalını eşzamanlı iki worktree’ye açmak yerine test dalı ve test dizini kullanılır. Denetimci, aday ve kanıt commit’leriyle kabul dosyalarını kendi dalında düzenler.

```bash
git worktree add -b test/kabul-dogrulama "$worktrees/test" aday_commit_kimligi
git worktree add -b denetim/44-olcut "$worktrees/denetim" "$base"
```

Venv ve sabit dış model kopyaları salt okunur kaynaklar gibi paylaşılabilir. Bağımlılık denemesi gerekiyorsa göreve özel venv kullan. Fabrika komutlarının ev dizinindeki model yollarını değiştirme. `git status --short`, `git diff --name-status` ve `git worktree list` ile kapsamı teslimden önce kontrol et.

### Deney çıktıları ve inceleme

- Çıktı yolu kabul eden betiğe görev dizini geçir. Örnek: `~/duck-env/bin/python deneyler/toparlanma.py --output /tmp/microduck-denge-run1`. Grafikleri ve komut satırını aynı kayıtla ilişkilendir.
- Bazı betikler `sonuclar/` veya `sonuclar/ikinci/` altına sabit adla yazar. Bu betikleri yalnız ilgili worktree’de çalıştır. Paralel iki koşu ayrı worktree kullanır. Başlangıç raporlarına yazan yeniden üretim adımlarını da ayrı çalıştır. Ham dosyaları görev adı ve koşu kimliğiyle arşivle. Varsayılan çıktıların taşıma veya Git’e ekleme işini hangi kanıtın kabul için gerektiğine bakarak yap.
- Birini eski çıktıya karşı şaşırtmamak için PR’da önceki/yeni model, parametre, commit, tohum, test, sonuç ve açık sorun birlikte yer alsın. Ortak çalışma zamanına (`duck_sim.py`), başlatıcıya (`sunum.py`) veya iki çalışmanın ortak veri dizinine dokunulacaksa görev sahipleri önce değişikliği koordine eder. MD-LIVE olağan başlatıcı sahibidir. Kontrol ve stil deneyleri kendi çalıştırıcılarında kalır.
- Testçi aday commit’ini temiz durumda doğrular. Denetimci kanıtı aynı 44 ölçüte bağlar. Ekip onayından sonra entegrasyon dalında normal Git birleştirmesi yapılır. Başkasının dalını yeniden yazma veya force push uygulama. Deney çıktıları ve checkpoint’ler teslimde korunur.

## Bir oturumu devret

1. Repo yolu, dal ve commit, temiz/kirli durumu. Erişim için PAT veya parola paylaşımı gerekmez.
2. Açık görev kartı, yapılan son değişiklik ve doğrulanmış davranışa etkisi.
3. Uygulanan komut, model kimliği, aday/checkpoint, başlangıçlar, ham CSV ve grafik yolu.
4. Karşılaştırma sayıları, başarısız deneme, doğrulanamayan adım ve sıradaki bağımsız test.
5. Gerçek ekran veya kullanıcı görsel kabulü gerekiyorsa kayda alınan durum.

İnsan veya başka bir asistan devir alırken bu dosyayı, durum tablosunu ve ilgili kartı aynı commit üzerinden okuyabilir. İlk alınacak karar hangi bağımsız görev dalından devam edileceğidir.

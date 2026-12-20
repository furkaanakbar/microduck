# Microduck çalışma talimatları

- İşe [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [CURRENT_STATUS.md](CURRENT_STATUS.md) ve ilgili [TASKS.md](TASKS.md) kartıyla başla. İlk simülasyonu [SETUP.md](SETUP.md), devir ve Git işlemlerini [HANDOFF.md](HANDOFF.md) üzerinden yap.
- Devir başlangıç commit’i `38107d5`. Kabul referansı 44 eşit ölçütte 35/44 (%79,5). Mevcut varsayılan davranışı ve kabul ölçütlerini koru. Fiziksel kamera entegrasyonu ve OMÜ LaTeX şablonu bu çalışma kapsamı dışında.
- Her görev için ayrı dal ve çalışma ağacı kullan. Başkasının değişikliklerini sıfırlama veya üzerine yazma. Deneysel sonuçları öncelikle göreve özel dizine al. Bazı deney betikleri izlenen dosyaları doğrudan yazar. [Çalışma dizini kuralları](HANDOFF.md#git-dalı-ve-çalışma-dizini).
- Adayları ayrı giriş noktasında tut. Varsayılan yürüyüşü, sunum yolunu veya modeli değiştirmeden önce görev kartının bağımsız doğrulamasını tamamla ve değişikliği incelemeye sun. Kuvvet testi sırasında adayın ölçüm girdileriyle deney düzeneğinin enjekte ettiği kuvveti ayrı tut.
- Eğitim, aday seçimi ve bağımsız doğrulama setlerini ayır. Sonuçta commit, git durumu, Python/MuJoCo sürümü, model özetleri, komut, protokol, tohumlar ve çıktı konumu kayda geçsin. Başarısız koşuları, kesilen itme süresini ve eksik doğrulamayı koru.
- [MODEL_INVENTORY.md](MODEL_INVENTORY.md) dış varlıkların kimliği ve kullanım sınırlarını içerir. Üçüncü taraf varlıklarını depoya kopyalamadan ilgili lisansı doğrula. Kimlik bilgilerini, PAT’leri ve kullanıcıya özel yolları Git’e alma.
- Devirde sayısal testlerle canlı pencere ve görsel onayı ayrı belirt. Kullanıcı görsel kabul vermeden subay veya Şener Şen esintili stilin görsel onayını tamamlandı sayma.

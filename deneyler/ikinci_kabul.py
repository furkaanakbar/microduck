"""İkinci deney paketini önceki 44 kabul satırı üzerinde raporla."""
from collections import Counter
import csv
import json
from statistics import median

from faz_denge import OUT,ROOT

DOC=ROOT/"belgeler"
DIRECTIONS=("on","arka","sag","sol")


def read(name):
    with (OUT/f"{name}.csv").open() as f:
        return list(csv.DictReader(f))


def count(rows,key):
    return sum(int(x[key]) for x in rows)


def select(rows,**fields):
    return [r for r in rows if all(r[k]==str(v) for k,v in fields.items())]


def fractions(rows):
    return " | ".join(f"{count(g,'toparlandi')}/{len(g)}"
                      for direction in DIRECTIONS if (g:=select(rows,yon=direction)))


def main():
    old=(DOC/"Kabul_Denetimi.md").read_text()
    table=[line for line in old.splitlines() if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
    status=Counter(line.split("|")[4].strip() for line in table)
    assert len(table)==44 and status=={"✅":35,"🟡":7,"❌":2}
    imu=read("imu_test")
    newimu=read("imu_zaman_test")
    styles=read("stil_test")
    run=read("kosma_test")
    phase=read("faz_test")
    command=read("komut_test")
    support=read("destek_poligon")
    routing=json.loads((OUT/"komut_checkpoint.json").read_text())
    cfg=json.loads((OUT/"model_sinirlari.json").read_text())
    assert len(phase)==1080 and len(command)==1944
    assert len(imu)==len(newimu)==648 and len(run)==8 and len(styles)==20
    updates={
        16:"Yeni aday dört koşuda ayakta. Erişim artarken tepe yükseklik azaldı. Kullanıcı görsel kabulü açık.",
        17:"Yeni baş ritmi ve kalça yanal hareketi, dört kararlı koşu. Kullanıcı görsel kabulü açık.",
        20:"Tek destekli aday 4/4 ayakta, 20 ms uçuş 0/4. Koşma kabulü açık.",
        25:"Eski hareketler korunuyor. Koşma geçmedi.",
        27:"İtmesiz yanlış alarm 2/72. 4 N için ilk 250 ms’de 209/288 tespit. Canlı kontrolcüye bağlı değil.",
        29:"Yeni adaylar eşlenmiş yürüyüş 4 N koşularında kabulü geçmedi.",
        32:"Ok geometrisi regresyonu geçti. Mac pencere açılışında SIGABRT ve CGL hatası tekrarlandı.",
        39:"İki resmî HEAD ağacında depo geneli lisans sonucu belirsiz. Dosya başlıkları ayrıca kayıtlı.",
        44:"15 bölümlük penceresiz prova mevcut. 15 bölüm ve ok için canlı Mac provası açık.",
    }
    lines=["# Microduck · İkinci geliştirme kabulü","",
           "**%63,6 → %79,5 → %79,5 (35/44).** Aynı ölçütlerde 35 tamam, 7 kısmi, 2 eksik. "
           "Fiziksel kamera ve OMÜ şablonu kapsam dışında. Deneysel adaylar varsayılan kontrolcüye alınmadı.","",
           "| Bölüm | İlk denetim | Önceki | Bu tur |","| --- | ---: | ---: | ---: |",
           "| Yürüme makrosu | 7/7 | 7/7 | 7/7 |",
           "| Kontrol sistemi | 6/7 | 7/7 | 7/7 |",
           "| Yürüyüş ve koşma | 6/11 | 7/11 | 7/11 |",
           "| IMU ve 4 N | 5/10 | 7/10 | 7/10 |",
           "| Ek gereksinimler | 4/9 | 7/9 | 7/9 |","","## 4 N toparlanma","",
           "Kuvvet gövde kütle merkezine 1 saniye uygulanır, önceki 3 saniyelik toparlanma sınırı korunur. "
           "Adaylar seçimde kullanılmamış iki tohum, yön başına 54 koşu ve eşlenmiş başlangıçlarla karşılaştırıldı.","",
           "| Mod | Kontrol | Öne | Arkaya | Sağa | Sola |","| --- | --- | ---: | ---: | ---: | ---: |"]
    for vx in (0.,.15):
        label="Duruş" if vx==0 else "Yürüyüş"
        for data,control,name in ((phase,"onceki","Önceki dayanak"),
                                  (phase,"faz_adayi","Faz / destek adayı"),
                                  (command,"79_5","%79,5 sürümündeki kontrol"),
                                  (command,"acil_komut","Acil komut / faz hızı adayı"
                                   if routing[str(vx)]["index"] else "Acil komut seçimi: temel politika")):
            group=select(data,vx_komut=vx,kontrol=control,kuvvet_N=4.)
            assert all(len(select(group,yon=d))==54 for d in DIRECTIONS)
            lines.append(f"| {label} | {name} | {fractions(group)} |")
    lines+=["","Yürüyüşte acil komut taramasının ayrı seçim kümesi ayarlanmış bir komut profili seçmedi. "
            "O sütunda temel politika, eşlenmiş kör kümede kontrol olarak çalıştırıldı.","","Faz adayında üç yaklaşım tarandı: gerçek temas merkezine göre Capture Point, "
            "dikey temas kuvvetleriyle hesaplanan basınç merkezine göre düzeltme ve kütle merkezine göre düzeltme. "
            "Hepsinde salınım ayağı hedefi ve destek ayağı ayrı güncellendi. İkinci aday geçici hız komutunu ve faz hızını değiştirdi. "
            "Bunlar mevcut hazır ONNX üzerinde arama deneyleridir. Hazır politika veya koşma için yeni bir RL modeli eğitilmedi.","",
            "| Yürüyüş gerileme kontrolü | %79,5 sağ / sol | Acil komut sağ / sol |",
            "| --- | --- | --- |"]
    for f in (2.,3.):
        result=[]
        for c in ("79_5","acil_komut"):
            sub=select(command,vx_komut=.15,kontrol=c,kuvvet_N=f)
            result.append(" / ".join(f"{count(g,'toparlandi')}/{len(g)}" for d in ("sag","sol")
                                     if (g:=select(sub,yon=d))))
        lines.append(f"| {f:.0f} N | {' | '.join(result)} |")
    group=select(support,vx=.15,kontrol="79_5")
    detail=[]
    for d in DIRECTIONS:
        q=[r for r in select(group,yon=d) if float(r["t"])<=.2]
        detail.append(f"{sum(float(r['cp_poligon_m'])<0 for r in q)}/{len(q)}")
    lines+=["",f"İlk 200 ms’de üç eşlenmiş yürüme fazında Capture Point, destek konveks zarfının "
             f"dışında öne/arkaya/sağa/sola sırasıyla {', '.join(detail)} örnekte kaldı. "
             f"Simülasyon robot kütlesi {cfg['0.15']['mass_kg']:.3f} kg. Motor hedef hız sınırı "
             f"{cfg['0.15']['slew_rad_s']:.2f} rad/s. Doyum örnekleri 3,23 Nm sınırına ulaştı. "
             "Duruşun ilk 200 ms’sindeki öne/arkaya düşüşlerde aynı tork doyumu görülmedi. "
             "Temas ölçümü ile modelin öngördüğü yakalama noktası, ayak yerleşimi ve yetersiz toparlanma adımını "
             "incelemek için kullanıldı. Bunlar tek başına düşüşün kesin nedenini kanıtlamaz.","",
             "Hazır ONNX, faz, iki temas biti, IMU, eklemler, komut ve önceki eylemleri alır. "
             "Temas poligonu, dünya kütle merkezi ve kütle merkezinin hızı doğrudan girdiler arasında yer almaz. "
             "Politika her 20 ms’de konum hedefi üretir. Deneyler temas değiştiren toparlanma adımının gerekli olabileceğini "
             "gösteriyor. Öne/arkaya duruşta yalnızca mevcut destek üzerindeki açı düzeltmesi başarı vermedi.","",
             "[Destek zarfı ve tork grafiği](../sonuclar/ikinci/destek_poligon.png) · "
             "[Faz sonuçları](../sonuclar/ikinci/faz_test.csv) · "
             "[Acil komut ve gerileme sonuçları](../sonuclar/ikinci/komut_test.csv)","",
             "## Koşma ve yürüyüş stilleri","",
             "| Çalışma | Ayakta | Koşma kabulü | En uzun uçuş (ms) |","| --- | ---: | ---: | ---: |"]
    for c in ("onceki","tek_destek"):
        q=select(run,kontrol=c)
        lines.append(f"| {c} | {count(q,'ayakta')}/{len(q)} | {count(q,'kosma')}/{len(q)} | "
                     f"{1000*max(float(r['max_ucus_s']) for r in q):.0f} |")
    lines+=["","Önceki denetimdeki 32 ms başka bir başlangıç kümesindeydi. Bu tabloda her iki profil aynı dört başlangıca "
            "girdi. Önceki profilde bir düşüş 1,756 s’de 60°’yi geçti. Sol kalça, sol ayak bileği ve sağ kalçada "
            "3,23 Nm sınırına ulaşan torklar kaydedildi. Tek destekten itiş ve iniş geri beslemesi ayakta kalmayı "
            "iyileştirdi, uçuş ölçütünü karşılayamadı. Kalkış/iniş anları ve ayak kuvveti "
            "[500 Hz izde](../sonuclar/ikinci/kosma_iz.csv).","",
            "| Stil | Ayakta | İleri erişim sol / sağ (mm) | Ayak yüksekliği sol / sağ (mm) | Diz sol / sağ (°) | Tepe gövde eğimi medyanı (°) |",
            "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for style in dict.fromkeys(r["grup"] for r in styles):
        q=select(styles,grup=style)
        vals=[median(float(r[k]) for r in q)*u for k,u in (
              ("sol_uzanma_m",1000),("sag_uzanma_m",1000),("sol_yukseklik_mm",1),
              ("sag_yukseklik_mm",1),("sol_diz_deg",1),("sag_diz_deg",1),("egim_deg",1))]
        lines.append(f"| {style} | {count(q,'ayakta')}/{len(q)} | {vals[0]:.1f} / {vals[1]:.1f} | "
                     f"{vals[2]:.1f} / {vals[3]:.1f} | {vals[4]:.1f} / {vals[5]:.1f} | {vals[6]:.1f} |")
    lines+=["","Subay adayında ileri erişim arttı, ayak yüksekliği azaldı. Mizahi adayda baş hareketi ve gövde ritmi "
            "değişti. Dört koşu ikisinde de ayakta geçti. Varsayılan stiller korunuyor ve görsel onay bekliyor.","",
            "[Subay animasyonu](../sonuclar/ikinci/subay_karsilastirma.gif) · "
            "[Şener Şen esintili animasyon](../sonuclar/ikinci/sener-sen_karsilastirma.gif) · "
            "[Subay videosu](../sonuclar/ikinci/subay_karsilastirma.avi) · "
            "[Şener Şen esintili video](../sonuclar/ikinci/sener-sen_karsilastirma.avi) · "
            "[Motor grafikleri](../sonuclar/ikinci/stil_motor.png)","",
            "## IMU algılama","",
            "Girdi ham jiroskop, ivmeölçer ve nominal faz/komut referansıdır. Kuvvet ve gövde eğimi değerlendirme etiketidir. "
            "Yanlış negatif, kuvvet başladıktan sonraki ilk 250 ms’de tespit olmamasıdır. Gecikme medyanı yalnız erken tespitlerde hesaplandı. "
            "Eğitim, eşik seçimi ve test farklı tohumlardadır. Algılayıcı deneyde kontrolcü komutlarına bağlı değildi.","",
            "| Algılayıcı | İtmesiz yanlış pozitif | 2 N tespit / kaçan | 4 N tespit / kaçan | 4 N medyan gecikme |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for name,sub in (("Faz artığı",imu),("Zaman pencereli model",newimu)):
        clean=select(sub,N=0.)
        two=select(sub,N=2.)
        four=select(sub,N=4.)
        a,b=count(two,"hit"),count(four,"hit")
        delay=median(float(r["delay"]) for r in four if r["delay"])
        lines.append(f"| {name} | {count(clean,'any')}/{len(clean)} | {a} / {len(two)-a} | "
                     f"{b} / {len(four)-b} | {1000*delay:.0f} ms |")
    lines+=["","[Sensör, algılama ve motor zaman grafiği](../sonuclar/ikinci/imu_zaman_modeli.png) · "
             "[Bağımsız test CSV’si](../sonuclar/ikinci/imu_zaman_test.csv)","",
             "## Mac ve lisans","",
             "Boş MuJoCo modelinde görüntüleyici oluşturulurken CGLChoosePixelFormat bağlantı hatasını tekrar verdi. "
             "mjpython SIGABRT ile kapandı. 15 bölümlük canlı prova ve ekrandaki kuvvet oku henüz doğrulanmadı. "
             "İki resmî dış Git ağacında depo düzeyinde lisans dosyası bulunmadı.","",
             "[Canlı sunum tanısı ve yerel prova](Canli_Sunum_Teshisi.md) · [Lisans doğrulaması](06_Lisans.md)","",
             "## Aynı 44 gereksinim","",
             "| No | Gereksinim | İlk | %79,5 sürümü | Bu tur | Kanıt |",
             "| ---: | --- | :---: | :---: | :---: | --- |"]
    for raw in table:
        i,label,first,prior,evidence=[x.strip() for x in raw.strip("|").split("|")]
        lines.append(f"| {i} | {label} | {first} | {prior} | {prior} | {updates.get(int(i),evidence)} |")
    (DOC/"Ikinci_Kabul_Denetimi.md").write_text("\n".join(lines)+"\n")
    print("35 / 44 = %79,5")


if __name__=="__main__":
    main()

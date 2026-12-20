"""Ham kayıtları rapor tablolarına ve karşılaştırma grafiklerine dönüştürür."""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
O=ROOT/"olcum"
I=O/"itme"
BK=chr(96)


def read(path,n=None):
    with path.open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    if n is not None:
        assert len(rows)==n,(path,len(rows),n)
    return rows


def write(path,lines):
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")


def counts(rows):
    return (sum(int(r["toparlandi"]) for r in rows),sum(int(r["ayakta"]) for r in rows),len(rows))


def cell(rows):
    r,a,n=counts(rows)
    return f"{r}/{n} ({a} ayakta)"


def lookup(rows,**fields):
    return [r for r in rows if all(str(r[k])==str(v) for k,v in fields.items())]


def itme():
    first=read(I/"itme_kor_test.csv",1134)
    last=read(I/"itme_tekrar.csv",648)
    choices=read(I/"itme_iterasyon.csv",10)
    clean=read(I/"itmesiz_tekrar.csv",80)
    for rows,policies,forces in ((first,("orijinal","karma","secilen"),(-4.,4.,-3.,3.,-2.,2.,0.)),
                                 (last,("orijinal","secilen"),(-4.,4.,-3.,3.,-2.,2.))):
        for vx in (0.,.15):
            for model in policies:
                for f in forces:
                    one=lookup(rows,vx=vx,kontrol=model,kuvvet_N=f)
                    assert len(one)==27 and {int(r["faz"]) for r in one}==set(range(27)),(vx,model,f)
    sec_left=lookup(first+last,vx=.15,kontrol="secilen",kuvvet_N=4.)
    sec_right=lookup(first+last,vx=.15,kontrol="secilen",kuvvet_N=-4.)
    lines=["# Aşama 3 · Bir saniyelik 4 N itme sonrası toparlanma","",
        "## Amaç ve yöntem","",
        "Gövde kütle merkezine xfrc_applied ile bir saniye boyunca yanal kuvvet uygulandı. "
        "Düşme eşiği 0,10 m gövde yüksekliği veya 60° eğimdi. Kuvvet bitiminden sonraki üç saniye "
        "içinde toparlanma değerlendirilirken son bir saniyede eğimin 10,5° altında kalması ve "
        "yanal mutlak ortalama hızın 0,08 m/s değerini geçmemesi istendi. Yürüyüşte ileri hız "
        "bandı 0,06–0,24 m/s, sıfır komutunda mutlak hız sınırı 0,06 m/s olarak kullanıldı.","",
        "Daha önce eğitilen karma düzeltmenin üzerine IMU ve ayak temasına dayalı yan destek davranışı "
        "denendi. Salınan ayak yanal/yukarı yerleştirme, destek ayak kalçası, geçici ileri yavaşlama ve "
        "yanal hız ile değiştirildi. Kuvvetin işareti ya da büyüklüğü kontrolcüye verilmedi. "
        "İlk iterasyon 2 N, ikincisi 2–3 N, sonrakiler 2–4 N ile çalıştı. "
        "Aday seçiminde düşük kuvvet koşullarından sonra iki yönden zayıf olan 4 N başarısı önceliklendirildi. "
        "Ana ONNX modeli sabit kaldı. Kullanılan ödül, izleme ve sağ kalım puanlarına toparlanma primi ekler "
        "ve düşük kuvvette gerilemeyi cezalandırır. Playground eğitim kodu yanal hız bileşenlerine darbe "
        "uygularken bu deney sürekli gövde kuvveti uygular.","",
        "Eğitim tohumu 581129, aday seçim tohumu 581131. Doğrulama tohumları 781137 ve 781141. "
        "Her iki doğrulama tohumu ayrı fizik başlangıçları üretir ve her yön için 27 fazın tümünü kapsar. "
        "Aynı tohum ve fazda karşılaştırılan kontrolcüler aynı başlangıç durumundan çalışır.","",
        "## Beş iterasyon","",
        "| Hız komutu | İterasyon | Hipotez | Aday | Seçim kümesinde 4 N toparlanma / 16 |",
        "| --- | ---: | --- | ---: | ---: |"]
    for r in choices:
        lines.append(f"| {r['vx']} | {r['iterasyon']} | {r['hipotez'].replace('_',' ')} | {r['aday']} | {r['4N_toparlandi']}/16 |")
    for vx in (0.,.15):
        lines += ["",f"## {'İleri yürüyüş' if vx else 'Sıfır hız komutu'} · yön karşılaştırması","",
            "Her hücre toparlanma/toplam ve ayakta bitirme sayısını gösterir. İki tohum birlikte.",
            "Karma aday birinci tohumda ayrıca ölçüldü ve ham tabloda ayrı saklandı.","",
            "| Kuvvet | Yön | Orijinal | Seçilen aday |",
            "| ---: | --- | ---: | ---: |"]
        for mag in (2.,3.,4.):
            for sign in (-1,1):
                stats=[]
                for model in ("orijinal","secilen"):
                    stats.append(cell(lookup(first+last,vx=vx,kontrol=model,kuvvet_N=mag*sign)))
                lines.append(f"| {mag:g} N | {'Sağa' if sign<0 else 'Sola'} | {' | '.join(stats)} |")
    lines += ["","## İtmesiz hız ve yön geçişleri","",
              "| Geçiş | Orijinal ayakta | Seçilen ayakta | Orijinal ortalama yön (°) | Seçilen ortalama yön (°) |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for phase in ("duz","sol","sag","dusuk","hizlan"):
        a,b=[lookup(clean,kontrol=x,asama=phase) for x in ("orijinal","secilen")]
        d,e=[np.mean([float(r["yon_deg"]) for r in x]) for x in (a,b)]
        lines.append(f"| {phase} | {sum(int(r['ayakta']) for r in a)}/{len(a)} | "
                     f"{sum(int(r['ayakta']) for r in b)}/{len(b)} | {d:.1f} | {e:.1f} |")
    # Representative success contrasted with the original at the same force and startup.
    chosen=lookup(first,vx=.15,kontrol="secilen")
    sample=next((r for r in chosen if abs(float(r["kuvvet_N"]))==4 and r["toparlandi"]=="1"),None)
    if sample is None:
        sample=next(r for r in chosen if abs(float(r["kuvvet_N"]))==4)
    ref=lookup(first,vx=.15,kontrol="orijinal",kosu=sample["kosu"],kuvvet_N=sample["kuvvet_N"])[0]
    lines += ["","## Eşleşmiş faz ve sağ-sol farkı","",
        f"Örnek eşleşme faz {sample['faz']}, koşu {sample['kosu']}, "
        f"{'sağa' if float(sample['kuvvet_N'])<0 else 'sola'} 4 N. "
        f"İtme öncesi temas sol={sample['sol_destek']}, sağ={sample['sag_destek']}. "
        f"İlk yarım saniye mutlak gyro tepe değeri orijinalde {float(ref['ilk_0_5_s_gyro_tepe_deg_s']):.1f}°/s, "
        f"seçilen adayda {float(sample['ilk_0_5_s_gyro_tepe_deg_s']):.1f}°/s. "
        f"İlk sol/sağ basma noktası, itmeden önceki gövdeye göre yanal metre cinsinden "
        f"orijinalde ({ref['sol_ilk_basma_y_m'] or 'temas yok'}, {ref['sag_ilk_basma_y_m'] or 'temas yok'}), "
        f"adayda ({sample['sol_ilk_basma_y_m'] or 'temas yok'}, {sample['sag_ilk_basma_y_m'] or 'temas yok'}). "
        "Ham izde gyro, ivme, motor hedefleri, tek ve çift destek ile ayak yanal konumları bulunur.",""]
    for f in (-4.,4.):
        success=lookup(first+last,vx=.15,kontrol="secilen",kuvvet_N=f)
        s=[r for r in success if r["toparlandi"]=="1"]
        fail=[r for r in success if r["toparlandi"]=="0"]
        def describe(data):
            if not data:
                return "örnek yok"
            peak=np.median([float(r["ilk_0_5_s_gyro_tepe_deg_s"]) for r in data])
            pre=sorted({r["sol_destek"]+"/"+r["sag_destek"] for r in data})
            return f"{len(data)} koşu, medyan gyro tepesi {peak:.1f}°/s, başlangıç sol/sağ temasları {', '.join(pre)}"
        lines.append(f"- {'Sağa' if f<0 else 'Sola'} 4 N. Başarılı: {describe(s)}. Başarısız: {describe(fail)}.")
    lines += ["","Temas ve gyro farkları belirli fazlarla ilişkilidir. Tek bir motorun veya sensörün "
              "asimetriye neden olduğu bu deneyle doğrulanmadı.","",
              "## Sonuç ve sınırlar","",
              f"İleri yürüyüşte sağa {cell(sec_right)}, sola {cell(sec_left)}. "
              "Her yön için %90 ölçütü 54 koşuda en az 49 toparlanma gerektirir."]
    if any(counts(s)[0]<49 for s in (sec_right,sec_left)):
        lines.append("Kabul ölçütü karşılanmadı. Aday ağırlıklar yerel deney olarak saklandı ve ana ONNX devreye alımına uygulanmadı.")
    lines += ["","Kod itme_bitirme.py ve itme_ek_dogrulama.py. Ham veri olcum/itme klasöründe.",
              "Tekrar için iki betik sırayla Python 3.12 deney ortamında çalıştırılır."]
    fig,axes=plt.subplots(2,2,figsize=(11,6),sharey=True)
    labels=[2,3,4]
    for ax,(vx,sign) in zip(axes.flat,((0.,-1),(0.,1),(.15,-1),(.15,1))):
        x=np.arange(3)
        for j,(model,color,ad) in enumerate((("orijinal","#8392a7","Orijinal"),("secilen","#167869","Seçilen"))):
            bars=ax.bar(x+(j-.5)*.38,[counts(lookup(first+last,kontrol=model,vx=vx,kuvvet_N=float(sign*n)))[0] for n in labels],
                        width=.34,color=color,label=ad)
            ax.bar_label(bars,padding=2,fontsize=8)
        ax.set_title(f"{'Yürüyüş' if vx else 'Sıfır hız'} · {'sola' if sign>0 else 'sağa'}")
        ax.set_xticks(x,labels)
        ax.set_ylim(0,60);ax.grid(axis="y",alpha=.21)
    axes[0,0].legend(loc="lower left",frameon=False)
    for ax in axes[:,0]:ax.set_ylabel("Toparlanma / 54")
    for ax in axes[1]:ax.set_xlabel("Kuvvet (N)")
    fig.tight_layout()
    fig.savefig(I/"toparlanma_orani.png",dpi=140)
    plt.close(fig)
    matched=read(I/"itme_iz.csv")
    p=lookup(matched,kontrol="orijinal",kosu=sample["kosu"],kuvvet_N=sample["kuvvet_N"])
    q=lookup(matched,kontrol="secilen",kosu=sample["kosu"],kuvvet_N=sample["kuvvet_N"])
    motors=[k for k in matched[0] if k.startswith(("left_","right_"))]
    common=min(len(p),len(q))
    def series(r,key):return np.array([float(x[key]) for x in r])
    motor=max(motors,key=lambda k:np.mean((series(p[:common],k)-series(q[:common],k))**2))
    rms=float(np.sqrt(np.mean((series(p[:common],motor)-series(q[:common],motor))**2)))
    lines+=["",f"Eşleşmiş örneğin ortak zaman penceresinde en büyük RMS motor hedefi değişimi {motor} eklemindeydi ({rms:.2f}°). Grafikte bu eklemin zaman izi gösterilir."]
    write(ROOT/"03_Itme_Toparlanma.md",lines)
    fig,axes=plt.subplots(4,1,figsize=(9,8),sharex=True)
    for vals,label,color in ((p,"Orijinal","#748096"),(q,"Seçilen","#127e6b")):
        t=series(vals,"zaman_s")
        for ax,key,y in zip(axes,("egim_deg","gyro_roll_deg_s","sag_ayak_y_m",motor),
                            ("Gövde eğimi (°)","Gyro roll (°/s)","Sağ ayak y (m)",f"{motor}\nhedef (°)")):
            ax.plot(t,series(vals,key),color=color,label=label)
            ax.set_ylabel(y);ax.grid(alpha=.2);ax.axvspan(0,1,alpha=.07,color="#9f6238")
    axes[0].legend(frameon=False)
    axes[-1].set_xlabel("İtme başlangıcından itibaren süre (s)")
    fig.suptitle(f"4 N · aynı başlangıç ve aynı faz ({sample['faz']})")
    fig.tight_layout()
    fig.savefig(I/"itme_egim_motor.png",dpi=140)
    plt.close(fig)
    for r in (sec_right,sec_left):print("4N",cell(r))


def styles():
    style=read(O/"stil_itme.csv",84)
    fast=read(O/"hiz_ve_kosma.csv",28)
    extra=read(O/"hiz_subay_ek.csv",3)
    head=read(O/"cizgi_ozet.csv",6)
    lines=["# Aşama 4 · Yeni yürüyüşler ve koşma sınırı","",
        "## Amaç ve yöntem","",
        "Normal politika iki stilin de çekirdeğidir. Subay sürümü kaydedilmiş yüksek adım ayarını kullanır. "
        "Tempo 1,04, hedef ileri ayak farkı 20 mm, ek yükseklik 19 mm, salınım 0,22 s ve bilek katsayısı 0,6. "
        "Şener Şen esinli yorumda kısa, hafif sekmeli adım ve baş salınımı kullanıldı. Tempo 0,91, "
        "ileri ayak farkı 9 mm, ek yükseklik 14 mm ve salınım 0,19 s. Baş sapma hedefi 0,12 rad, "
        "baş eğimi 0,11 rad, baş yuvarlanması 0,10 rad genlikle uygulanır. Bu prototip özgün bir stil yorumudur. "
        "Belirli bir sahneyle görsel benzerlik için kullanıcı referansı test edilmedi.","",
        "Bu parametreler çıkarımda kullanılan ek ayak ve baş referanslarıdır. Polinom veri dosyası ve "
        "Playground taklit ödülü korundu. Stil eğitimi yapılacaksa hedeflenen ayak yüksekliği, taban eğimi, "
        "salınım zamanı ve baş hareketi taklit hata terimlerine girer. Düşme ve hedef hız terimleri korunur. "
        "Mevcut taklit kodu ağırlıkları eklem konumu 15, eklem hızı 0,001 ve temas 1 olarak tanımlar. "
        "Bu aşamada yeni bir ONNX eğitim sonucu üretilmedi.","",
        "## İtme karşılaştırması","",
        "Hücreler toparlanan/toplam ve ayakta sayısını gösterir. Her yönün dört ayrı başlangıcı vardır. "
        "İtmesiz satırda ayakta bitirme, stil gösteriminin ölçütüdür. Toparlanma ölçütü ayrıca yön ve hızı kontrol eder.","",
        "| İtme | Yön | Normal | Subay | Mizahi |","| ---: | --- | ---: | ---: | ---: |"]
    for force in (0.,-2.,2.,-3.,3.,-4.,4.):
        row=" | ".join(cell(lookup(style,stil=s,kuvvet_N=force)) for s in ("normal","subay","mizahi"))
        lines.append(f"| {abs(force):g} N | {'Sağa' if force<0 else 'Sola' if force else 'İtmesiz'} | {row} |")
    s=[r for r in fast if r["stil"]=="hiz_dogrulama"]
    low=min(float(r["ortalama_ileri_m_s"]) for r in s)
    high=max(float(r["ortalama_ileri_m_s"]) for r in s)
    amax=max(float(r["en_uzun_ucus_s"]) for r in fast)
    x=[float(r["ortalama_ileri_m_s"]) for r in extra]
    lines += ["","## Koşma ve aktüatör sınırı","",
          "XML tork sınırı ±3,23 Nm. Yazılım hedef açısının değişim sınırı 5,24 rad/s. "
          "İkincisi ölçülen gerçek eklem hızının veya donanım tork-hız eğrisinin üst sınırı olarak kullanılmadı. "
          f"25 hız/tempo ve üç normal hız doğrulamasında en uzun temas kaybı {amax*1000:.0f} ms. "
          "20 ms veya üzeri tekrar eden uçuş gözlenmedi. Bazı koşularda tork 3,23 Nm sınırına ulaştı. "
          f"Ölçülen maksimum eklem hızı {max(float(r['tepe_eklem_hizi_rad_s']) for r in fast):.2f} rad/s. "
          "Bu veriler koşma politikasını doğrulamıyor. Donanımın fiziksel olarak koşamayacağına ilişkin "
          "bir sınır testi de yapılmadı.","",
          f"Normal politika için belgelenen hız aralığındaki en hızlı ayar 0,15 m/s ve 1,40 tempo. "
          f"Üç ayrı 7 s koşuda {low:.3f}–{high:.3f} m/s gerçek ortalama ilerleme sağladı. "
          f"Yüksek adım sürümü ayrı üç ölçümde {min(x):.3f}–{max(x):.3f} m/s verdi. "
          "İki ayar da uçuş evresi oluşturmayan yürüyüş olarak kaydedildi. İtme tablosu yüksek adımın "
          "daha düşük dayanımını gösterir.","",
          "Yazılan dosyalar yuruyus_stilleri.py ve demo.py. Makine tarafından üretilen hız ve "
          "itme tabloları olcum klasöründe. İzleme komutları README dosyasında."]
    write(ROOT/"04_Yeni_Yuruyusler.md",lines)
    lines=["# Aşama 5 · Çizgi izleme","",
        "Sanal gri kamera, MuJoCo'daki gövde konumuna ve dönüşüne bağlanır. Kamera ışınları zemin "
        "düzlemindeki matematiksel çizgiye düşürülür. Bu CPU görüntüleme yöntemi OpenGL penceresi "
        "gerektirmez. Kontrol katmanı yalnızca görüntüyü okur. İlgili piksel satırlarında koyu "
        "çizginin merkezi bulunur. Satırlara doğru uydurularak normalize merkez sapması ve yön "
        "yaklaşımı çıkarılır. Kazançlarla dönüş hızı hesaplanır, sert dönüşte ileri hız azaltılır. "
        "Görüntüde yeterli çizgi kalmazsa sıfır hareket komutu verilir. Simülasyon hata ölçümü "
        "için dünya konumunu ayrıca kaydeder.","",
        "Sıla'nın kamera modülü için aktarım arayüzü ofset, yön ve geçerli ölçüm bayrağından oluşur. "
        "Pozitif yatay hata çizginin robotun solunda olduğunu ve pozitif dönüş komutunu ifade eder. "
        "Demo 10 Hz algı ve 50 Hz hareket politikasını kullanır. Gerçek kamera, ışık koşulları ve "
        "Sıla'nın modülüyle birlikte test edilmedi.","",
        "| Başlangıç ofseti (cm) | Kontrol | Çizgiye RMS hata (cm) | İlerleme (m) | Çizgi tespiti |",
        "| ---: | --- | ---: | ---: | ---: |"]
    for r in head:
        kind="Kamera" if r["kamera"]=="1" else "Düz komut"
        lines.append(f"| {100*float(r['ofset_m']):+.1f} | {kind} | {100*float(r['rmse_m']):.2f} | "
                     f"{float(r['ilerleme_m']):.2f} | {100*float(r['gorunur_oran']):.0f}% |")
    lines+=["","Altı testin altısı düşmeden 15 saniye sürdü. Dosyalar cizgi_izleme.py ve "
             "olcum/cizgi_demo.png. İzlenen çizgi ve kamera kareleri aynı grafikte yer alır."]
    write(ROOT/"05_Cizgi_Izleme.md",lines)


if __name__=="__main__":
    itme()
    styles()

"""Tek komutla bütün gösterimler: menü, arka arkaya gösterim ve video kaydı.

    ./Microduck_Gosterim.command               menüyü açar
    ./Microduck_Gosterim.command 4             4 numaralı gösterimi açar
    ./Microduck_Gosterim.command hepsi         bütün gösterimleri sırayla oynatır
    ./Microduck_Gosterim.command kaydet 4      ekranda göstermek yerine MP4 kaydeder

Her gösterim `gosterimler/` içinde bir JSON dosyasıdır; yeni hareket eklemek için dosya koymak yeterlidir:
    {"ad": "Subay yürüyüşü", "komut": ["sunum.py", "subay"], "calistirici": "mjpython",
     "tek": ["--bir-kez"], "kaydet": ["--kaydet", "{cikti}"]}
"tek" arka arkaya gösterimde, "kaydet" kayıtta komuta eklenir. "kaydet" yoksa o gösterim kaydedilmez.
Sıra numarası dosya adından gelir (10-..., 20-...).
"""
import json
import os
from pathlib import Path
import subprocess
import sys

KOK = Path(__file__).resolve().parent
KAYIT = Path.home() / "Movies" if (Path.home() / "Movies").is_dir() else KOK


def gosterimler():
    g = []
    for y in sorted((KOK / "gosterimler").glob("*.json")):
        d = json.loads(y.read_text(encoding="utf-8"))
        # Ağırlığı ya da betiği henüz eklenmemiş gösterim menüde görünmez.
        if all((KOK / x).exists() for x in [d["komut"][0], *d.get("gerekli", [])]):
            g.append(d | {"dosya": y.stem})
    return g


def calistir(g, ek=()):
    python = Path(sys.executable).with_name(g.get("calistirici", "python"))
    if not python.exists():
        print(f"{python.name} bu bilgisayarda yok, '{g['ad']}' atlandı.")
        return 1
    print(f"\n▶ {g['ad']}", flush=True)
    return subprocess.run([str(python), str(KOK / g["komut"][0]), *g["komut"][1:], *ek], cwd=KOK,
                          env=os.environ | {"PYTHONPATH": str(KOK)}).returncode


def kaydet(g):
    if "kaydet" not in g:
        print(f"'{g['ad']}' için kayıt desteklenmiyor.")
        return 1
    cikti = KAYIT / f"Microduck_{g['dosya']}.mp4"
    kod = calistir(g, [x.format(cikti=cikti) for x in g["kaydet"]])
    if not kod:
        print(f"Kaydedildi: {cikti}")
    return kod


def hepsi(g):
    for i, x in enumerate(g):
        if calistir(x, x.get("tek", [])):
            print(f"'{x['ad']}' hatayla kapandı, sıradakine geçiliyor.")


def sec(g, metin):
    if metin.isdigit() and 1 <= int(metin) <= len(g):
        return g[int(metin) - 1]
    print(f"Geçersiz seçim: {metin}")


def main():
    g, a = gosterimler(), sys.argv[1:]
    if a and a[0] in ("-h", "--help"):
        print(__doc__)
    elif a and a[0] == "hepsi":
        hepsi(g)
    elif a and a[0] == "kaydet":
        kod = [kaydet(x) if (x := sec(g, n)) else 1 for n in a[1:] or [str(i + 1) for i, x in enumerate(g) if "kaydet" in x]]
        sys.exit(max(kod))
    elif a:
        sys.exit(calistir(x) if (x := sec(g, a[0])) else 1)
    else:
        while True:
            print("\nMICRODUCK GÖSTERİMLERİ")
            for i, x in enumerate(g):
                print(f"  {i + 1:2d}  {x['ad']}")
            print("   h  Hepsini sırayla oynat\n  k4  4 numarayı video olarak kaydet\n   q  Çıkış")
            try:
                s = input("Seçim: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return
            if s in ("q", ""):
                return
            if s == "h":
                hepsi(g)
            elif s.startswith("k"):
                if x := sec(g, s[1:].strip()):
                    kaydet(x)
            elif x := sec(g, s):
                calistir(x)


if __name__ == "__main__":
    main()

"""Tek komutla bütün gösterimler: menü, arka arkaya gösterim ve video kaydı.

    ./Microduck_Gosterim.command               menüyü açar
    ./Microduck_Gosterim.command 4             4 numaralı gösterimi açar
    ./Microduck_Gosterim.command hepsi         bütün gösterimleri sırayla oynatır
    ./Microduck_Gosterim.command kaydet 4      ekranda göstermek yerine MP4 kaydeder

Gösterimler `gosterimler.json` içindedir. "calistirici" yoksa python kullanılır; "kayit": false olan
gösterim penceresini kendisi yönetir ve MP4 olarak kaydedilmez.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

KOK = Path(__file__).resolve().parent
KAYIT = Path.home() / "Movies" if (Path.home() / "Movies").is_dir() else KOK


def gosterimler():
    return json.loads((KOK / "gosterimler.json").read_text(encoding="utf-8"))


def calistir(g, ek=()):
    python = Path(sys.executable).with_name(g.get("calistirici", "python"))
    if not python.exists():
        print(f"{python.name} bu bilgisayarda yok, '{g['ad']}' atlandı.")
        return 1
    print(f"\n▶ {g['ad']}", flush=True)
    return subprocess.run([str(python), str(KOK / g["komut"][0]), *g["komut"][1:], *ek], cwd=KOK,
                          env=os.environ | {"PYTHONPATH": str(KOK)}).returncode


def kaydet(g):
    if not g.get("kayit", True):
        print(f"'{g['ad']}' için kayıt desteklenmiyor.")
        return 1
    cikti = KAYIT / f"Microduck_{g['kod']}.mp4"
    kod = calistir(g, ["--kaydet", str(cikti)])
    if not kod:
        print(f"Kaydedildi: {cikti}")
    return kod


def hepsi(g):
    for i, x in enumerate(g):
        if calistir(x, ["--bir-kez"] if x.get("kayit", True) else []):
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
        kod = [kaydet(x) if (x := sec(g, n)) else 1 for n in a[1:] or [str(i + 1) for i, x in enumerate(g) if x.get("kayit", True)]]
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

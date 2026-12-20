"""Stil hedeflerinin ölçülen sapmasını raporlayan bağımsız değerlendirme."""
import csv
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parent/"olcum"


def main():
    profiles={"subay":(20.,20.,None),"mizahi":(13.,11.,18.)}
    with (OUT/"stil_itme.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    with (OUT/"stil_hedef_sapmasi.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(("stil","bekleme_s","basili_kalma","ayak_hedef_RMS_mm","bas_yaw_aralik_hatasi_deg","stil_puani"))
        for row in rows:
            name=row["stil"]
            if name not in profiles or float(row["kuvvet_N"]):
                continue
            left,right,yaw=profiles[name]
            foot=float(np.sqrt(np.mean([(float(row["sol_taban_tepe_mm"])-left)**2,
                                       (float(row["sag_taban_tepe_mm"])-right)**2])))
            head=abs(float(row["bas_yaw_aralik_deg"])-yaw) if yaw is not None else 0.
            safe=int(row["ayakta"])
            value=safe*(float(np.exp(-(foot/5.)**2))+.25*float(np.exp(-(head/10.)**2)))
            w.writerow((name,row["bekleme_s"],safe,foot,head,value))


if __name__=="__main__":
    main()

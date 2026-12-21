"""İkinci bağımsız tohum ve itmesiz geçiş doğrulaması."""
import csv
import numpy as np

from itme_bitirme import YanAdim, NO, OUT, SHAPE, saves, observed, clean

SEED=781141


def main():
    with (OUT/"itme_tekrar.csv").open("w",newline="",encoding="utf-8-sig") as f, \
         (OUT/"itmesiz_tekrar.csv").open("w",newline="",encoding="utf-8-sig") as g:
        w,c=csv.writer(f),csv.writer(g)
        w.writerow(("vx","kontrol","seed","kosu","kuvvet_N","faz","sol_destek","sag_destek",
                    "ayakta","toparlandi","sure_s","tepe_egim_deg","ilk_0_5_s_gyro_tepe_deg_s",
                    "sol_ilk_basma_y_m","sag_ilk_basma_y_m"))
        c.writerow(("kontrol","seed","kosu","asama","ayakta","xy_yer_degistirme_m","yon_deg"))
        for vx in (0.,.15):
            sim=YanAdim()
            states=saves(sim,vx,SEED,27,(.002,.006,.014,.016,.018))
            with np.load(OUT/f"itme_secilen_{vx:.2f}.npz",allow_pickle=False) as p:
                params=(p["agirliklar"],p["yan_adim"])
            for label,(matrix,steps) in (("orijinal",(np.zeros(SHAPE),NO)),("secilen",params)):
                for i,(k,state) in enumerate(states.items()):
                    for force in (-4.,4.,-3.,3.,-2.,2.):
                        r,_=observed(sim,state,matrix,steps,vx,force)
                        w.writerow((vx,label,SEED,k[1],force,*r))
                    if vx and i<8:
                        c.writerows((label,SEED,k[1],*r) for r in clean(sim,state,vx,matrix,steps))
                f.flush()
                g.flush()


if __name__=="__main__":
    main()

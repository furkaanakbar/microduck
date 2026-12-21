"""Yön-duyarlı politika için ayrı 3 N gerileme deneyi."""
import csv
from itertools import product
import json

import numpy as np

from toparlanma import ROOT, initial_states, old_parameters, trial
from yone_duyarli import DirectionalDuck, BLIND


def main():
    root=ROOT/"sonuclar"
    settings=json.loads((root/"yon_ayar.json").read_text())["results"]
    rows=[]
    for vx,seed in product((0.,.15),BLIND):
        sim=DirectionalDuck()
        states=initial_states(sim,vx,seed,27)
        sim.set_legacy(old_parameters(vx))
        for name,param in (("onceki",[1.,0.,1.,0.,0.]),("yone_duyarli",settings[str(vx)]["settings"])):
            sim.params=np.asarray(param)
            for (_,case),s in states.items():
                for d in ("sag","sol"):
                    r=trial(sim,s,vx,d,3.)
                    rows.append(dict(vx=vx,seed=seed,kosu=case,yon=d,kuvvet_N=3.,kontrol=name,**r))
    with (root/"yon_3N_gerileme.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


if __name__=="__main__":
    main()

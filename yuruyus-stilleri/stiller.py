"""Stil tanımları. Değerler uzunlukta metre, açıda radyandır."""
from referans import Stil

MANKEN = Stil(
    ad="manken", baslik="MANKEN YÜRÜYÜŞÜ", periyot=.80, hiz=.18, aciklik=.075, destek=.54,
    salinim=((.35, -.02, .022, .022, -.10), (.62, .03, .024, .022, 0.), (.85, .062, .012, .004, .06)),
    yukselme=.024, one_egim=-.02, yanal=.016, yatma=.14, donme=.17, ziplama=.002,
    boyun=(-.10, 0., 0.), bas_on=(.05, 0., 0.), bas_donme=(0., .16, 1.57), bas_yatma=(0., 0., 0.))

MANKEN2 = Stil(
    ad="manken2", baslik="MANKEN YÜRÜYÜŞÜ", periyot=.84, hiz=.20, aciklik=.050, destek=.54,
    salinim=((.35, -.02, .022, .030, -.10), (.62, .03, .024, .028, 0.), (.85, .072, .012, .004, .06)),
    yukselme=.025, one_egim=-.02, yanal=.012, yatma=.18, donme=.19, ziplama=.002,
    boyun=(-.10, 0., 0.), bas_on=(.05, 0., 0.), bas_donme=(0., .19, 1.57), bas_yatma=(0., -.10, 0.))

SUBAY = Stil(
    ad="subay", baslik="SUBAY YÜRÜYÜŞÜ", periyot=1.16, hiz=.10, aciklik=.13, destek=.49,
    salinim=((.20, -.025, .012, 0., .0), (.56, .096, .050, 0., .50), (.74, .096, .045, 0., .48), (.93, .058, .006, 0., .06)),
    yukselme=.031, one_egim=-.07, yanal=.034, yatma=.06, donme=0.,
    boyun=(-.17, 0., 0.), bas_on=(-.10, 0., 0.))

MIZAHI = Stil(
    ad="mizahi", baslik="MİZAHİ YÜRÜYÜŞ", periyot=.64, hiz=.11, aciklik=.17, destek=.54,
    salinim=((.5, .0, .034, .0, .10),), ayak_acik=.35,
    yukselme=-.010, one_egim=.08, yanal=.028, yatma=.16, donme=.10, ziplama=.006,
    boyun=(.25, .16, 0.), bas_on=(-.25, .16, 1.0), bas_donme=(0., .30, 0.), bas_yatma=(0., .25, 1.57))

STILLER = {s.ad: s for s in (MANKEN, MANKEN2, SUBAY, MIZAHI)}

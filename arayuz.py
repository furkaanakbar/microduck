"""arayuz.py - Gorus (Sila) ile denetleyici (Furkan) arasindaki sozlesme.

Her kamera karesi icin gorus yazilimi bir `Tespit` uretir, durum makinesi onu tuketir.

Koordinatlar (goruntu merkezine gore, normalize):
    x : -1 (en sol)  ...  +1 (en sag)
    y : -1 (en ust)  ...  +1 (en alt)
Nokta bulunamadiysa gorunur=False olur; x ve y o zaman kullanilmaz.
"""
from dataclasses import dataclass


@dataclass
class Tespit:
    t: float            # karenin alindigi zaman, saniye (time.monotonic())
    gorunur: bool       # nokta bulundu mu
    x: float = 0.0
    y: float = 0.0

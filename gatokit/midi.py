"""Lector MIDI mínimo, sin dependencias (mapa de tempo, notas, letras/eventos).

Extraído tal cual de tmp/weeps-audio/mapeo.py (parse/at/on), usado para la guía de actuación de Weeps.
"""
from __future__ import annotations
import bisect
from pathlib import Path
import numpy as np


def _vl(b, i):
    n = 0
    while True:
        v = b[i]; i += 1; n = (n << 7) | (v & 127)
        if v < 128:
            return n, i


def leer(ruta):
    b = Path(ruta).read_bytes()
    tpq = int.from_bytes(b[12:14], "big"); i = 14; pistas = {}
    while i < len(b):
        assert b[i:i + 4] == b"MTrk"
        n = int.from_bytes(b[i + 4:i + 8], "big"); tr = b[i + 8:i + 8 + n]; i += 8 + n
        when = 0; j = 0; msgs = []; old = 0; nombre = f"pista{len(pistas)}"
        while j < len(tr):
            dt, j = _vl(tr, j); when += dt
            if tr[j] & 128:
                ev = tr[j]; j += 1
            else:
                ev = old
            if ev == 0xff:
                tp = tr[j]; j += 1; length, j = _vl(tr, j); data = tr[j:j + length]; j += length
                if tp == 3:
                    nombre = data.decode("latin1")
                msgs.append((when, "meta", tp, data))
            elif ev in (0xf0, 0xf7):
                num, j = _vl(tr, j); j += num
            else:
                nn = 1 if ev >> 4 in (12, 13) else 2
                msgs.append((when, ev >> 4, *tr[j:j + nn])); j += nn; old = ev
        pistas[nombre] = msgs
    return Midi(tpq, pistas)


class Midi:
    def __init__(self, tpq, pistas):
        self.tpq, self.pistas = tpq, pistas
        tm = next(iter(pistas.values()))
        self.tempos = sorted((t, int.from_bytes(d, "big")) for t, e, typ, d in tm if e == "meta" and typ == 81) or [(0, 500000)]
        self.ticks = [t for t, _ in self.tempos]
        self.secs = [0.]
        for (ta, va), (tb, _) in zip(self.tempos, self.tempos[1:]):
            self.secs.append(self.secs[-1] + (tb - ta) * va / 1e6 / tpq)

    def segundos(self, tick):
        j = max(0, bisect.bisect_right(self.ticks, tick) - 1)
        return self.secs[j] + (tick - self.ticks[j]) * self.tempos[j][1] / 1e6 / self.tpq

    def notas(self, pista, notas, desde=0, hasta=1e9):
        return np.array([self.segundos(m[0]) for m in self.pistas[pista]
                         if len(m) == 4 and m[1] == 9 and m[2] in notas and m[3] > 0 and desde < self.segundos(m[0]) < hasta])

    def textos(self, pista, tipos=(1, 5)):
        return [(self.segundos(t), d.decode("latin1")) for t, e, i, d in self.pistas[pista] if e == "meta" and i in tipos]

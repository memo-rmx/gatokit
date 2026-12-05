"""Objetos con inercia: deslizar, sacudir, oscilar.

Extraído de: uncle-albert/corto-v03/objetos/objetos.py (el platito vence la fricción con sumas de
pasos suaves; la cucharita y la radio se sacuden con senos amortiguados en cada golpe del audio).
"""
from __future__ import annotations
import math
import numpy as np
from .tiempo import paso


def desplazamiento(t, tramos):
    """Suma de movimientos suaves [(distancia, inicio, fin), ...] en el tiempo t (s o cuadros)."""
    return sum(d * paso(a, b, t) for d, a, b in tramos)


def sacudida(t, golpes, duracion=.52, frecuencia=29., amortiguacion=7.5, amplitud=7.):
    """Ángulo de un objeto que tiembla tras cada golpe [(instante, fuerza)]: sen·exp amortiguado."""
    ang = 0.
    for hit, fuerza in golpes:
        d = t - hit
        if 0 <= d < duracion:
            ang += math.sin(d * frecuencia) * math.exp(-d * amortiguacion) * amplitud * fuerza
    return ang


class Resorte:
    """Resorte amortiguado simple para colas, pendientes, péndulos (integración semi-implícita).

    Úsalo cuadro a cuadro: valor = r.paso(objetivo). Determinista si se recorre desde el inicio.
    """
    def __init__(self, rigidez=120., amortiguacion=12., fps=24, valor=0.):
        self.k, self.c, self.dt = rigidez, amortiguacion, 1 / fps
        self.x, self.v = valor, 0.

    def paso(self, objetivo, subpasos=4):
        h = self.dt / subpasos
        for _ in range(subpasos):
            a = self.k * (objetivo - self.x) - self.c * self.v
            self.v += a * h; self.x += self.v * h
        return self.x

    def curva(self, objetivos):
        return np.array([self.paso(o) for o in objetivos])

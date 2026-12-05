"""Manos, brazos e instrumentos.

Extraído de: weeps/corto-v01/acustica/plano.py (cadena codo→muñeca con mapa inverso iterado,
seis cuerdas que vibran tras cada cruce de la púa con decaimiento), actuacion_george.py
(_hand_changes: cambios de acorde por eventos con levantamiento de dedos).
"""
from __future__ import annotations
import numpy as np
import cv2
from .tiempo import smooth


class Brazo:
    """Rotación de antebrazo alrededor del codo y de la mano alrededor de la muñeca.

    Los pesos `progreso` y `pivote` son rampas suaves sobre la imagen: lo que está cerca del
    hombro queda fijo y la mano recibe todo el giro (la manga sigue pegada al codo).
    """
    def __init__(self, codo, muneca, progreso=(7., 180., .29, 325.), pivote=(366., 165., .36, 547.)):
        self.codo = np.float32(codo); self.muneca = np.float32(muneca)
        self.progreso, self.pivote = progreso, pivote

    def desplazamiento(self, px, py, angulo, angulo_muneca, signo=1.):
        o, d, k, y0 = self.progreso
        prog = smooth((px + (k * (py - y0)) - o) / d)
        o2, d2, k2, y2 = self.pivote
        piv = smooth(((px - o2) + k2 * (py - y2)) / d2)
        E = self.codo
        w = np.float32(angulo * signo) * prog
        co, si = np.cos(w), np.sin(w)
        x0 = px - E[0]; y0_ = py - E[1]
        x1 = E[0] + co * x0 - si * y0_; y1 = E[1] + si * x0 + co * y0_
        v = np.float32(signo * angulo_muneca) * piv
        cv, sv = np.cos(v), np.sin(v)
        mx, my = self.muneca
        wx = x1 - (E[0] + co * (mx - E[0]) - si * (my - E[1]))
        wy = y1 - (E[1] + si * (mx - E[0]) + co * (my - E[1]))
        return x1 + (cv - 1.) * wx - sv * wy - px, y1 + sv * wx + (cv - 1.) * wy - py

    def mapa_inverso(self, x, y, angulo, angulo_muneca, iteraciones=2):
        """Mapa (px, py) para cv2.remap: invierte la rotación por punto fijo (2 iteraciones bastan)."""
        dx, dy = self.desplazamiento(x, y, angulo, angulo_muneca, -1.)
        px = np.float32(x + dx); py = np.float32(y + dy)
        for _ in range(iteraciones):
            dx, dy = self.desplazamiento(px, py, angulo, angulo_muneca, 1.)
            px = np.float32(x - dx); py = np.float32(y - dy)
        return px, py

    def punto(self, p, angulo, angulo_muneca):
        dx, dy = self.desplazamiento(np.float64(p[0]), np.float64(p[1]), angulo, angulo_muneca, 1.)
        return np.float64(p) + [dx, dy]


def cruces(trayectoria, tiempos, cuerdas_x, cuerdas_y):
    """Instantes (subcuadro) y sentido en que una punta cruza cada cuerda.

    trayectoria: array (n, 2) de la punta en `tiempos`; cuerdas_y: (n_cuerdas, len(cuerdas_x)).
    """
    out = []
    for s in cuerdas_y:
        delta = trayectoria[:, 1] - np.interp(trayectoria[:, 0], cuerdas_x, s)
        ids = np.flatnonzero(delta[:-1] * delta[1:] < 0)
        paso = tiempos[1] - tiempos[0]
        hits = [tiempos[i] - paso * delta[i] / (delta[i + 1] - delta[i]) for i in ids]
        sentido = [float(np.sign(delta[i + 1] - delta[i])) for i in ids]
        out.append(list(zip(hits, sentido)))
    return out


def amplitud_cuerda(f, cruces_cuerda, preparacion=1.1, decaimiento=2.1, frecuencia=2.63, fuerte=1.18, suave=.75):
    """Amplitud de una cuerda en el cuadro f: se tensa antes del cruce y vibra amortiguada después."""
    amp = 0.
    for hit, d in cruces_cuerda:
        age = f - hit
        if -preparacion < age < 0:
            amp += d * smooth((age + preparacion) / preparacion) * 1.3
        elif 0 <= age < 7:
            amp += d * np.exp(-age / decaimiento) * np.cos(age * frecuencia) * (fuerte if d > 0 else suave)
    return amp


def vibrar_cuerdas(base, salida, f, cuerdas_x, cuerdas_y, cruces_por_cuerda, origen=328., paso_origen=4, puente=1136., grosor=5, sigma=2.2):
    """Desplaza los píxeles reales de cada cuerda según su amplitud (in situ sobre `salida`)."""
    xi = np.int32(cuerdas_x)
    for i, eje in enumerate(cuerdas_y):
        a = amplitud_cuerda(f, cruces_por_cuerda[i])
        if abs(a) < .045:
            continue
        o = origen + i * paso_origen
        rel = np.clip((cuerdas_x - o) / (puente - o), 0, 1)
        disp = np.float32(a * np.sin(np.pi * rel))
        centro = np.floor(eje).astype(np.int32)
        for off in range(-grosor, grosor + 1):
            y = centro + off
            d = (y - eje).astype(np.float32)
            src = y - disp * np.exp(-.5 * (d / sigma) ** 2)
            at = np.floor(src).astype(np.int32); u = (src - at)[:, None]
            salida[y, xi] = np.uint8(np.rint(base[at, xi] * (1 - u) + base[at + 1, xi] * u))
    return salida


def cambios_de_agarre(n, agarres, eventos, duracion_corta=4.5, duracion_larga=7., umbral=9, levantar=(3.8, 7.5)):
    """Curvas de posición de dedos por cuadro a partir de eventos [(cuadro, 'Am'), ...].

    agarres: {'Am': vector de parámetros}. Devuelve (parametros[n, k], levantamiento[n]).
    """
    F = np.arange(n)
    out = np.tile(agarres[eventos[0][1]], (n, 1)).astype(float); lift = np.zeros(n)
    for (a, p), (b, q) in zip(eventos, eventos[1:]):
        delta = np.float32(agarres[q]) - np.float32(agarres[p])
        dur = duracion_corta if abs(delta[0]) < umbral else duracion_larga
        t = smooth((F - b + dur) / dur)
        out += t[:, None] * delta
        lift += np.sin(np.pi * t) * (levantar[0] if dur < 5 else levantar[1])
    return out, lift

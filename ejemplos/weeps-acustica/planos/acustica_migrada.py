"""La acústica de George reescrita con piezas de gatokit (migración gradual de plano.py).

Lo único propio de esta canción queda aquí: el contorno de la mano, las cuerdas medidas en la
madera y el gesto del rasgueo (motion). Lo genérico viene del kit: mate, brazo, cruces y vibración
de cuerdas, obturador y sombra de contacto.
"""
import json
from pathlib import Path
import numpy as np
import cv2
from gatokit import alfa, luz, manos, tiempo

HERE = Path(__file__).parent / "acustica"
PUNTA = np.float64([629., 720.5])
BRAZO = manos.Brazo(codo=(-30., 345.), muneca=(401., 555.))
CONTORNO = [(-8,202),(16,205),(42,212),(59,224),(71,241),(77,255),(81,267),(117,295),(143,317),(170,342),(185,359),(196,377),
    (202,390),(197,409),(191,423),(181,435),(192,437),(210,449),(238,461),(266,476),(288,491),(317,506),(338,522),(361,535),
    (389,547),(422,558),(451,568),(483,582),(509,595),(534,610),(550,626),(559,640),(572,653),(584,666),(599,677),(606,687),
    (611,696),(609,704),(605,708),(615,713),(629,718),(631,723),(624,724),(604,718),(600,729),(598,742),(591,755),(578,768),
    (567,780),(558,792),(553,806),(543,816),(533,822),(518,825),(504,825),(497,833),(486,839),(471,842),(459,840),(452,844),
    (439,849),(427,844),(415,837),(403,831),(392,819),(376,808),(365,796),(346,779),(331,761),(315,737),(302,721),(283,707),
    (255,694),(223,679),(198,669),(169,657),(139,645),(111,631),(85,619),(56,605),(34,593),(10,580),(-6,569)]
BOCA_DE_LA_GUITARRA = [(468,645),(487,654),(508,662),(523,669),(538,685),(559,700),(581,708),(566,709),(549,705),(528,696),(510,682),(493,672),(477,656)]
PUA = [(595,710),(603,710),(626,719.6),(623,721.)]
CUERDAS_X = np.float32([335,390,500,575,625,700,770,840,935,941])
CUERDAS_Y = np.float32([[695,689,679,672,666,657,649,640,629,628],[733,726,712,703,697,687,677,668,655,654],
    [771,761,744,733,726,715,705,695,683,682],[809,798,777,764,756,744,734,724,710,709],
    [843,833,810,795,787,775,764,752,737,736],[878,867,845,829,820,806,793,781,763,762]])
REGION = np.s_[145:1040, 0:723]


class Acustica:
    def __init__(self):
        a = cv2.imread(str(HERE / "mano.png")); self.base = cv2.imread(str(HERE / "madera.png"))
        alpha = alfa.mate_grabcut(a, CONTORNO, huecos=[BOCA_DE_LA_GUITARRA], seguros=[PUA], region=REGION)
        self.fg = np.dstack((a[REGION].astype(np.float32) * alpha[:, :, None], alpha))
        self.y, self.x = np.indices(alpha.shape, np.float32); self.y += 145
        self.peso_obturador = tiempo.smooth((self.x + .26 * (self.y - 479.) - 46.) / 401.)[:, :, None]
        datos = json.loads((HERE.parent / "george/expresion-y-pulso.json").read_text())
        self.tempo = np.asarray(datos["tempo"]); self.pesos = np.asarray(datos["ataque_acustico_relativo"])
        self.cuerdas_x = np.arange(335, 941, dtype=np.float32)
        self.cuerdas_y = np.float32([np.interp(self.cuerdas_x, CUERDAS_X, s) for s in CUERDAS_Y])
        ts = np.arange(204., 273., .0625)
        self.cruces = manos.cruces(np.asarray([self.punta(t) for t in ts]), ts, CUERDAS_X, CUERDAS_Y)

    def gesto(self, f):
        """El rasgueo de esta canción: ataque en medio del pulso y vuelta corta levantada en la muñeca."""
        q = self.tempo[:, 0]
        fase = np.interp(f, q, np.arange(len(q))); ang = fase * 2 * np.pi
        g = np.interp(f, q, .67 + .17 * self.pesos + .14 * self.tempo[:, 1])
        viaje = np.sin(ang) + .115 * np.sin(2 * ang + .15)
        return .042 + .17 * viaje * (.73 + .39 * g), .045 * np.cos(ang - .18) * g

    def punta(self, f):
        return BRAZO.punto(PUNTA, *self.gesto(f))

    def render(self, f):
        a, m = self.gesto(f)
        px, py = BRAZO.mapa_inverso(self.x, self.y, a, m)
        movido = cv2.remap(self.fg, px, py - 145, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        movido = luz.obturador(movido, (self.punta(f + .105) - self.punta(f - .105)) * .5, self.peso_obturador)
        out = manos.vibrar_cuerdas(self.base, self.base.copy(), f, self.cuerdas_x, self.cuerdas_y, self.cruces)
        apoyo = movido[:, :, 3]
        madera = luz.oscurecer(out[REGION], luz.sombra_proyectada(apoyo))
        out[REGION] = np.uint8(np.clip(movido[:, :, :3] + madera * (1 - apoyo[:, :, None]), 0, 255))
        return out


_ac = None


def cuadro(f, ctx):
    global _ac
    _ac = _ac or Acustica()
    return _ac.render(f)

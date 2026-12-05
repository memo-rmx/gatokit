import json, struct
import numpy as np
import pytest
import gatokit as gk
from gatokit import tiempo, alfa, hojas, letra, midi, inercia, manos, camara, revision


def curve_original(keys, F):  # copia literal de actuacion_george.curve (Weeps)
    keys = np.asarray(keys, float)
    i = np.clip(np.searchsorted(keys[:, 0], F, side='right') - 1, 0, len(keys) - 2)
    a, b = keys[i], keys[i + 1]
    v = np.clip((F - a[:, 0]) / (b[:, 0] - a[:, 0]), 0, 1); t = v * v * (3 - 2 * v)
    return a[:, 1] + (b[:, 1] - a[:, 1]) * t


def test_smooth_y_curva_igual_al_original():
    assert tiempo.smooth(0) == 0 and tiempo.smooth(1) == 1 and tiempo.smooth(.5) == .5
    claves = [(0, .46), (20, .50), (38, .13), (68, .19), (96, .32)]
    F = np.arange(97)
    assert np.allclose(tiempo.curva(claves, F), curve_original(claves, F))


def test_retener_tramos_y_reloj():
    assert tiempo.retener([(0, 'a'), (10, 'b'), (20, 'c')], 15) == 'b'
    tiempo.validar_tramos([("a", 0, 10), ("b", 10, 20)], total=20)
    with pytest.raises(ValueError):
        tiempo.validar_tramos([("a", 0, 10), ("b", 11, 20)])
    # Weeps: el corte 1:41,333–2:17,417 son las muestras [4.468.800, 6.060.075)
    r = tiempo.Reloj(tasa_audio=44100)
    assert r.muestras(101 + 1 / 3, 137.4166667)[0] == 4468800
    assert abs(r.muestras(101 + 1 / 3, 137.4166667)[1] - 6060075) <= 1
    assert tiempo.a_dos(7) == 6 and tiempo.a_dos(8) == 8


def test_over_recorta_y_mezcla():
    dst = np.zeros((10, 10, 3), np.uint8)
    rgba = np.zeros((4, 4, 4), np.uint8); rgba[..., :3] = 200; rgba[..., 3] = 255; rgba[0, 0, 3] = 0
    alfa.over(dst, rgba, -2, 8)
    assert dst[8, 0, 0] == 200 and dst[9, 1, 0] == 200 and dst[0, 0, 0] == 0
    medio = rgba.copy(); medio[..., 3] = 128
    d2 = np.full((4, 4, 3), 100, np.uint8); alfa.over(d2, medio, 0, 0)
    assert abs(int(d2[1, 1, 0]) - 150) <= 1


def test_quitar_clave_magenta():
    placa = np.zeros((60, 60, 3), np.uint8); placa[:] = (230, 20, 220)
    placa[20:40, 25:35] = (30, 160, 40)
    rgba = alfa.quitar_clave(placa)
    assert rgba.shape[:2] == (20, 10) and rgba[..., 3].min() > 200


def test_hoja_cortar_guardar_leer(tmp_path):
    hoja = np.zeros((200, 300, 4), np.uint8)
    for i in range(6):
        r, c = divmod(i, 3); hoja[r * 100 + 30:r * 100 + 60, c * 100 + 30:c * 100 + 60] = (i * 40, 10, 10, 255)
    celdas = hojas.cortar_hoja(hoja, 3, 2)
    assert len(celdas) == 6 and celdas[4][0] == (100, 100, 200, 200)
    reg = hojas.guardar_hoja(tmp_path / "chico", "pose", celdas, prompt="un gatito marioneta", ancla=[50, 50], nombre_ancla="estrella")
    assert (tmp_path / "chico/direccion-imagegen.txt").read_text() == "un gatito marioneta"
    h = hojas.Hoja(tmp_path / "chico")
    assert len(h) == 6 and h.pose(4)[45, 45, 0] == 160 and len(reg["poses"][0]["sha256"]) == 64


def test_capa_tinta(tmp_path):
    from PIL import Image
    (tmp_path / "celdas").mkdir()
    Image.fromarray(np.full((10, 20, 4), 255, np.uint8)).save(tmp_path / "celdas/a.png")
    exp = letra.exposiciones_desde_frases([(4, 9, "celdas/a.png", [5, 5, 20, 10])], 20, None)
    (tmp_path / "e.json").write_text(json.dumps({"size": [40, 30], "fps": 24, "drawing_fps": 12, "exposures": exp}))
    capa = letra.CapaTinta(tmp_path / "e.json")
    assert capa.rgba(3)[..., 3].max() == 0 and capa.rgba(4)[6, 6, 3] == 255 and capa.rgba(8)[..., 3].max() == 0
    exp[1]["start"] = 5
    (tmp_path / "e2.json").write_text(json.dumps({"size": [40, 30], "exposures": exp}))
    with pytest.raises(ValueError):
        letra.CapaTinta(tmp_path / "e2.json")


def test_midi_minimo(tmp_path):
    def vl(n):
        out = [n & 127]; n >>= 7
        while n:
            out.insert(0, (n & 127) | 128); n >>= 7
        return bytes(out)
    pista0 = vl(0) + b"\xff\x51\x03" + (500000).to_bytes(3, "big") + vl(0) + b"\xff\x2f\x00"
    pista1 = vl(0) + b"\xff\x03\x0aPART DRUMS" + vl(480) + b"\x99\x60\x64" + vl(480) + b"\x89\x60\x00" + vl(0) + b"\xff\x2f\x00"
    data = b"MThd" + struct.pack(">IHHH", 6, 1, 2, 480)
    for p in (pista0, pista1):
        data += b"MTrk" + struct.pack(">I", len(p)) + p
    (tmp_path / "x.mid").write_bytes(data)
    m = midi.leer(tmp_path / "x.mid")
    assert abs(m.segundos(480) - .5) < 1e-9 and list(m.notas("PART DRUMS", [96])) == [.5]


def test_inercia_y_manos():
    assert inercia.sacudida(10, [(0, 1)]) == 0 and inercia.sacudida(.05, [(0, 1)]) != 0
    r = inercia.Resorte(); v = r.curva([1.0] * 200)
    assert abs(v[-1] - 1) < 1e-3
    b = manos.Brazo((-30., 345.), (401., 555.))
    p = b.punto((629., 720.5), 0., 0.)
    assert np.allclose(p, (629., 720.5))
    par, lift = manos.cambios_de_agarre(60, {"C": (0, 0), "D": (-39, 4)}, [(0, "C"), (30, "D")])
    assert par[0, 0] == 0 and abs(par[-1, 0] + 39) < 1e-6 and lift.max() > 0


def test_camara_y_bordes():
    im = np.random.default_rng(0).integers(0, 255, (1672, 941, 3), np.uint8)
    assert camara.recortar(im, 35, 99, 901).shape == (1920, 1080, 3)
    assert camara.sale_de_la_imagen((-10, 0, 900), im.shape) and not camara.sale_de_la_imagen((10, 10, 900), im.shape)
    c = camara.Camara([(0, 35, 99, 901), (100, 61, 176, 838)])
    assert np.allclose(c.caja(0), (35, 99, 901)) and np.allclose(c.caja(100), (61, 176, 838))
    estirada = np.random.default_rng(1).integers(0, 255, (100, 60, 3), np.uint8)
    estirada[-10:] = estirada[-11]
    b = revision.bordes_estirados(estirada)
    assert b["abajo"] and not b["arriba"]

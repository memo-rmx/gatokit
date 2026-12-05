import json, subprocess
import numpy as np
import pytest
import gatokit as gk
from gatokit.render import codificar, contar_cuadros
from gatokit.montaje import montar
from gatokit.parche import parchar
from gatokit.revision import leer_cuadros, psnr, revisar
from conftest import cuadros_sinteticos, W, H


def _cancion(tmp_path):
    for d in ("planos", "ideas", "ensayos", "audio"):
        (tmp_path / d).mkdir()
    (tmp_path / "planos" / "libre.py").write_text("import numpy as np\ndef cuadro(f, ctx):\n    im = np.zeros((ctx.alto, ctx.ancho, 3), np.uint8)\n    im[:, :ctx.local(f) * 4] = 255\n    return im\n")
    (tmp_path / "ideas" / "banda.py").write_text("def aplicar(imagen, f, ctx, y=10):\n    imagen[y:y+20] = (0, 0, 255)\n")
    codificar(cuadros_sinteticos(24), tmp_path / "ensayos" / "ensayo.mp4", W, H)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:a", "aac", str(tmp_path / "audio/mezcla.m4a")], check=True)
    (tmp_path / "proyecto.toml").write_text(f"""
[proyecto]
nombre = "prueba"
ancho = {W}
alto = {H}
[audio]
mezcla = "audio/mezcla.m4a"
[[planos]]
nombre = "libre"
inicio = 100
fin = 124
script = "planos/libre.py"
[[planos]]
nombre = "capas"
inicio = 124
fin = 148
capas = [{{ efecto = "fondo", color = [10, 60, 10] }}, {{ efecto = "banda", y = 50 }}, {{ efecto = "texto", texto = "hola", x = 10, y = 200, escala = 1 }}]
[[planos]]
nombre = "ensayo"
inicio = 148
fin = 172
video = "ensayos/ensayo.mp4"
""")
    return gk.cargar_proyecto(tmp_path)


def test_montaje_mixto_con_audio_y_cache(tmp_path):
    pr = _cancion(tmp_path)
    out = montar(pr)
    assert contar_cuadros(out, decodificar=True) == 72
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(out)]))
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}
    cuadros = [im for _, im in leer_cuadros(out)]
    assert cuadros[30][60, 5, 2] > 200 and cuadros[30][60, 5, 0] < 60
    assert cuadros[5][:, :15].mean() > 200 and cuadros[5][:, 30:].mean() < 20
    m1 = (pr.trabajo / "planos/libre.mp4").stat().st_mtime_ns
    montar(pr)
    assert (pr.trabajo / "planos/libre.mp4").stat().st_mtime_ns == m1
    p = tmp_path / "planos/libre.py"; p.write_text(p.read_text().replace("255", "254"))
    montar(pr)
    assert (pr.trabajo / "planos/libre.mp4").stat().st_mtime_ns != m1


def test_gancho_crudo_numpy(tmp_path):
    pr = _cancion(tmp_path)
    out = montar(pr, salida=tmp_path / "inv.mp4", forzar=True, ganchos=[lambda img, f, ctx: 255 - img])
    c = [im for _, im in leer_cuadros(out)]
    assert c[5][:, 30:].mean() > 230


@pytest.mark.parametrize("preset_base", ["fast", "ultrafast"])
def test_parche_fuera_identico(tmp_path, preset_base):
    base = tmp_path / "base.mp4"
    codificar(cuadros_sinteticos(96), base, W, H, preset=preset_base, gop=24)
    rep = parchar(base, tmp_path / "p.mp4", 30, 40, lambda f, im: 255 - im, encoder=dict(preset="fast", gop=24))
    assert rep["fuera_del_tramo_identico"] and rep["cuadros_totales"] == 96 and rep["recodificado"] == [24, 48]
    assert rep["avcc_fusionado"] == (preset_base != "fast")
    a = dict(leer_cuadros(base)); b = dict(leer_cuadros(tmp_path / "p.mp4"))
    assert psnr(a[35], b[35]) < 15 and psnr(a[26], b[26]) > 35 and np.array_equal(a[60], b[60])
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(tmp_path / "p.mp4"), "-f", "null", "-"], check=True)
    with pytest.raises(ValueError):
        parchar(base, base, 30, 40, lambda f, im: im)


def test_revision(tmp_path):
    v = tmp_path / "v.mp4"; codificar(cuadros_sinteticos(48), v, W, H)
    rep = revisar(v, tmp_path / "rev", cortes=[24])
    assert (tmp_path / "rev/telefono-360x640.mp4").is_file() and (tmp_path / "rev/contactos.jpg").is_file()
    assert (tmp_path / "rev/corte-00024.jpg").is_file() and "23" in rep["bordes"]

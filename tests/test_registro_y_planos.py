import textwrap, warnings
import numpy as np
import gatokit as gk
from gatokit import registro
from gatokit.plano import PlanoLibre, contexto


def test_idea_suelta_queda_disponible(tmp_path, proyecto_chico):
    (tmp_path / "ideas").mkdir()
    (tmp_path / "ideas" / "rojo_total.py").write_text("def aplicar(imagen, f, ctx, valor=200):\n    imagen[..., 2] = valor\n    return imagen\n")
    (tmp_path / "ideas" / "con_decorador.py").write_text("from gatokit import efecto\n@efecto('azul')\ndef _a(im, f, ctx):\n    im[..., 0] = 99\n")
    pr = proyecto_chico()
    registro.cargar_cancion(pr)
    assert "rojo_total" in registro.efectos() and "azul" in registro.efectos()
    assert registro.origen("efecto", "rojo_total").endswith("/ideas")


def test_la_cancion_gana_sobre_el_kit(tmp_path, proyecto_chico):
    (tmp_path / "efectos").mkdir()
    (tmp_path / "efectos" / "grano.py").write_text("def aplicar(imagen, f, ctx, **k):\n    imagen[:] = 7\n")
    pr = proyecto_chico()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        registro.cargar_cancion(pr)
    im = np.zeros((4, 4, 3), np.uint8); registro.obtener_efecto("grano")(im, 0, None)
    assert im.max() == 7


def test_formas_de_plano_libre(tmp_path, proyecto_chico):
    pr = proyecto_chico()
    variantes = {
        "a.py": "import numpy as np\ndef image_at(f):\n    return np.full((384, 216, 3), f, np.uint8)\n",
        "b.py": "import numpy as np\ndef render(f):\n    return np.full((100, 50, 3), f, np.float32)\n",
        "c.py": "import numpy as np\nclass Toma:\n    def __init__(self, tono=9):\n        self.t = tono\n    def render(self, f):\n        return np.full((384, 216, 3), self.t, np.uint8)\n",
        "d.py": "import numpy as np\ndef cuadro(f, ctx):\n    return np.full((ctx.alto, ctx.ancho, 4), ctx.local(f), np.uint8)\n",
    }
    for nombre, cuerpo in variantes.items():
        (tmp_path / nombre).write_text(cuerpo)
    pl = [PlanoLibre("a", 5, 8, tmp_path / "a.py"), PlanoLibre("b", 5, 8, tmp_path / "b.py"),
          PlanoLibre("c", 5, 8, tmp_path / "c.py", objeto="Toma", args={"tono": 3}), PlanoLibre("d", 5, 8, tmp_path / "d.py")]
    out = []
    for p in pl:
        ctx = contexto(p, pr); p.preparar(ctx); out.append(p.cuadro(6, ctx))
    assert all(o.shape == (384, 216, 3) and o.dtype == np.uint8 for o in out)
    assert out[0][0, 0, 0] == 6 and out[2][0, 0, 0] == 3 and out[3][0, 0, 0] == 1

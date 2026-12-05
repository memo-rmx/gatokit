from pathlib import Path
import pytest
from gatokit import cli, imagen

import os
ORIGINAL_MONTAR = Path(os.environ.get("GATOBEATLES_SRC", "/no/existe")) / "output/while-my-guitar-gently-weeps/corto-v01"


def test_nuevo_corto(tmp_path):
    c = cli.nuevo_corto("strawberry", tmp_path)
    for p in ("README.md", "Direccion.md", "proyecto.toml", "planos", "ideas", "efectos", "hojas", "final"):
        assert (c / p).exists(), p
    assert 'nombre = "strawberry"' in (c / "proyecto.toml").read_text()
    with pytest.raises(SystemExit):
        cli.nuevo_corto("strawberry", tmp_path)


def test_promover_no_borra_el_original(tmp_path, monkeypatch):
    kit = tmp_path / "kit"; (kit / "contrib").mkdir(parents=True)
    monkeypatch.setattr(cli, "KIT", kit)
    idea = tmp_path / "cancion" / "ideas" / "estela.py"; idea.parent.mkdir(parents=True)
    idea.write_text("def aplicar(im, f, ctx):\n    return im\n")
    d = cli.promover(idea)
    assert idea.exists() and d.exists() and "Promovido al kit" in d.read_text()
    with pytest.raises(SystemExit):
        cli.promover(idea)
    cli.promover(idea, forzar=True)
    assert any(p.name.startswith("estela.anterior") for p in (kit / "contrib").iterdir())


@pytest.mark.skipif(not ORIGINAL_MONTAR.exists(), reason="sin copia de las fuentes")
def test_adoptar_weeps():
    t = cli.adoptar(ORIGINAL_MONTAR)
    assert t.count("[[planos]]") == 9 and 'nombre = "acustica"' in t and "inicio = 216" in t


def test_imagen_sin_clave(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    r = imagen.generar("gato", tmp_path / "x.png", dry_run=True)
    assert r["llamadas_api"] == 0 and r["clave_leida"] is False and "gato" not in str(r)
    with pytest.raises(imagen.ErrorImagen):
        imagen.clave()
    env = tmp_path / ".env.local"; env.write_text("OTRA=1\nOPENAI_API_KEY='abc'\n")
    assert imagen.clave(env) == "abc"
    assert "sk-" not in Path(imagen.__file__).read_text()

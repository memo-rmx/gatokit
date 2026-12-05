"""v03 'acústica cerrada': el plano original intacto + la ventana fija registrada del kit."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent / "acustica"))
from plano import Acustica          # código original, sin cambios
from gatokit import camara

_ac = None


def cuadro(f, ctx):
    global _ac
    _ac = _ac or Acustica()
    # El antebrazo entra desde fuera de cuadro: ventana 720×1280 de la ilustración 941×1672.
    return camara.ventana_fija(_ac.render(f), 212, 1492, 215, 935, (ctx.ancho, ctx.alto))

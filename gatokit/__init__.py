"""gatokit · caja de herramientas común para los cortos de GatoBeatles.

Todo es opcional. Un plano puede usar una sola función del kit, todas, o ninguna.
Valores por defecto: 1080×1920, 24 fps, h264 (los mismos de los cortos aprobados).
"""
__version__ = "0.1.0"
ANCHO, ALTO, FPS = 1080, 1920, 24

from . import tiempo, alfa, camara, luz, hojas, boca, ojos, manos, inercia, letra, audio, midi  # noqa: E402,F401
from . import registro, plano, render, montaje, parche, revision, imagen, herramientas  # noqa: E402,F401
from .config import Proyecto, cargar_proyecto  # noqa: E402,F401
from .registro import efecto, idea, efectos, ideas  # noqa: E402,F401
from .plano import Plano, PlanoLibre, PlanoCapas, PlanoVideo, Contexto  # noqa: E402,F401
from .tiempo import smooth, ease, paso, curva, retener, Reloj, Tramo  # noqa: E402,F401

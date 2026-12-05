"""La versión migrada al kit de la acústica de Weeps produce los mismos píxeles que el plano.py original."""
from pathlib import Path
import numpy as np
import pytest
import gatokit as gk
from gatokit.plano import PlanoLibre, contexto

E = Path(__file__).resolve().parents[1] / "ejemplos" / "weeps-acustica"


@pytest.mark.skipif(not (E / "planos/acustica/mano.png").exists(), reason="sin assets de Weeps")
def test_migrada_bit_a_bit():
    pr = gk.cargar_proyecto(E)
    o = PlanoLibre("o", 216, 263, E / "planos/acustica/plano.py", objeto="Acustica", funcion="render")
    m = PlanoLibre("m", 216, 263, E / "planos/acustica_migrada.py")
    co, cm = contexto(o, pr), contexto(m, pr); o.preparar(co); m.preparar(cm)
    for f in (216, 230, 240, 262):
        assert np.array_equal(o.cuadro(f, co), m.cuadro(f, cm)), f

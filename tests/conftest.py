import numpy as np
import pytest
import gatokit as gk

W, H = 216, 384


@pytest.fixture
def proyecto_chico(tmp_path):
    def hacer(**extra):
        return gk.cargar_proyecto(tmp_path, proyecto={"ancho": W, "alto": H}, **extra)
    return hacer


def cuadros_sinteticos(n, w=W, h=H):
    for f in range(n):
        im = np.zeros((h, w, 3), np.uint8); im[:] = (f * 3 % 255, 80, 120)
        x = (f * 2) % (w - 30); im[100:150, x:x + 30] = 255
        yield im

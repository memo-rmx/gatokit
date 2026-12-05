"""Hojas de poses (exposure sheets) generadas por imagen: corte en celdas, anclas y registro.

Extraído de: im-the-greatest/espejo-v02/chico (hoja 3×2 + registro.json con ancla 'estrella del pecho'
y direccion-imagegen.txt), real-love-placas/registro.py (huellas sha256 y prompt junto a cada placa).
Formato de `registro.json` compatible con el de El espejo (source, anchor, poses[path, source_*]).
"""
from __future__ import annotations
import hashlib, json
from datetime import datetime
from pathlib import Path
import numpy as np


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cortar_hoja(rgba, columnas, filas, margen=0):
    """Corta una hoja en celdas iguales (izquierda→derecha, arriba→abajo). Devuelve [(caja, celda)]."""
    H, W = rgba.shape[:2]
    cw, ch = W // columnas, H // filas
    out = []
    for r in range(filas):
        for c in range(columnas):
            x0, y0 = c * cw + margen, r * ch + margen
            x1, y1 = (c + 1) * cw - margen, (r + 1) * ch - margen
            out.append(((x0, y0, x1, y1), rgba[y0:y1, x0:x1].copy()))
    return out


def recortar_al_alfa(rgba, umbral=0):
    ys, xs = np.nonzero(rgba[..., 3] > umbral)
    if len(xs) == 0:
        return (0, 0, 0, 0), rgba[:0, :0]
    caja = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return caja, rgba[caja[1]:caja[3], caja[0]:caja[2]]


def alinear_por_ancla(celdas, anclas, ancla_comun):
    """Devuelve offsets (x, y) para que cada ancla de celda caiga en `ancla_comun` (estrella del chaleco)."""
    return [(ancla_comun[0] - a[0], ancla_comun[1] - a[1]) for a in anclas]


def guardar_hoja(carpeta, nombre, celdas, prompt=None, herramienta="API de imágenes", fuente=None,
                 ancla=None, nombre_ancla=None, extra=None):
    """Guarda celdas PNG + prompt + registro.json con huellas. Nunca borra nada existente."""
    from PIL import Image
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    poses = []
    for i, (caja, celda) in enumerate(celdas, 1):
        p = carpeta / f"{i:02d}-{nombre}.png"
        Image.fromarray(celda, "RGBA" if celda.shape[2] == 4 else "RGB").save(p)
        poses.append({"path": p.name, "caja_en_hoja": list(map(int, caja)), "sha256": sha256(p)})
    if prompt is not None:
        (carpeta / "direccion-imagegen.txt").write_text(prompt, encoding="utf-8")
    reg = {"source": fuente, "tool": herramienta, "fecha": datetime.now().isoformat(timespec="seconds"),
           "anchor_name": nombre_ancla, "anchor": ancla, "prompt": "direccion-imagegen.txt" if prompt else None,
           "poses": poses}
    if extra:
        reg.update(extra)
    (carpeta / "registro.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    return reg


def leer_registro(carpeta):
    """Lee registro.json (formato El espejo o gatokit) y devuelve (registro, [rutas de poses])."""
    carpeta = Path(carpeta)
    reg = json.loads((carpeta / "registro.json").read_text(encoding="utf-8-sig"))
    return reg, [carpeta / p["path"] for p in reg.get("poses", [])]


class Hoja:
    """Poses cargadas en memoria (RGBA uint8) con su ancla. `pose(i)` devuelve la celda i."""
    def __init__(self, carpeta):
        from PIL import Image
        self.registro, rutas = leer_registro(carpeta)
        self.poses = [np.asarray(Image.open(r).convert("RGBA")) for r in rutas]

    def __len__(self): return len(self.poses)
    def pose(self, i): return self.poses[int(i) % len(self.poses)]

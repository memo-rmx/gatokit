"""Revisión a tamaño de teléfono, hojas de contactos y comparaciones.

Extraído de: uncle-albert/corto-v03/telefono/verificar.py (contactos 90×160 con número de cuadro,
detalle de la cara, plano bloqueado que no debe moverse), corto-v04/comprobar_reproduccion.py
(framemd5 y audio idénticos), weeps/montar.py (copias 'telefono') y la guía 'Revisar el gesto que verá el público'.
"""
from __future__ import annotations
import json
import subprocess
from pathlib import Path
import numpy as np
import cv2


def copia_telefono(video, salida, ancho=360, alto=640, audio=True, desde=None, duracion=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
    if desde is not None:
        cmd += ["-ss", f"{desde}"]
    cmd += ["-i", str(video)]
    if duracion is not None:
        cmd += ["-t", f"{duracion}"]
    cmd += ["-vf", f"scale={ancho}:{alto}:flags=lanczos", "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-pix_fmt", "yuv420p"]
    cmd += (["-c:a", "aac", "-b:a", "192k"] if audio else ["-an"]) + ["-movflags", "+faststart", str(salida)]
    subprocess.run(cmd, check=True)
    return Path(salida)


def leer_cuadros(video, desde=0, hasta=None):
    cap = cv2.VideoCapture(str(video)); cap.set(cv2.CAP_PROP_POS_FRAMES, desde)
    f = desde
    while hasta is None or f < hasta:
        ok, img = cap.read()
        if not ok:
            break
        yield f, img; f += 1


def hoja_contactos(video, salida, desde=0, hasta=None, cada=1, columnas=14, tam=(90, 160), recorte=None):
    """Mosaico de cuadros con su número (como todos-definitivo.jpg). recorte=(x0,y0,x1,y1) para detalle de cara/manos."""
    filas, fila = [], []
    for f, img in leer_cuadros(video, desde, hasta):
        if (f - desde) % cada:
            continue
        if recorte:
            x0, y0, x1, y1 = recorte; img = img[y0:y1, x0:x1]
        pic = cv2.resize(img, tam, interpolation=cv2.INTER_AREA)
        cv2.putText(pic, str(f), (3, tam[1] - 6), 0, .4, (255, 255, 255), 1, cv2.LINE_AA)
        fila.append(pic)
        if len(fila) == columnas:
            filas.append(np.hstack(fila)); fila = []
    if fila:
        fila += [np.zeros_like(fila[0])] * (columnas - len(fila)); filas.append(np.hstack(fila))
    cv2.imwrite(str(salida), np.vstack(filas))
    return Path(salida)


def psnr(a, b):
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return float("inf") if mse == 0 else float(10 * np.log10(255 ** 2 / mse))


def bordes_estirados(img, filas=6, tolerancia=0.5):
    """Detecta si los bordes repiten la última fila/columna (la cámara salió de la ilustración)."""
    out = {}
    for lado, tira in (("arriba", img[:filas]), ("abajo", img[-filas:]), ("izquierda", img[:, :filas].transpose(1, 0, 2)),
                       ("derecha", img[:, -filas:].transpose(1, 0, 2))):
        d = np.abs(np.diff(tira.astype(np.int16), axis=0)).mean()
        textura = float(tira[0].astype(np.float32).std(axis=0).mean())  # variación a lo largo del borde
        out[lado] = bool(d < tolerancia and textura > 2)
    return out


def quieto(video, desde, hasta, region):
    """Máxima diferencia media frente al primer cuadro dentro de `region` (un apoyo que no debe moverse)."""
    x0, y0, x1, y1 = region; primero = None; peor = 0.
    for f, img in leer_cuadros(video, desde, hasta):
        r = img[y0:y1, x0:x1]
        if primero is None:
            primero = r.copy()
        peor = max(peor, float(np.mean(cv2.absdiff(r, primero))))
    return peor


def info(video):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames:format=duration",
                                   "-of", "json", str(video)])
    return json.loads(out)


def revisar(video, carpeta, cortes=(), fps=24, telefono=True):
    """Copia de teléfono, contactos completos y alrededor de cada corte, bordes y un informe JSON."""
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    rep = {"video": Path(video).name, "info": info(video), "cortes": list(cortes), "bordes": {}}
    if telefono:
        rep["telefono"] = str(copia_telefono(video, carpeta / "telefono-360x640.mp4").name)
    rep["contactos"] = str(hoja_contactos(video, carpeta / "contactos.jpg", cada=max(1, fps // 4)).name)
    for c in cortes:
        hoja_contactos(video, carpeta / f"corte-{c:05d}.jpg", max(0, c - 4), c + 4, columnas=8, tam=(180, 320))
        for f, img in leer_cuadros(video, max(0, c - 1), c + 1):
            rep["bordes"][str(f)] = bordes_estirados(img)
    (carpeta / "revision.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return rep

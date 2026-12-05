"""Parche quirúrgico de un tramo sin recodificar el resto del corto.

Extraído de: uncle-albert/corto-v04/ensamblar.py (ruta `light`, la que produjo el final aprobado):
se recodifica sólo el tramo con los mismos ajustes, se copian intactos los paquetes de video de fuera
y todos los paquetes de audio, y se verifica por framemd5 que fuera del tramo nada cambió.
Si los parámetros del encoder no coinciden, se fusionan los SPS/PPS en el avcC (sps-id=1), como en v04.

Requisito del formato: el tramo se amplía a los límites de GOP (cuadros clave) del video base.
"""
from __future__ import annotations
import hashlib
import subprocess
from fractions import Fraction
from pathlib import Path
import numpy as np
from .render import comando_x264


def cuadros_clave(ruta):
    import av
    with av.open(str(ruta)) as c:
        v = c.streams.video[0]
        orden = sorted(((p.pts, p.is_keyframe) for p in c.demux(v) if p.pts is not None))
        tb = v.time_base; rate = v.average_rate or Fraction(24)
    p0 = orden[0][0]
    idx = lambda p: int(round(float((p - p0) * tb * rate)))
    return [idx(p) for p, k in orden if k], len(orden), tb, rate


def hashes(ruta):
    out = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-i", str(ruta), "-map", "0:v", "-fps_mode", "passthrough",
                                   "-pix_fmt", "yuv420p", "-f", "framemd5", "-"])
    return [l.split(",")[-1].strip() for l in out.decode().splitlines() if l and not l.startswith("#")]


def _paquetes_audio(ruta):
    import av
    with av.open(str(ruta)) as c:
        if not c.streams.audio:
            return []
        return [(q.pts, q.dts, hashlib.md5(bytes(q)).digest()) for q in c.demux(c.streams.audio[0]) if q.pts is not None]


def _avcc(blob):
    i = 6
    def lee(n):
        nonlocal i
        out = []
        for _ in range(n):
            s = int.from_bytes(blob[i:i + 2], "big"); i += 2; out.append(blob[i:i + s]); i += s
        return out
    sps = lee(blob[5] & 31); n = blob[i]; i += 1
    return sps, lee(n), blob[i:]


def _fusionar_avcc(a, b):
    s0, p0, cola = _avcc(a); s1, p1, _ = _avcc(b)
    u = lambda xs: b"".join(len(x).to_bytes(2, "big") + x for x in xs)
    return a[:5] + bytes([224 + len(s0 + s1)]) + u(s0 + s1) + bytes([len(p0 + p1)]) + u(p0 + p1) + cola


def parchar(base, salida, desde, hasta, cuadro, ancho=None, alto=None, fps=24, encoder=None, trabajo=None):
    """Reemplaza los cuadros [desde, hasta) de `base`.

    cuadro(f, imagen_bgr_original) -> imagen_bgr nueva (o None para dejarla). Escribe `salida` (nunca pisa `base`).
    Devuelve un informe con el tramo real recodificado y las verificaciones.
    """
    import av
    import cv2
    base, salida = Path(base), Path(salida)
    if base.resolve() == salida.resolve():
        raise ValueError("La salida debe ser un archivo nuevo; el original no se toca")
    claves, total, tb, rate = cuadros_clave(base)
    k0 = max(k for k in claves if k <= desde)
    k1 = min([k for k in claves if k >= hasta] + [total])
    trabajo = Path(trabajo or salida.parent / f".parche-{salida.stem}"); trabajo.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(base)); cap.set(cv2.CAP_PROP_POS_FRAMES, k0)
    ok, img = cap.read()
    H, W = img.shape[:2]; cap.set(cv2.CAP_PROP_POS_FRAMES, k0)
    tramo = trabajo / "tramo.mp4"
    enc = dict(encoder or {})
    def gen():
        for f in range(k0, k1):
            ok, im = cap.read()
            if not ok:
                raise RuntimeError(f"No se pudo leer el cuadro {f}")
            if desde <= f < hasta:
                r = cuadro(f, im.copy())
                im = im if r is None else r
            yield im
    p = subprocess.Popen(comando_x264(tramo, W, H, fps, **enc), stdin=subprocess.PIPE)
    for im in gen():
        p.stdin.write(np.ascontiguousarray(im).tobytes())
    p.stdin.close(); assert p.wait() == 0
    fusion = False
    with av.open(str(base)) as b, av.open(str(tramo)) as t:
        if b.streams.video[0].codec_context.extradata != t.streams.video[0].codec_context.extradata:
            fusion = True
    if fusion:  # mismos ajustes, pero ids distintos de SPS/PPS para que convivan en el avcC
        # Sin cuadros B: así el retardo de decodificación del parche se ajusta al del corto base.
        x = (enc.get("x264_params") + ":" if enc.get("x264_params") else "") + "sps-id=1:bframes=0"
        enc2 = dict(enc, x264_params=x)
        cap.set(cv2.CAP_PROP_POS_FRAMES, k0)
        p = subprocess.Popen(comando_x264(tramo, W, H, fps, **enc2), stdin=subprocess.PIPE)
        for im in gen():
            p.stdin.write(np.ascontiguousarray(im).tobytes())
        p.stdin.close(); assert p.wait() == 0
    with av.open(str(base)) as b, av.open(str(tramo)) as t, \
            av.open(str(salida), "w", options={"movflags": "+faststart"}) as out:
        bv = b.streams.video[0]; tv = t.streams.video[0]
        v = out.add_stream_from_template(bv)
        if fusion:
            v.codec_context.extradata = _fusionar_avcc(bv.codec_context.extradata, tv.codec_context.extradata)
        auds = {}
        for a in b.streams.audio:
            auds[a.index] = out.add_stream_from_template(a)
        p0 = None; datos = []
        cuadro_pts = lambda pts: int(round(float((pts - p0) * bv.time_base * rate)))
        paquetes = [q for q in b.demux() if q.dts is not None]
        p0 = min(q.pts for q in paquetes if q.stream.type == "video")
        for q in paquetes:
            if q.stream.type == "video":
                f = cuadro_pts(q.pts)
                if k0 <= f < k1:
                    continue
                q.stream = v
            elif q.stream.index in auds:
                q.stream = auds[q.stream.index]
            else:
                continue
            datos.append((float(q.dts * q.time_base), 0 if q.stream is v else 1, q))
        inicio_t = Fraction(k0) / rate
        retardo_base = next((q.pts - q.dts for q in paquetes if q.stream is v), 0)
        for q in t.demux(tv):
            if q.dts is None:
                continue
            esc = tv.time_base / bv.time_base
            off = int(round(inicio_t / bv.time_base)) + p0
            q.pts = int(round(q.pts * esc)) + off; q.dts = int(round(q.dts * esc)) + off
            if fusion:
                q.dts = q.pts - retardo_base
            q.duration = int(round((q.duration or 0) * esc)); q.time_base = bv.time_base; q.stream = v
            datos.append((float(q.dts * bv.time_base), 0, q))
        ultimo = None
        for _, __, q in sorted(datos, key=lambda z: z[:2]):
            if q.stream is v:
                if ultimo is not None and q.dts <= ultimo:
                    raise RuntimeError("Marcas de tiempo no monótonas al unir el parche: usa los mismos ajustes de encoder que el corto base")
                ultimo = q.dts
            out.mux(q)
    antes, despues = hashes(base), hashes(salida)
    fuera_ok = len(antes) == len(despues) and antes[:k0] == despues[:k0] and antes[k1:] == despues[k1:]
    audio_ok = _paquetes_audio(base) == _paquetes_audio(salida)
    cambiados = [i for i in range(k0, k1) if i < len(despues) and antes[i] != despues[i]]
    return {"base": base.name, "salida": salida.name, "pedido": [desde, hasta], "recodificado": [k0, k1],
            "cuadros_totales": len(despues), "fuera_del_tramo_identico": fuera_ok, "audio_identico": audio_ok,
            "avcc_fusionado": fusion, "cuadros_que_cambiaron": len(cambiados)}

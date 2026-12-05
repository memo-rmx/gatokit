"""Generación de hojas y placas con la API de imágenes de OpenAI.

Extraído de: your-mother-should-know/full-frame-v01/image26_native.py (una sola petición, sin
reintentos ni cambios de modelo, --dry-run sin credenciales, salida exclusiva 'xb', metadatos sin
la clave) y real-love-placas/registro.py (prompt y huellas junto a la imagen).

La clave se lee SOLO de la variable de entorno OPENAI_API_KEY (o, si lo pides explícitamente,
de la línea OPENAI_API_KEY de un archivo .env que indiques). Nunca se escribe ni se imprime.
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

MODELO = "gpt-image-2.6-sunburst"  # el que usan los cortos; cámbialo en proyecto.toml [imagen] modelo


class ErrorImagen(Exception):
    pass


def clave(archivo_env=None):
    k = os.environ.get("OPENAI_API_KEY")
    if not k and archivo_env:
        for linea in Path(archivo_env).read_text(encoding="utf-8-sig").splitlines():
            n, sep, v = linea.strip().removeprefix("export ").partition("=")
            if sep and n.strip() == "OPENAI_API_KEY":
                k = v.strip().strip("'\"")
    if not k:
        raise ErrorImagen("Falta OPENAI_API_KEY en el entorno")
    return k


def generar(prompt, salida, referencias=(), modelo=MODELO, tamano="1536x1024", calidad="high", fondo="transparent",
            dry_run=False, archivo_env=None, extra=None):
    """Una petición. Con referencias usa images.edit; sin ellas images.generate. Guarda <salida>.json."""
    salida = Path(salida)
    pedido = {"modelo": modelo, "tamano": tamano, "calidad": calidad, "fondo": fondo,
              "referencias": [str(r) for r in referencias], "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}
    if dry_run:
        return {"estado": "dry_run", "llamadas_api": 0, "clave_leida": False, "pedido": pedido}
    if salida.exists():
        raise ErrorImagen(f"{salida} ya existe; elige otro nombre (nunca se pisa una imagen)")
    try:
        from openai import OpenAI
    except ImportError as e:
        raise ErrorImagen("Instala el SDK: pip install openai") from e
    cliente = OpenAI(api_key=clave(archivo_env), max_retries=0, timeout=180)
    params = dict(model=modelo, prompt=prompt, size=tamano, quality=calidad, background=fondo, **(extra or {}))
    t0 = time.perf_counter()
    try:
        if referencias:
            archivos = [open(r, "rb") for r in referencias]
            try:
                r = cliente.images.edit(image=archivos, **params)
            finally:
                for a in archivos:
                    a.close()
        else:
            r = cliente.images.generate(**params)
    finally:
        cliente.close()
    datos = base64.b64decode(r.data[0].b64_json)
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("xb") as f:
        f.write(datos)
    salida.with_suffix(salida.suffix + ".txt").write_text(prompt, encoding="utf-8")
    meta = {"estado": "generada", "pedido": pedido, "fecha_utc": datetime.now(timezone.utc).isoformat(),
            "segundos": round(time.perf_counter() - t0, 2), "request_id": getattr(r, "_request_id", None),
            "sha256": hashlib.sha256(datos).hexdigest(), "prompt": salida.name + ".txt"}
    salida.with_suffix(salida.suffix + ".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta

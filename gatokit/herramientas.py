"""Envoltorios opcionales de herramientas externas que ya usa el proyecto (todas en .cache/).

- faster-whisper (33 scripts, 7 canciones): palabras con tiempo para ubicar frases de la letra.
- rife-ncnn-vulkan (45 scripts, 8 canciones): intermedios entre dos dibujos.
- Blender en modo batch (291 scripts, 5 canciones): Strawberry Fields, Your Mother, Uncle Albert.
Ninguna es obligatoria; si falta, la función lo dice con un mensaje claro.
"""
from __future__ import annotations
import json
import shutil
import subprocess
from pathlib import Path


def _buscar(raiz, patron):
    raiz = Path(raiz)
    hits = sorted(raiz.glob(patron)) if raiz.is_dir() else []
    return hits[0] if hits else None


def transcribir(audio, salida_json, cache=".cache/whisper-models", modelo="medium.en", hilos=5, idioma="en"):
    from faster_whisper import WhisperModel
    snap = _buscar(cache, f"models--Systran--faster-whisper-{modelo}/snapshots/*")
    m = WhisperModel(str(snap) if snap else modelo, device="cpu", compute_type="int8", cpu_threads=hilos)
    segs, _ = m.transcribe(str(audio), language=idioma, word_timestamps=True)
    palabras = [{"t0": w.start, "t1": w.end, "palabra": w.word} for s in segs for w in (s.words or [])]
    Path(salida_json).write_text(json.dumps(palabras, indent=1, ensure_ascii=False), encoding="utf-8")
    return palabras


def rife(dibujo_a, dibujo_b, salida, t=.5, raiz=".cache/rife", gpu=1, timeout=60):
    exe = _buscar(raiz, "rife-ncnn-vulkan*/rife-ncnn-vulkan*") or shutil.which("rife-ncnn-vulkan")
    if not exe:
        raise FileNotFoundError("No encuentro rife-ncnn-vulkan (en .cache/rife o en el PATH)")
    exe = Path(exe)
    subprocess.run([str(exe), "-g", str(gpu), "-m", str(exe.parent / "rife-v4.6"), "-s", str(t), "-0", str(dibujo_a), "-1", str(dibujo_b),
                    "-o", str(salida)], check=True, timeout=timeout, capture_output=True)
    return Path(salida)


def blender(script, *args, blend=None, raiz=".cache/blender", timeout=None):
    exe = _buscar(raiz, "**/blender.exe") or _buscar(raiz, "**/blender") or shutil.which("blender")
    if not exe:
        raise FileNotFoundError("No encuentro Blender (en .cache/blender o en el PATH)")
    cmd = [str(exe), "-b"] + ([str(blend)] if blend else []) + ["--python", str(script), "--", *map(str, args)]
    return subprocess.run(cmd, check=True, timeout=timeout)

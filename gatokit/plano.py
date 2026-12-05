"""Planos: libres (cualquier código), por capas (declarativos) o de video (ensayo aprobado).

Los tres se mezclan en un mismo montaje. Todos entregan cuadros numpy HxWx3 BGR uint8
con la numeración global de la película (el reloj de la música, como en los cortos aprobados).
"""
from __future__ import annotations
import hashlib
import importlib.util
import inspect
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np
import cv2
from .tiempo import Reloj
from . import registro


@dataclass
class Contexto:
    proyecto: object
    nombre: str
    inicio: int
    fin: int
    params: dict = field(default_factory=dict)
    cache: dict = field(default_factory=dict)
    crudo: list = field(default_factory=list)  # ganchos (frame, f, ctx) -> frame, al final de cada cuadro

    @property
    def ancho(self): return self.proyecto.ancho
    @property
    def alto(self): return self.proyecto.alto
    @property
    def fps(self): return self.proyecto.fps
    @property
    def carpeta(self): return self.proyecto.carpeta
    @property
    def reloj(self): return Reloj(self.fps, float(self.proyecto.datos["audio"].get("inicio", 0.0)))
    def ruta(self, p): return self.proyecto.ruta(p)
    def efecto(self, nombre): return registro.obtener_efecto(nombre)
    def local(self, f): return f - self.inicio
    def t(self, f): return (f - self.inicio) / self.fps


def _ajustar(img, ctx, color="BGR", modo="escalar"):
    if img is None:
        raise ValueError(f"El plano {ctx.nombre} no devolvió imagen")
    img = np.asarray(img)
    if img.dtype != np.uint8:
        img = np.clip(np.rint(img), 0, 255).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        img = img[:, :, :3]
    if color.upper() == "RGB":
        img = img[:, :, ::-1]
    if img.shape[:2] != (ctx.alto, ctx.ancho):
        if modo == "error":
            raise ValueError(f"{ctx.nombre}: {img.shape[1]}x{img.shape[0]} en vez de {ctx.ancho}x{ctx.alto}")
        img = cv2.resize(img, (ctx.ancho, ctx.alto), interpolation=cv2.INTER_LANCZOS4)
    return np.ascontiguousarray(img)


class Plano:
    """Base. Sobrescribe `cuadro(f, ctx)`. `archivos()` alimenta la caché de render."""
    nombre = "plano"
    def __init__(self, nombre, inicio, fin, params=None):
        self.nombre, self.inicio, self.fin = nombre, int(inicio), int(fin)
        self.params = params or {}
    def preparar(self, ctx): pass
    def cuadro(self, f, ctx): raise NotImplementedError
    def archivos(self): return []
    def huella(self):
        h = hashlib.sha256(repr((self.nombre, self.inicio, self.fin, sorted(self.params.items(), key=str))).encode())
        for p in self.archivos():
            p = Path(p)
            if p.is_file():
                h.update(p.read_bytes())
        return h.hexdigest()
    def renderizar_directo(self, ctx, salida):
        """Si devuelve True, el plano escribió `salida` por su cuenta (Blender, copia de video...)."""
        return False


def _cargar_modulo(ruta):
    ruta = Path(ruta).resolve()
    nombre = f"gatokit_plano_{ruta.stem}_{hashlib.md5(str(ruta).encode()).hexdigest()[:8]}"
    if nombre in sys.modules:
        return sys.modules[nombre]
    if str(ruta.parent) not in sys.path:
        sys.path.insert(0, str(ruta.parent))
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod
    spec.loader.exec_module(mod)
    return mod


def _llamable(fn, f, ctx):
    try:
        n = len(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        n = 1
    return fn(f, ctx) if n >= 2 else fn(f)


class PlanoLibre(Plano):
    """Un script cualquiera. Reconoce, en este orden:
    `renderizar(inicio, fin, salida, ctx)` (control total), `cuadro(f[, ctx])`, `image_at(f)`,
    `render(f)`, o una clase/objeto con `.render(f)` / `.cuadro(f)` indicado con `objeto="Clase"`.
    También `funcion="nombre"` para usar otra función. Nada del script tiene que importar gatokit.
    """
    def __init__(self, nombre, inicio, fin, script, funcion=None, objeto=None, args=None, color="BGR",
                 extra_archivos=(), params=None, ajuste="escalar"):
        super().__init__(nombre, inicio, fin, params)
        self.script = Path(script); self.funcion = funcion; self.objeto = objeto
        self.args = args or {}; self.color = color; self.extra = list(extra_archivos); self.ajuste = ajuste
        self._fn = None; self._mod = None

    def archivos(self):
        # También los .py vecinos: un plano que importa a otro (p. ej. el plano.py original) invalida la caché si cambia.
        vecinos = sorted(p for p in self.script.parent.glob("*.py") if p != self.script)
        return [self.script, *self.extra, *vecinos]

    def preparar(self, ctx):
        mod = self._mod = _cargar_modulo(self.script)
        if self.objeto:
            obj = getattr(mod, self.objeto)
            obj = obj(**self.args) if inspect.isclass(obj) else obj
            fn = getattr(obj, self.funcion or ("cuadro" if hasattr(obj, "cuadro") else "render"))
        elif self.funcion:
            fn = getattr(mod, self.funcion)
        else:
            fn = next((getattr(mod, n) for n in ("cuadro", "image_at", "render") if callable(getattr(mod, n, None))), None)
        if hasattr(mod, "preparar") and callable(mod.preparar):
            mod.preparar(ctx)
        self._fn = fn

    def renderizar_directo(self, ctx, salida):
        r = getattr(self._mod, "renderizar", None)
        if callable(r):
            r(self.inicio, self.fin, Path(salida), ctx)
            return True
        return False

    def cuadro(self, f, ctx):
        if self._fn is None:
            raise AttributeError(f"{self.script.name}: define cuadro(f, ctx), image_at(f), render(f) o renderizar(...)")
        return _ajustar(_llamable(self._fn, f, ctx), ctx, self.color, self.ajuste)


class PlanoCapas(Plano):
    """Plano declarativo: una lista de capas, cada una un efecto registrado o una función.

    capas = [{"efecto": "fondo", "imagen": "hojas/estudio.png"}, {"efecto": "sprite", ...}, mi_funcion]
    Cada efecto recibe (imagen, f, ctx, **params) y devuelve la imagen o None (si trabajó in situ).
    """
    def __init__(self, nombre, inicio, fin, capas, params=None, archivos=()):
        super().__init__(nombre, inicio, fin, params)
        self.capas = list(capas); self._archivos = list(archivos)

    def archivos(self):
        out = list(self._archivos)
        for c in self.capas:
            if isinstance(c, dict):
                out += [v for v in c.values() if isinstance(v, (str, Path)) and Path(str(v)).suffix]
        return out

    def huella(self):
        h = hashlib.sha256(super().huella().encode())
        h.update(repr([c if isinstance(c, dict) else getattr(c, "__qualname__", str(c)) for c in self.capas]).encode())
        return h.hexdigest()

    def cuadro(self, f, ctx):
        img = np.zeros((ctx.alto, ctx.ancho, 3), np.uint8)
        for c in self.capas:
            if callable(c):
                fn, params = c, {}
            else:
                params = dict(c); fn = registro.obtener_efecto(params.pop("efecto"))
            r = fn(img, f, ctx, **params)
            if r is not None:
                img = r if r.shape[:2] == img.shape[:2] else _ajustar(r, ctx)
        return img


class PlanoVideo(Plano):
    """Usa un video ya aprobado (ensayo) en su posición musical exacta. Copia sin recodificar si se puede."""
    def __init__(self, nombre, inicio, fin, video, desde=0, copiar=True, params=None):
        super().__init__(nombre, inicio, fin, params)
        self.video = Path(video); self.desde = int(desde); self.copiar = copiar; self._cap = None; self._pos = None

    def archivos(self): return [self.video]

    def renderizar_directo(self, ctx, salida):
        if not (self.copiar and self.desde == 0):
            return False
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(self.video), "-map", "0:v:0", "-an", "-c:v", "copy",
                        "-frames:v", str(self.fin - self.inicio), "-video_track_timescale", "24000", "-movie_timescale", "24000", str(salida)], check=True)
        return True

    def cuadro(self, f, ctx):
        k = self.desde + f - self.inicio
        if self._cap is None or self._pos != k:
            self._cap = cv2.VideoCapture(str(self.video)); self._cap.set(cv2.CAP_PROP_POS_FRAMES, k)
        ok, img = self._cap.read(); self._pos = k + 1
        if not ok:
            raise RuntimeError(f"{self.video.name}: no hay cuadro {k}")
        return _ajustar(img, ctx)


def desde_config(entrada: dict, proyecto) -> Plano:
    e = dict(entrada)
    nombre, a, b = e.pop("nombre"), e.pop("inicio"), e.pop("fin")
    if "script" in e:
        return PlanoLibre(nombre, a, b, proyecto.ruta(e.pop("script")), funcion=e.pop("funcion", None),
                          objeto=e.pop("objeto", None), args=e.pop("args", None), color=e.pop("color", "BGR"),
                          extra_archivos=[proyecto.ruta(x) for x in e.pop("archivos", [])], params=e)
    if "video" in e:
        return PlanoVideo(nombre, a, b, proyecto.ruta(e.pop("video")), desde=e.pop("desde", 0), copiar=e.pop("copiar", True), params=e)
    if "capas" in e:
        capas = []
        for c in e.pop("capas"):
            c = dict(c)
            for k, v in list(c.items()):
                if k in ("imagen", "carpeta", "exposiciones", "video") and isinstance(v, str):
                    c[k] = str(proyecto.ruta(v))
            capas.append(c)
        return PlanoCapas(nombre, a, b, capas, params=e)
    raise ValueError(f"Plano {nombre}: indica 'script', 'capas' o 'video'")


def contexto(plano, proyecto):
    return Contexto(proyecto, plano.nombre, plano.inicio, plano.fin, dict(plano.params))

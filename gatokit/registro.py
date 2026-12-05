"""Registro de ideas y efectos: soltar un .py en `ideas/` o `efectos/` y queda disponible.

Reglas simples, para que nada obligue:
- Un archivo puede usar los decoradores `@efecto("nombre")` / `@idea("nombre")`.
- O, sin importar nada del kit, definir `def aplicar(imagen, f, ctx, **params)`; queda registrado
  como efecto con el nombre del archivo.
- Lo de la canción tiene prioridad sobre lo del kit (se avisa, no se rompe).
"""
from __future__ import annotations
import importlib.util
import sys
import warnings
from pathlib import Path

_EFECTOS: dict = {}
_IDEAS: dict = {}
_ORIGEN: dict = {}
_CARGADAS: set = set()
_ACTUAL = {"origen": "kit"}


def _registrar(tabla, nombre, obj, tipo):
    origen = _ACTUAL["origen"]
    if nombre in tabla and _ORIGEN.get((tipo, nombre)) != origen:
        warnings.warn(f"{tipo} '{nombre}' de {origen} reemplaza al de {_ORIGEN.get((tipo, nombre))}")
    tabla[nombre] = obj
    _ORIGEN[(tipo, nombre)] = origen
    return obj


def efecto(nombre=None):
    """Decorador: registra una función efecto(imagen, f, ctx, **params) -> imagen | None."""
    def deco(fn):
        return _registrar(_EFECTOS, nombre or fn.__name__, fn, "efecto")
    return deco(nombre) if callable(nombre) else deco


def idea(nombre=None):
    """Decorador: registra cualquier cosa reutilizable (función, clase, plano)."""
    def deco(obj):
        return _registrar(_IDEAS, nombre or getattr(obj, "__name__", str(obj)), obj, "idea")
    return deco(nombre) if callable(nombre) else deco


def efectos():
    return dict(_EFECTOS)


def ideas():
    return dict(_IDEAS)


def origen(tipo, nombre):
    return _ORIGEN.get((tipo, nombre))


def obtener_efecto(nombre):
    if nombre not in _EFECTOS:
        raise KeyError(f"No hay efecto '{nombre}'. Disponibles: {', '.join(sorted(_EFECTOS))}")
    return _EFECTOS[nombre]


def cargar_archivo(ruta, etiqueta=None):
    ruta = Path(ruta).resolve()
    clave = str(ruta)
    if clave in _CARGADAS:
        return sys.modules.get(f"gatokit_ext_{abs(hash(clave))}")
    nombre_mod = f"gatokit_ext_{abs(hash(clave))}"
    spec = importlib.util.spec_from_file_location(nombre_mod, ruta)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre_mod] = mod
    previo = _ACTUAL["origen"]
    _ACTUAL["origen"] = etiqueta or str(ruta)
    try:
        # La carpeta del archivo queda importable (para que una idea importe a su vecina).
        if str(ruta.parent) not in sys.path:
            sys.path.insert(0, str(ruta.parent))
        spec.loader.exec_module(mod)
        if hasattr(mod, "aplicar") and callable(mod.aplicar) and mod.aplicar not in _EFECTOS.values():
            _registrar(_EFECTOS, ruta.stem, mod.aplicar, "efecto")
    finally:
        _ACTUAL["origen"] = previo
    _CARGADAS.add(clave)
    return mod


def cargar_carpeta(carpeta, etiqueta=None):
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    mods = []
    for p in sorted(carpeta.glob("*.py")):
        if p.name.startswith("_"):
            continue
        mods.append(cargar_archivo(p, etiqueta or str(p)))
    return mods


def cargar_kit():
    base = Path(__file__).parent
    for sub in ("efectos", "contrib"):
        cargar_carpeta(base / sub, etiqueta=f"gatokit/{sub}")


def cargar_cancion(proyecto):
    cargar_kit()
    for sub in proyecto.datos["rutas"]["ideas"]:
        cargar_carpeta(proyecto.ruta(sub), etiqueta=f"{proyecto.nombre}/{sub}")

"""proyecto.toml opcional. Sin archivo, todo funciona con los valores por defecto.

Las rutas siempre se resuelven relativas a la carpeta de la canción, nunca absolutas.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib  # type: ignore

DEFECTO = {
    "proyecto": {"nombre": None, "ancho": 1080, "alto": 1920, "fps": 24},
    "audio": {"mezcla": None, "inicio": 0.0},
    "codificar": {"crf": 15, "preset": "fast", "gop": 24, "perfil": "high", "nivel": "4.1", "hilos": 6},
    "rutas": {"trabajo": ".trabajo", "final": "final", "ideas": ["ideas", "efectos"]},
    "planos": [],
}


def _mezclar(base: dict, extra: dict) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _mezclar(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class Proyecto:
    carpeta: Path
    datos: dict = field(default_factory=lambda: _mezclar(DEFECTO, {}))

    # Atajos legibles
    @property
    def nombre(self): return self.datos["proyecto"]["nombre"] or self.carpeta.name
    @property
    def ancho(self): return int(self.datos["proyecto"]["ancho"])
    @property
    def alto(self): return int(self.datos["proyecto"]["alto"])
    @property
    def fps(self): return int(self.datos["proyecto"]["fps"])
    @property
    def planos(self): return list(self.datos.get("planos", []))
    @property
    def codificar(self): return dict(self.datos["codificar"])

    def ruta(self, relativa) -> Path:
        """Ruta relativa a la canción. Rechaza rutas que salgan de la carpeta."""
        if relativa is None:
            return None
        p = Path(relativa)
        p = p if p.is_absolute() else (self.carpeta / p)
        return p.resolve()

    @property
    def trabajo(self) -> Path:
        p = self.ruta(self.datos["rutas"]["trabajo"]); p.mkdir(parents=True, exist_ok=True); return p

    @property
    def final(self) -> Path:
        p = self.ruta(self.datos["rutas"]["final"]); p.mkdir(parents=True, exist_ok=True); return p

    @property
    def mezcla(self):
        return self.ruta(self.datos["audio"]["mezcla"])


def cargar_proyecto(carpeta=".", **cambios) -> Proyecto:
    carpeta = Path(carpeta).resolve()
    datos = _mezclar(DEFECTO, {})
    toml = carpeta / "proyecto.toml"
    if toml.is_file():
        datos = _mezclar(datos, tomllib.loads(toml.read_text(encoding="utf-8")))
    if cambios:
        datos = _mezclar(datos, cambios)
    return Proyecto(carpeta, datos)

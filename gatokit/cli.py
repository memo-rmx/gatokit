"""Línea de comandos: gatokit <orden> ...   (y el atajo `nuevo-corto <cancion>`).

Órdenes: nuevo-corto, render, plano, montar, parchar, revisar, promover, ideas, adoptar.
Todas trabajan en la carpeta actual (o --cancion) con rutas relativas.
"""
from __future__ import annotations
import argparse
import ast
import json
import shutil
import sys
from datetime import date
from pathlib import Path

PLANTILLA = Path(__file__).parent / "plantilla"
KIT = Path(__file__).parent


def _proyecto(a):
    from .config import cargar_proyecto
    return cargar_proyecto(a.cancion)


def nuevo_corto(nombre, destino="."):
    carpeta = Path(destino) / nombre
    if carpeta.exists() and any(carpeta.iterdir()):
        raise SystemExit(f"{carpeta} ya existe y no está vacía; no toco nada.")
    shutil.copytree(PLANTILLA, carpeta, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    for p in carpeta.rglob("*"):
        if p.is_file() and p.suffix in (".md", ".toml", ".py"):
            p.write_text(p.read_text(encoding="utf-8").replace("{{cancion}}", nombre).replace("{{fecha}}", date.today().isoformat()), encoding="utf-8")
    for sub in ("hojas", "final", "audio", "ensayos"):
        (carpeta / sub).mkdir(exist_ok=True)
    return carpeta


def cmd_nuevo(a):
    c = nuevo_corto(a.nombre, a.destino)
    print(f"Creado {c}. Siguiente: edita Direccion.md y proyecto.toml, luego `gatokit render`.")


def cmd_plano(a):
    from .montaje import planos_del_proyecto
    from .render import renderizar_plano
    from .plano import contexto
    pr = _proyecto(a)
    pl = {p.nombre: p for p in planos_del_proyecto(pr)}
    if a.nombre not in pl:
        raise SystemExit(f"No hay plano '{a.nombre}'. Hay: {', '.join(pl)}")
    p = pl[a.nombre]
    if a.cuadro is not None:
        import cv2
        ctx = contexto(p, pr); p.preparar(ctx)
        out = Path(a.png or pr.trabajo / f"{p.nombre}-{a.cuadro:05d}.png")
        cv2.imwrite(str(out), p.cuadro(a.cuadro, ctx)); print(out); return
    ruta, nuevo = renderizar_plano(p, pr, forzar=a.forzar)
    print(ruta, "(renderizado)" if nuevo else "(sin cambios, caché)")


def cmd_montar(a):
    from .montaje import montar
    pr = _proyecto(a)
    print(montar(pr, salida=a.salida, forzar=a.forzar, recodificar=a.recodificar, audio=None if a.sin_audio else "proyecto"))


def cmd_render(a):
    cmd_montar(a)


def cmd_parchar(a):
    from .parche import parchar
    from .plano import _cargar_modulo, Contexto
    pr = _proyecto(a)
    mod = _cargar_modulo(pr.ruta(a.script))
    fn = getattr(mod, a.funcion or ("parche" if hasattr(mod, "parche") else "cuadro"))
    ctx = Contexto(pr, Path(a.script).stem, a.desde, a.hasta)
    if hasattr(mod, "preparar"):
        mod.preparar(ctx)
    import inspect
    n = len(inspect.signature(fn).parameters)
    llamada = (lambda f, im: fn(f, im, ctx)) if n >= 3 else (lambda f, im: fn(f, im))
    salida = pr.ruta(a.salida) if a.salida else pr.final / (Path(a.base).stem + f"-parche-{a.desde}-{a.hasta}.mp4")
    rep = parchar(pr.ruta(a.base), salida, a.desde, a.hasta, llamada, fps=pr.fps, encoder=pr.codificar,
                  trabajo=pr.trabajo / "parches")
    (salida.with_suffix(".json")).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))


def cmd_revisar(a):
    from .revision import revisar
    pr = _proyecto(a)
    video = pr.ruta(a.video) if a.video else pr.final / f"{pr.nombre}.mp4"
    cortes = [int(e["inicio"]) - int(pr.planos[0]["inicio"]) for e in pr.planos[1:]] if pr.planos else []
    rep = revisar(video, pr.trabajo / "revision", cortes=cortes, fps=pr.fps, telefono=not a.sin_telefono)
    print(json.dumps({k: rep[k] for k in rep if k != "info"}, ensure_ascii=False, indent=1))


def promover(archivo, nombre=None, cancion=None, forzar=False):
    """Copia una idea de la canción al kit (gatokit/contrib/). El original se queda donde estaba."""
    src = Path(archivo).resolve()
    if not src.is_file():
        raise SystemExit(f"No existe {src}")
    dst = KIT / "contrib" / f"{nombre or src.stem}.py"
    if dst.exists() and not forzar:
        raise SystemExit(f"Ya hay {dst.name} en el kit. Usa --nombre otro o --forzar (se guarda copia .anterior).")
    if dst.exists():
        shutil.copy2(dst, dst.with_suffix(f".anterior-{date.today().isoformat()}.py.txt"))
    cabecera = f'# Promovido al kit el {date.today().isoformat()} desde {cancion or src.parent.parent.name}/{src.parent.name}/{src.name}\n'
    dst.write_text(cabecera + src.read_text(encoding="utf-8"), encoding="utf-8")
    return dst


def cmd_promover(a):
    d = promover(a.archivo, a.nombre, forzar=a.forzar)
    print(f"Copiado a {d}. Queda disponible en todas las canciones; la copia de la canción sigue ganando ahí mientras exista.")


def cmd_ideas(a):
    from . import registro
    from .config import cargar_proyecto
    pr = cargar_proyecto(a.cancion)
    registro.cargar_cancion(pr)
    for tipo, tabla in (("efecto", registro.efectos()), ("idea", registro.ideas())):
        for n in sorted(tabla):
            print(f"{tipo:7} {n:24} ← {registro.origen(tipo, n)}")


def adoptar(carpeta_version, destino=None):
    """Propone un proyecto.toml a partir de un montar.py viejo (lee la lista SHOTS/SEGMENTS/TRACKS). No escribe en lo viejo."""
    carpeta = Path(carpeta_version)
    candidatos = [p for p in carpeta.glob("*.py") if p.stem in ("montar", "montaje", "ensamblar")] or list(carpeta.glob("*.py"))
    for p in candidatos:
        arbol = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") in ("SHOTS", "SEGMENTS", "TRACKS", "SECCIONES") for t in n.targets):
                try:
                    filas = ast.literal_eval(n.value)
                except Exception:
                    continue
                lineas = [f'# Propuesta desde {p.name} (no modifica la carpeta original)', "[proyecto]", f'nombre = "{carpeta.parent.name}"', ""]
                for fila in filas:
                    textos = [x for x in fila if isinstance(x, str)]; nums = [x for x in fila if isinstance(x, int)]
                    if len(nums) >= 2:
                        nombre = textos[0] if textos else f"plano{nums[0]}"
                        lineas += ["[[planos]]", f'nombre = "{nombre}"', f"inicio = {nums[0]}", f"fin = {nums[1]}",
                                   f'script = "planos/{nombre}.py"  # o video = "..." para un ensayo aprobado', ""]
                texto = "\n".join(lineas)
                if destino:
                    Path(destino).write_text(texto, encoding="utf-8")
                return texto
    raise SystemExit("No encontré una lista de planos (SHOTS/SEGMENTS/TRACKS) en esa carpeta.")


def cmd_adoptar(a):
    print(adoptar(a.carpeta, a.salida))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gatokit", description="Caja de herramientas de GatoBeatles")
    ap.add_argument("--cancion", default=".", help="carpeta de la canción (por defecto, la actual)")
    sub = ap.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("nuevo-corto", help="crea la carpeta de una canción nueva"); s.add_argument("nombre"); s.add_argument("--destino", default="."); s.set_defaults(fn=cmd_nuevo)
    for nombre, fn in (("render", cmd_render), ("montar", cmd_montar)):
        s = sub.add_parser(nombre, help="renderiza los planos que cambiaron y monta con la mezcla")
        s.add_argument("--salida"); s.add_argument("--forzar", action="store_true"); s.add_argument("--recodificar", action="store_true")
        s.add_argument("--sin-audio", action="store_true"); s.set_defaults(fn=fn)
    s = sub.add_parser("plano", help="renderiza un plano o exporta un cuadro"); s.add_argument("nombre"); s.add_argument("--forzar", action="store_true")
    s.add_argument("--cuadro", type=int); s.add_argument("--png"); s.set_defaults(fn=cmd_plano)
    s = sub.add_parser("parchar", help="reemplaza un tramo sin recodificar el resto")
    s.add_argument("base"); s.add_argument("desde", type=int); s.add_argument("hasta", type=int); s.add_argument("script")
    s.add_argument("--funcion"); s.add_argument("--salida"); s.set_defaults(fn=cmd_parchar)
    s = sub.add_parser("revisar", help="copia de teléfono, contactos y bordes"); s.add_argument("video", nargs="?"); s.add_argument("--sin-telefono", action="store_true"); s.set_defaults(fn=cmd_revisar)
    s = sub.add_parser("promover", help="lleva una idea de la canción al kit"); s.add_argument("archivo"); s.add_argument("--nombre"); s.add_argument("--forzar", action="store_true"); s.set_defaults(fn=cmd_promover)
    s = sub.add_parser("ideas", help="lista efectos e ideas disponibles y de dónde vienen"); s.set_defaults(fn=cmd_ideas)
    s = sub.add_parser("adoptar", help="propone un proyecto.toml desde una versión vieja"); s.add_argument("carpeta"); s.add_argument("--salida"); s.set_defaults(fn=cmd_adoptar)
    a = ap.parse_args(argv)
    a.fn(a)


def main_nuevo(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    main(["nuevo-corto", *argv])


if __name__ == "__main__":
    main()

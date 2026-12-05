"""Compara la reproducción con gatokit contra los cuadros de los cortos aprobados (v01 y v03)."""
import json, subprocess, sys, time
from pathlib import Path
import numpy as np
import cv2
import gatokit as gk
from gatokit.plano import PlanoLibre, contexto
from gatokit.revision import psnr, leer_cuadros
from gatokit.render import renderizar_plano

AQUI = Path(__file__).parent
pr = gk.cargar_proyecto(AQUI)
SAL = AQUI / "salida"; SAL.mkdir(exist_ok=True)
A, B = 216, 263

def ref(nombre):
    return [img for _, img in leer_cuadros(AQUI / "referencia" / nombre, 0, B - A + 2)]

refs = {"v01": ref("v01-acustica-mudo.mp4"), "v03": ref("v03-acustica-mudo.mp4")}
planos = {
    "original_v01": (PlanoLibre("acustica", A, B, AQUI / "planos/acustica/plano.py", objeto="Acustica", funcion="render"), "v01"),
    "cerrada_v03": (PlanoLibre("acustica_cerrada", A, B, AQUI / "planos/acustica_cerrada.py"), "v03"),
    "migrada_v01": (PlanoLibre("acustica_migrada", A, B, AQUI / "planos/acustica_migrada.py"), "v01"),
}
informe = {}; crudos = {}
for clave, (pl, r) in planos.items():
    ctx = contexto(pl, pr); t0 = time.time(); pl.preparar(ctx)
    cuadros = [pl.cuadro(f, ctx) for f in range(A, B)]
    crudos[clave] = cuadros
    # alineación: ¿el cuadro 0 de la referencia es el 216? se busca el mejor desfase en [-2, 2]
    mejor = max(range(-2, 3), key=lambda d: np.mean([psnr(cuadros[i], refs[r][i + d]) for i in range(5, 15)]))
    vals = [psnr(c, refs[r][i + mejor]) for i, c in enumerate(cuadros) if 0 <= i + mejor < len(refs[r])]
    mp4, _ = renderizar_plano(pl, pr, salida=SAL / f"{clave}.mp4", forzar=True)
    dec = [img for _, img in leer_cuadros(mp4)]
    vals_enc = [psnr(c, refs[r][i + mejor]) for i, c in enumerate(dec) if 0 <= i + mejor < len(refs[r])]
    informe[clave] = {"referencia": r, "desfase": mejor, "cuadros": len(cuadros), "segundos": round(time.time() - t0, 1),
                      "psnr_crudo_vs_aprobado_db": {"media": round(float(np.mean(vals)), 2), "min": round(float(np.min(vals)), 2)},
                      "psnr_mp4_kit_vs_aprobado_db": {"media": round(float(np.mean(vals_enc)), 2), "min": round(float(np.min(vals_enc)), 2)},
                      "cuadros_mp4": len(dec)}
    print(clave, informe[clave], flush=True)

iguales = [np.array_equal(a, b) for a, b in zip(crudos["original_v01"], crudos["migrada_v01"])]
dif = [psnr(a, b) for a, b in zip(crudos["original_v01"], crudos["migrada_v01"])]
informe["migrada_vs_original_crudo"] = {"cuadros_identicos_bit_a_bit": int(sum(iguales)), "de": len(iguales),
                                        "psnr_min_db": None if all(iguales) else round(float(min(dif)), 2)}
# Fotogramas de muestra: aprobado | gatokit | diferencia ×8
for clave, i in (("original_v01", 20), ("cerrada_v03", 20), ("migrada_v01", 20)):
    r = refs[planos[clave][1]][i + informe[clave]["desfase"]]; k = crudos[clave][i]
    d = cv2.applyColorMap(np.clip(cv2.absdiff(r, k).mean(axis=2) * 8, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    tira = np.hstack([cv2.resize(x, (360, 640), interpolation=cv2.INTER_AREA) for x in (r, k, d)])
    for j, t in enumerate(("aprobado", "gatokit", "diferencia x8")):
        cv2.putText(tira, t, (10 + 360 * j, 30), 0, .8, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(SAL / f"comparacion-{clave}-f{A+i}.jpg"), tira, [cv2.IMWRITE_JPEG_QUALITY, 85])
(SAL / "informe.json").write_text(json.dumps(informe, indent=1, ensure_ascii=False))
print(json.dumps(informe["migrada_vs_original_crudo"]))

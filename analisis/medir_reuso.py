"""Mide reuso de código entre canciones y versiones de GatoBeatles (solo lectura sobre la copia)."""
import os, ast, hashlib, json, re, sys, collections, difflib
from pathlib import Path
SRC = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('GATOBEATLES_SRC', '.'))  # carpeta beatles (o su copia)
TMPMAP = [('real-love','real-love'),('real_love','real-love'),('corto-real-love','real-love'),('ringo','im-the-greatest'),
 ('im-greatest','im-the-greatest'),('im-the-greatest','im-the-greatest'),('uncle','uncle-albert'),('ram-','uncle-albert'),
 ('adjunto-clapin','uncle-albert'),('brief-zip','uncle-albert'),('take1','can-you-take-me-back'),('can-you','can-you-take-me-back'),
 ('blow','blow-away'),('starting','starting-over'),('weeps','while-my-guitar-gently-weeps'),('while-my','while-my-guitar-gently-weeps'),
 ('ym-','your-mother-should-know'),('auditoria-bird','free-as-a-bird'),('skills','(guia)')]
def song_of(p):
    parts = p.relative_to(SRC).parts
    if parts[0]=='output': return parts[1] if len(parts)>2 else '(output)'
    if parts[0]=='tmp':
        name = parts[1] if len(parts)>2 else parts[-1]
        for pre,s in TMPMAP:
            if name.startswith(pre): return s
        return '(tmp-otros)'
    return '(raiz)'
TOPICS = collections.OrderedDict([
 ('alfa/composición', r'alpha|alfa|rgba|premult|composit|overlay|paste|blend\b|matte'),
 ('poses/hojas', r'pose|sheet|hoja|exposic|cel\b|cels|sprite|registro'),
 ('boca/labios', r'boca|mouth|lip|jaw|mandib|vocal|visem|fonem'),
 ('párpados/ojos', r'parpad|blink|eyelid|ojo|eye|mirada|gaze'),
 ('manos', r'mano|hand|finger|dedo|pua|pick|strum|rasgueo|traste|fret'),
 ('objetos/inercia', r'inerc|inertia|spring|resorte|objeto|object|swing|pendul|damp'),
 ('letra/tinta', r'letra|lyric|tinta|ink|caligraf|texto|text|font|glyph'),
 ('reloj/rangos', r'frame|cuadro|fps|clock|reloj|tempo|beat|tramo|segment|shot|plano|rango'),
 ('cámara/encuadre', r'crop|camera|camara|encuadre|zoom|warpaffine|pan\b|dolly|smooth|ease'),
 ('luz/color', r'light|luz|shadow|sombra|grade|color|tono|gamma|vignet|grain|grano'),
 ('montaje ffmpeg', r'ffmpeg|ffprobe|concat|encode|mux|libx264|montar|assemble|ensambl'),
 ('parche local', r'patch|parche|reemplaz|nal|annex|avcc|splice'),
 ('sincronía audio', r'audio|wav|onset|flux|sync|sincron|offset|midi|sample'),
 ('whisper', r'whisper'),('rife', r'rife|interpol'),('blender', r'\bbpy\b|blender'),
 ('revisión teléfono', r'telefono|phone|movil|review|revis|verificar|qa\b|cotejo|contact'),
 ('generación imagen API', r'openai|images/edits|image26|gpt-image|imagegen|prompt'),
])
def norm_src(node):
    n = ast.parse(ast.unparse(node))
    f = n.body[0]
    if f.body and isinstance(f.body[0], ast.Expr) and isinstance(getattr(f.body[0],'value',None), ast.Constant) and isinstance(f.body[0].value.value,str):
        f.body = f.body[1:] or [ast.Pass()]
    f.name = '_'
    return ast.unparse(n)
def shape(code):  # identificadores y literales neutralizados: detecta clones con nombres cambiados
    code = re.sub(r'(["\']).*?\1', 'S', code)
    code = re.sub(r'\b\d+(\.\d*)?\b', 'N', code)
    return re.sub(r'\b[A-Za-z_]\w*\b', lambda m: m.group(0) if m.group(0) in KW else 'v', code)
import keyword; KW=set(keyword.kwlist)|{'np','cv2','subprocess','json','Path','ffmpeg'}
files=[p for p in SRC.rglob('*.py') if 'yt_dlp' not in p.parts and 'tools' not in p.parts[-3:-1]]
funcs=[]; filestat=[]; errors=0
for p in files:
    try: t = ast.parse(p.read_text(encoding='utf8',errors='replace'))
    except SyntaxError: errors+=1; continue
    lines = p.read_text(encoding='utf8',errors='replace').count('\n')+1
    filestat.append((p,lines,hashlib.md5(p.read_bytes()).hexdigest()))
    for node in ast.walk(t):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            try: code = norm_src(node)
            except Exception: continue
            n = code.count('\n')+1
            if n < 3: continue
            funcs.append(dict(file=str(p.relative_to(SRC)),song=song_of(p),name=node.name,lines=n,
                 exact=hashlib.md5(code.encode()).hexdigest(),shape=hashlib.md5(shape(code).encode()).hexdigest(),code=code))
total_lines=sum(l for _,l,_ in filestat)
# archivos idénticos
byhash=collections.defaultdict(list)
for p,l,h in filestat: byhash[h].append((p,l))
dupfiles=[v for v in byhash.values() if len(v)>1]
dupfile_lines=sum(v[0][1]*(len(v)-1) for v in dupfiles)
def groups(key):
    g=collections.defaultdict(list)
    for f in funcs: g[f[key]].append(f)
    return [v for v in g.values() if len(v)>1]
ex=groups('exact'); sh=groups('shape')
ex_red=sum(v[0]['lines']*(len(v)-1) for v in ex); sh_red=sum(v[0]['lines']*(len(v)-1) for v in sh)
cross=[v for v in sh if len({f['song'] for f in v})>1]
def topic(f):
    s=(f['name']+' '+f['code']).lower()
    return [t for t,rx in TOPICS.items() if re.search(rx,s)]
# near-identical por nombre de función (difflib) entre canciones distintas
byname=collections.defaultdict(list)
for f in funcs: byname[f['name']].append(f)
near=[]
for name,v in byname.items():
    songs={f['song'] for f in v}
    if len(songs)<2 or len(v)>400: continue
    reps={}
    for f in v: reps.setdefault(f['song'],f)
    r=list(reps.values()); best=0
    for i in range(len(r)):
        for j in range(i+1,len(r)):
            best=max(best,difflib.SequenceMatcher(None,r[i]['code'],r[j]['code']).quick_ratio())
    near.append((name,len(v),len(songs),round(best,2),sum(f['lines'] for f in v)))
near.sort(key=lambda x:-x[4])
topic_stats=collections.Counter(); topic_songs=collections.defaultdict(set); topic_lines=collections.Counter()
for f in funcs:
    for t in topic(f): topic_stats[t]+=1; topic_songs[t].add(f['song']); topic_lines[t]+=f['lines']
songs=collections.Counter(); songlines=collections.Counter()
for p,l,_ in filestat: songs[song_of(p)]+=1; songlines[song_of(p)]+=l
# unicidad: funciones cuya forma solo aparece en una canción
shape_songs=collections.defaultdict(set)
for f in funcs: shape_songs[f['shape']].add(f['song'])
uniq=collections.Counter(); uniql=collections.Counter(); alll=collections.Counter()
for f in funcs:
    alll[f['song']]+=f['lines']
    if len(shape_songs[f['shape']])==1: uniql[f['song']]+=f['lines']
out=dict(archivos_py=len(filestat),errores_sintaxis=errors,lineas_totales=total_lines,funciones=len(funcs),
 lineas_en_funciones=sum(f['lines'] for f in funcs),
 archivos_identicos=dict(grupos=len(dupfiles),copias_sobrantes=sum(len(v)-1 for v in dupfiles),lineas_sobrantes=dupfile_lines),
 funciones_exactas=dict(grupos=len(ex),copias=sum(len(v) for v in ex),lineas_redundantes=ex_red),
 funciones_misma_forma=dict(grupos=len(sh),copias=sum(len(v) for v in sh),lineas_redundantes=sh_red,grupos_entre_canciones=len(cross)),
 por_cancion={s:dict(archivos=songs[s],lineas=songlines[s],lineas_funciones=alll[s],lineas_unicas=uniql[s]) for s in songs},
 por_tema={t:dict(funciones=topic_stats[t],lineas=topic_lines[t],canciones=len(topic_songs[t])) for t in TOPICS},
 nombres_repetidos_entre_canciones=near[:45],
 top_grupos_forma=[dict(nombre=v[0]['name'],copias=len(v),lineas=v[0]['lines'],canciones=sorted({f['song'] for f in v})[:8],ejemplo=v[0]['file']) for v in sorted(sh,key=lambda v:-v[0]['lines']*(len(v)-1))[:40]])
json.dump(out,open(Path(__file__).with_name('reuso.json'),'w'),ensure_ascii=False,indent=1)
json.dump([{k:f[k] for k in ('file','song','name','lines','shape')} for f in funcs],open(Path(__file__).with_name('funciones.json'),'w'))
print(json.dumps({k:v for k,v in out.items() if k not in('nombres_repetidos_entre_canciones','top_grupos_forma')},ensure_ascii=False,indent=1))

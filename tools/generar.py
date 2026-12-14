"""Regenera index.html a partir de data/registros.json (un registro por aviso de portal).

Agrupa las propiedades repetidas entre portales (tools/dedup.py), reescribe el
arreglo DATA y todas las estadisticas hardcodeadas de la pagina.
Uso:  python tools/generar.py
"""
import json,re,collections,os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
sys.path.insert(0,HERE)
from dedup import group,addr_key
INDEX=os.path.join(ROOT,'index.html')
flat=json.load(open(os.path.join(ROOT,'data','registros.json'),encoding='utf-8'))
PORTALS=['ZonaProp','ArgenProp','MercadoLibre','Remax']
BIG3=('ZonaProp','ArgenProp','MercadoLibre')
def porder(f): return (PORTALS.index(f) if f in PORTALS else 99, f)
ORDER=['p','t','b','a','m','d','f','u','l','sv','st','sdist','sname','rc','br','dm','ag','vec','lz','sa','lv','n']

def quality(r):
    return (2 if r['st'] is not None else 0)+(1 if r['m'] else 0)+(1 if addr_key(r['d']) else 0)+(0.5 if r['f'] in('Remax','ArgenProp','Mudafy') else 0)

def merge(members):
    ms=sorted(members,key=quality,reverse=True)
    out=dict(ms[0])
    out['l']={}
    for r in sorted(ms,key=lambda r:porder(r['f'])):
        out['l'].setdefault(r['f'],[]).append(r['u'])
    sv=[r['u'] for r in ms if r.get('sv')]
    out['sv']=sv or None
    for r in ms[1:]:
        if not out['m'] and r['m']: out['m']=r['m']
        if out['st'] is None and r['st'] is not None:
            out['st'],out['sdist'],out['sname']=r['st'],r['sdist'],r['sname']
        if not addr_key(out['d']) and addr_key(r['d']): out['d']=r['d']
        out['dm']=out['dm'] or r['dm']
        out['br']=out['br'] or r['br']
        out['ag']=out.get('ag') or r.get('ag')
        out['a']=out['a'] or r['a']
    out['vec']='no' if any(r.get('vec')=='no' for r in ms) else None
    lz=''.join(k for k in 'ptl' if any(k in (r.get('lz') or '') for r in ms))
    out['lz']=lz or None
    out['sa']=next((r['sa'] for r in ms if r.get('sa')),None)
    out['lv']=True if any(r.get('lv') for r in ms) else None
    # nuevo solo si ninguna de sus publicaciones ya la teniamos: un re-aviso no cuenta
    ns=[r.get('n') for r in ms]
    out['n']=min(ns) if all(ns) else None
    return {k:out.get(k) for k in ORDER}

groups=group(flat,True)
# Repetidos confirmados comparando fotos (data/duplicados_por_foto.json: pares de URLs de la misma propiedad)
_fp=os.path.join(ROOT,'data','duplicados_por_foto.json')
if os.path.exists(_fp):
    _u2i={r['u']:i for i,r in enumerate(flat)}
    _par=list(range(len(flat)))
    def _f(x):
        while _par[x]!=x: _par[x]=_par[_par[x]];x=_par[x]
        return x
    for _g in groups:
        for _i in _g[1:]: _par[_f(_i)]=_f(_g[0])
    _n=0
    for _a,_b in json.load(open(_fp,encoding='utf-8')):
        if _a in _u2i and _b in _u2i and _f(_u2i[_a])!=_f(_u2i[_b]):
            _par[_f(_u2i[_a])]=_f(_u2i[_b]);_n+=1
    _gg=collections.defaultdict(list)
    for _i in range(len(flat)): _gg[_f(_i)].append(_i)
    groups=list(_gg.values())
    print('uniones extra por foto:',_n)
rows=[merge([flat[i] for i in g]) for g in groups]
rows.sort(key=lambda r:(r['p'],r['b']))

src=open(INDEX,encoding='utf-8').read()
m=re.search(r'const DATA = (\[.*?\]);\n',src,re.S)
src=src[:m.start(1)]+json.dumps([{k:v for k,v in r.items() if not(k in('sv','n','ag','vec','lz','sa','lv') and v is None)} for r in rows],ensure_ascii=False,separators=(',',':'))+src[m.end(1):]

# Avisos dados de baja: solo se muestran en la pagina si estaban guardados con la estrella.
_bj=json.load(open(os.path.join(ROOT,'data','dadas_de_baja.json'),encoding='utf-8'))
_live={u for r in flat for u in [r['u']]}
bajas=[]
for r in _bj:
    if r['u'] in _live: continue
    o={k:r.get(k) for k in ['p','t','b','a','m','d','f','u','st','sdist','sname','rc','br','dm','vec','lz','sa','lv']}
    o['l']={r['f']:[r['u']]}
    bajas.append(o)
_bjs='const BAJAS = '+json.dumps(bajas,ensure_ascii=False,separators=(',',':'))+';'
src=re.sub(r'const BAJAS = \[.*?\];\n',lambda mm:_bjs+'\n',src,count=1,flags=re.S)

def es(n): return f'{n:,}'.replace(',','.')
tot=len(rows);casas=sum(r['t']=='Casa' for r in rows);ph=sum(r['t']=='PH' for r in rows);grandes=tot-casas-ph
bc=collections.Counter(r['b'] for r in rows)
avg=round(sum(r['p'] for r in rows)/tot)
multi=sum(len(r['l'])>1 for r in rows)
solo=sum(1 for r in rows if not any(p in r['l'] for p in BIG3))
repost=sum(1 for r in rows if any(len(v)>1 for v in r['l'].values()))
pc=collections.Counter(r['f'] for r in flat)
def card(n,l): return f'      <div class="stat-card"><div class="stat-num">{n}</div><div class="stat-label">{l}</div></div>\n'
res=card(es(tot),'Propiedades únicas')+card(es(casas),'Casas')+card(es(ph),'PH')+card(es(grandes),'Galpón / oficina / local')+card(len(bc),'Barrios con avisos')+card(f'USD {es(avg)}','Precio promedio')+card(es(multi),'En 2+ portales')+card(es(solo),'Solo en inmobiliarias')
src=re.sub(r'(<section id="resumen">\s*<div class="eyebrow">Resumen</div>\s*<div class="stat-grid">\n).*?(    </div>\n  </section>)',lambda mm:mm.group(1)+res+mm.group(2),src,count=1,flags=re.S)
por=''.join(card(es(n),f) for f,n in pc.most_common())
src=re.sub(r'(<section id="por-portal">\s*<div class="eyebrow">Por portal</div>\s*<div class="stat-grid">\n).*?(    </div>\n  </section>)',lambda mm:mm.group(1)+por+mm.group(2),src,count=1,flags=re.S)
top=bc.most_common(15);mx=top[0][1]
brows=''.join(f'<div class="bbar-row"><span class="bbar-label">{b}</span><div class="bbar-track"><div class="bbar-fill" style="width:{c/mx*100:.1f}%"></div></div><span class="bbar-count">{c}</span></div>' for b,c in top)
src=re.sub(r'(<div class="bbar-list">\n).*?(\n    </div>\n  </section>)',lambda mm:mm.group(1)+brows+mm.group(2),src,count=1,flags=re.S)
fold=lambda t:t.lower().replace('á','a').replace('é','e').replace('í','i').replace('ó','o').replace('ú','u')
opts=''.join(f'<option value="{b}">{b} ({c})</option>' for b,c in sorted(bc.items(),key=lambda x:fold(x[0])))
src=re.sub(r'(<select id="f-barrio">\s*<option value="">Todos</option>\n).*?(\n        </select>)',lambda mm:mm.group(1)+opts+mm.group(2),src,count=1,flags=re.S)
src=re.sub(r'<span>[\d.]+ (?:avisos|propiedades) · \d+ barrios</span>',f'<span>{es(tot)} propiedades · {len(bc)} barrios</span>',src,count=1)
open(INDEX,'w',encoding='utf-8',newline='').write(src)
print('flat',len(flat),'-> filas',tot,'| en 2+ portales',multi,'| casas',casas,'ph',ph,'grandes',grandes,'barrios',len(bc),'| por portal',dict(pc))

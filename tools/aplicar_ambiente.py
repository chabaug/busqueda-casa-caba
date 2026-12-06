"""Aplica vecinos/luz a los avisos cargados y archiva los descartados (con todas sus publicaciones repetidas).
Uso: python tools/aplicar_ambiente.py <dir> [--simular]
<dir>: ambiente.json (revisar_ambiente.py) y, opcional, navegador.json {url: [vec, lz] | "410"}.
"""
import json,os,sys,datetime,collections
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
from dedup import group
D=sys.argv[1];hoy=datetime.date.today().isoformat()
def leer(n):
    p=os.path.join(D,n);return json.load(open(p,encoding='utf-8')) if os.path.exists(p) else {}
textos,nav,salas=leer('ambiente.json'),leer('navegador.json'),leer('navegador_salas.json')
nav_ph=leer('navegador_ph.json')
reg,baja,_=C.cargar();motivo={};ejemplos=[]
for i,r in enumerate(reg):
    u=r['u'];titulo=u.rsplit('/',1)[-1].replace('-',' ').replace('_',' ')
    if nav.get(u)=='410': motivo[i]='baja (el portal responde 410)';continue
    if u in nav: vec,lz=nav[u];ev=None
    else:
        vec,ev,luz=C.ambiente(titulo+'. '+textos.get(u,''),r['t']);lz=C.luz_codigo(luz)
        # sin texto releido, lo que ya se habia detectado al cargar el aviso
        if u not in textos and lz!='x':
            ex=set(r.get('ex') or [])
            lz=''.join(k for k,ok in (('p','p' in lz or ex&{'patio','jardin'}),('t','t' in lz or 'terraza' in ex),('l','l' in lz or 'luminoso' in ex)) if ok)
    r['vec'],r['lz']=vec,lz
    if r['t']=='Casa' and (nav_ph.get(u) or C.casa_es_ph(textos.get(u,''))): r['t'],r['rc']='PH',True
    if u in salas: sa,lv=salas[u]
    else: sa,lv=C.espacios(titulo+'. '+(r.get('ag') or '')+'. '+textos.get(u,''),r['t'],r['m'])
    if not sa and r['t'] in('Galpón','Local'): sa=C.espacios('',r['t'],r['m'])[0]
    r['sa'],r['lv']=sa,lv
    if vec=='si': motivo[i]='descartado: unidades arriba/abajo'+(' ('+ev+')' if ev else '');ejemplos.append((r['t'],ev))
    elif lz=='x': motivo[i]='descartado: sin luz natural'
for g in group(reg,True):
    m=next((motivo[i] for i in g if motivo.get(i,'').startswith('descartado')),None)
    if m:
        for i in g: motivo.setdefault(i,'descartado: otra publicación de la misma propiedad no cumple')
quedan=[r for i,r in enumerate(reg) if i not in motivo]
print('registros',len(reg),'->',len(quedan),dict(collections.Counter(m.split(' (')[0] for m in motivo.values())))
print('releidos',sum(r['u'] in textos or r['u'] in nav for r in reg),'| con patio/terraza',sum(bool(set('pt')&set(r['lz'])) for r in quedan),'| independientes confirmados',sum(r['vec']=='no' for r in quedan))
if '--simular' in sys.argv:
    import random;random.seed(1)
    for e in random.sample([e for e in ejemplos if e[1]],min(40,sum(bool(e[1]) for e in ejemplos))): print(e)
else:
    ya={C.key(b['u']) for b in baja}
    baja+=[dict(r,motivo=motivo[i],fecha=hoy) for i,r in enumerate(reg) if i in motivo and C.key(r['u']) not in ya]
    for n,d in (('registros.json',quedan),('dadas_de_baja.json',baja)):
        json.dump(d,open(os.path.join(C.ROOT,'data',n),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))

"""Pipeline de actualizacion: toma los avisos crudos de cada portal, descarta lo ya conocido,
aplica los filtros (barrios excluidos, 3+ ambientes o 70+ m2 para galpon/oficina/local, rango, descripcion por escalera/1er piso),
enriquece con subte y banderas, y agrega los nuevos a data/registros.json / dadas_de_baja.json.
Uso: python tools/actualizar.py <dir_pickles>   (remax.pkl, argenprop.pkl, ml.pkl)
"""
import json,os,pickle,re,sys,html,time,datetime,collections
from concurrent.futures import ThreadPoolExecutor
import urllib.request
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
import barrios
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode('utf-8','replace')
        except Exception as e: err=e;time.sleep(2+i*3)
    raise err
def detalle_remax(x):
    slug=x['u'].rsplit('/',1)[1]
    j=json.loads(get(f"https://api-ar.redremax.com/remaxweb-ar/api/listings/findBySlug/{slug}"))['data']
    if not j: x['_dead']=True;return ''
    return j.get('description') or ''
def detalle_ml(x):
    s=get(x['u'])
    m=re.search(r'center=(-?\d+\.\d+)%2C(-?\d+\.\d+)',s)
    if m: x['lat'],x['lon']=float(m.group(1)),float(m.group(2))
    i=s.find('ui-pdp-description__content')
    desc=html.unescape(re.sub(r'<[^>]+>',' ',s[i:i+6000].split('</p>')[0])) if i>=0 else ''
    x['_dead']=('Publicación finalizada' in s or 'Esta publicación ya no está disponible' in s or 'finalizada' in s[:200000].lower() and 'ui-pdp-title' not in s)
    return desc
def detalle_ap(x):
    s=get(x['u'])
    m=re.search(r'data-latitude="(-?\d+),(\d+)" data-longitude="(-?\d+),(\d+)"',s)
    if m: x['lat'],x['lon']=float(f"{m.group(1)}.{m.group(2)}"),float(f"{m.group(3)}.{m.group(4)}")
    return x.get('info','')
def detalle_mig(x):
    s=get(x['u'])
    m=re.search(r'Superficie cubierta</dt>\s*<dd[^>]*>(?:&nbsp;)?\s*([\d.,]+)',s)
    if m: x['m']=int(float(m.group(1).replace(',','.')))
    la=re.search(r'(-34\.\d{4,})',s);lo=re.search(r'(-58\.\d{4,})',s)
    if la and lo: x['lat'],x['lon']=float(la.group(1)),float(lo.group(1))
    return ' '.join([x.get('info') or '',desc_ld(s)])
def desc_ld(s):
    """Descripcion completa desde el JSON-LD de la pagina (el meta description viene cortado)."""
    ds=[]
    for m in re.finditer(r'"description"\s*:\s*("(?:[^"\\]|\\.)*")',s):
        try: ds.append(json.loads(m.group(1)))
        except ValueError: pass
    return html.unescape(re.sub(r'<[^>]+>',' ',max(ds,key=len))) if ds else ''
def detalle_mu(x): return ' '.join([x.get('info') or '',desc_ld(get(x['u']))])
DET={'Mudafy':detalle_mu,'Migliorisi':detalle_mig,'Remax':detalle_remax,'MercadoLibre':detalle_ml,'ArgenProp':detalle_ap}
def candidatos(raw,us,pmin=120000,pmax=230000):
    c=collections.Counter();out=[];vistos=set()
    for x in raw:
        k=C.key(x['u'])
        if k in us or k in vistos: continue
        vistos.add(k)
        c['nuevos crudos']+=1
        x['b']=C.barrio(x['b'] or x.get('slug_barrio','').replace('-',' ').title())
        if not x['a']:
            m=re.search(r'-(\d+)-ambientes?(?:--|-_)',x['u'])
            if m: x['a']=int(m.group(1))
        if x.get('vago'): c['emprendimiento/rango']+=1;continue
        g=x['t'] in C.GRANDES
        if not (C.PMIN_GRANDES if g else pmin)<=x['p']<=pmax: c['precio']+=1;continue
        if C.excluido(x['b']): c['barrio excluido']+=1;continue
        if not g and x['a']<3: c['<3 amb']+=1;continue
        if g and x['m'] and x['m']<C.M2_MIN_GRANDES: c['espacio chico (<%d m²)'%C.M2_MIN_GRANDES]+=1;continue
        out.append(x)
    return out,c
def procesar(portal,raw,us):
    cands,c=candidatos(raw,us)
    with ThreadPoolExecutor(4) as ex: descs=list(ex.map(lambda x:DET[portal](x),cands))
    ok,baja=[],[]
    for x,d in zip(cands,descs):
        if x.get('_dead'): c['publicacion finalizada']+=1;continue
        x['b']=barrios.resolver(dict(x,f=portal)) or 'Sin identificar'  # solo barrios, nunca calles
        if C.excluido(x['b']): c['barrio excluido']+=1;continue
        texto=' '.join(filter(None,[x.get('title'),x.get('info'),d]))
        if x['t'] in C.GRANDES:
            if not x['m']: x['m']=C.m2_texto(texto)
            if x['m']<C.M2_MIN_GRANDES: c['espacio chico o sin m²']+=1;continue
            mot=C.filtro_grande(x,texto)
            if mot: c[mot.split(' (')[0]]+=1;continue
        x['ag']=C.ambiente_grande(texto,x['t'],x['m'],x['a'])
        if x['t']=='Casa' and C.casa_es_ph(texto): x['t'],x['rc']='PH',True
        x['sa'],x['lv']=C.espacios(texto,x['t'],x['m'])
        pl,ev=C.planta(texto,'Casa' if x['t'] in C.GRANDES else x['t'])
        ta=C.titulo_alto(x['t'],x['u'],x.get('title'))  # solo aplica a PH
        if ta and pl!='alto': pl,ev='alto','título/URL: '+ta
        x['pl'],x['pl_ev'],x['ex']=pl,ev,C.extras(texto)
        vec,vev,luz=C.ambiente(texto,x['t']);x['vec'],x['lz']=vec,C.luz_codigo(luz)
        if vec=='si' or x['lz']=='x':
            x['motivo']='descripción: unidades arriba/abajo ('+vev+')' if vec=='si' else 'descripción: sin luz natural'
            baja.append(x);continue
        if pl=='alto':
            x['motivo']='descripción: acceso por escalera / planta alta ('+ev+')'
            baja.append(x);continue
        ok.append(x)
    c['archivados por descripcion']=len(baja);c['nuevos validos']=len(ok)
    return ok,baja,c
def finalizar(x,hoy):
    x['st'],x['sdist'],x['sname']=C.subte(x.get('lat'),x.get('lon'))
    C.flags(x)
    if x['t'] in C.GRANDES: x['rc']=False
    x['br']=bool(x['br'] or x.get('ag'))
    return {k:x.get(k) for k in ['p','t','b','a','m','d','f','u','st','sdist','sname','rc','br','dm','pl','pl_ev','ex','ag','vec','lz','sa','lv']}
if __name__=='__main__':
    D=sys.argv[1];hoy=datetime.date.today().isoformat()
    reg,baja,us=C.cargar();us={C.key(u) for u in us};nuevos=[];archivo=[]
    for portal,fn in (('Migliorisi','migliorisi.pkl'),('Mudafy','mudafy.pkl'),('Remax','remax.pkl'),('ArgenProp','argenprop.pkl'),('MercadoLibre','ml.pkl')):
        p=os.path.join(D,fn)
        if not os.path.exists(p): print(portal,'sin datos');continue
        raw=pickle.load(open(p,'rb'));ok,bj,c=procesar(portal,raw,us)
        print(portal,len(raw),dict(c),flush=True)
        nuevos+=[finalizar(x,hoy) for x in ok]
        archivo+=[dict(finalizar(x,hoy),motivo=x['motivo'],fecha=hoy) for x in bj]
        us|={C.key(x['u']) for x in ok}|{C.key(x['u']) for x in bj}
    pickle.dump((nuevos,archivo),open(os.path.join(D,'resultado.pkl'),'wb'))
    print('TOTAL nuevos',len(nuevos),'archivados',len(archivo))

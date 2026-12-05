"""Deja en el campo b solo barrios: algunos portales (sobre todo MercadoLibre) ponen ahi la calle.
Uso: python tools/barrios.py [--simular]   (corrige data/registros.json y archiva lo que cae en un barrio excluido)
"""
import json,os,re,sys,datetime,collections,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
OFICIALES=['Agronomía','Almagro','Balvanera','Barracas','Belgrano','Boedo','Caballito','Chacarita','Coghlan','Colegiales','Constitución','Flores','Floresta',
 'La Boca','Liniers','Mataderos','Monserrat','Monte Castro','Nueva Pompeya','Núñez','Palermo','Parque Avellaneda','Parque Chacabuco','Parque Chas',
 'Parque Patricios','Paternal','Puerto Madero','Recoleta','Retiro','Saavedra','San Cristóbal','San Nicolás','San Telmo','Vélez Sarsfield','Versalles',
 'Villa Crespo','Villa del Parque','Villa Devoto','Villa Gral. Mitre','Villa Lugano','Villa Luro','Villa Ortúzar','Villa Pueyrredón','Villa Real',
 'Villa Riachuelo','Villa Santa Rita','Villa Soldati','Villa Urquiza']
_OF={C.nz(b):b for b in OFICIALES}
# nombres de zona que usan los portales -> barrio oficial
_OF.update({C.nz(k):v for k,v in {'Almagro Norte':'Almagro','Almagro Sur':'Almagro','Abasto':'Balvanera','Once':'Balvanera','Barrio Norte':'Recoleta',
 'Norte':'Recoleta','Belgrano C':'Belgrano','Belgrano R':'Belgrano','Belgrano Barrancas':'Belgrano','Palermo Hollywood':'Palermo','Palermo Soho':'Palermo',
 'Palermo Viejo':'Palermo','Parque Centenario':'Caballito','Santa Rita':'Villa Santa Rita','Villa General Mitre':'Villa Gral. Mitre','La Paternal':'Paternal',
 'Boca':'La Boca','Pompeya':'Nueva Pompeya','Catalinas':'Retiro','Plaza San Martín':'Retiro','Microcentro':'San Nicolás','Centro':'San Nicolás',
 'Centro / Microcentro':'San Nicolás','Tribunales':'San Nicolás'}.items()})
def oficial(nombre): return _OF.get(C.nz(nombre or ''))
def _get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read().decode('utf-8','replace')
def _por_coordenadas(lat,lon):
    j=json.loads(_get('https://ws.usig.buenosaires.gob.ar/datos_utiles?'+urllib.parse.urlencode({'x':lon,'y':lat})).strip('()'))
    return oficial(j.get('barrio'))
def _por_direccion(texto):
    t=re.split(r'\.\s*entre\b|\||\s-\s|,',C.nz(texto))[0]
    t=re.sub(r'^(?:excelente\s+)?(?:local|oficina)(?:\s+comercial)?(?:\s+en(?:\s+venta)?(?:\s+con\s+renta)?)?\s*-?\s*','',t)
    t=re.sub(r'\s+al\s+',' ',t).strip(' .,')
    if not re.search(r'\d',t): return None
    j=json.loads(_get('https://servicios.usig.buenosaires.gob.ar/normalizar?'+urllib.parse.urlencode({'direccion':t+', caba','geocodificar':'true'})))
    ds=[d for d in j.get('direccionesNormalizadas',[]) if d.get('cod_partido')=='caba' and d.get('coordenadas')]
    # si la calle es ambigua y las opciones caen en barrios distintos, no se adivina
    bs={_por_coordenadas(d['coordenadas']['y'],d['coordenadas']['x']) for d in ds[:4]}
    return bs.pop() if len(bs)==1 else None
def resolver(x):
    """Barrio oficial del aviso x (dict con b, d, u, f y opcionalmente lat/lon), o None si no se puede saber."""
    b=oficial(x.get('b'))
    if b and C.nz(x['b'])!='congreso': return b
    try:
        if x.get('lat') is None and x.get('f')=='MercadoLibre':
            m=re.search(r'center=(-?\d+\.\d+)%2C(-?\d+\.\d+)',_get(x['u']))
            if m: x['lat'],x['lon']=float(m.group(1)),float(m.group(2))
        if x.get('lat') is not None:
            b=_por_coordenadas(x['lat'],x['lon'])
            if b: return b
    except Exception: pass
    for t in (x.get('d'),x.get('b')):
        try:
            b=_por_direccion(t or '')
            if b: return b
        except Exception: pass
    # ultimo recurso: un barrio mencionado en el link del aviso
    slug=' '+re.sub(r'[-_/]+',' ',C.nz(x.get('u','')))+' '
    hall={v for k,v in _OF.items() if f' {k} ' in slug and k not in('centro','norte','boca')}
    if len(hall)==1: return hall.pop()
    # 'Congreso' no es un barrio: la zona es mayormente Balvanera
    return 'Balvanera' if C.nz(x.get('b'))=='congreso' else None
if __name__=='__main__':
    reg,baja,_=C.cargar();hoy=datetime.date.today().isoformat()
    antes=[r['b'] for r in reg]
    with ThreadPoolExecutor(4) as ex: res=list(ex.map(lambda r:resolver(dict(r)),reg))
    quedan=[];fuera=[];sin=[]
    for r,a,b in zip(reg,antes,res):
        if not b: sin.append((a,r['d'],r['u']));r['b']='Sin identificar';quedan.append(r)
        elif C.excluido(b): r['b']=b;fuera.append(dict(r,motivo='descartado: barrio excluido (la portal informaba "%s")'%a,fecha=hoy))
        else: r['b']=b;quedan.append(r)
    cam=sum(a!=b for a,b in zip(antes,res))
    print('registros',len(reg),'->',len(quedan),'| barrio corregido',cam,'| excluidos',len(fuera),dict(collections.Counter(r['b'] for r in fuera)),'| sin identificar',len(sin))
    for s in sin: print('  ?',s)
    print('barrios finales',len({r['b'] for r in quedan}))
    if '--simular' not in sys.argv:
        ya={C.key(b['u']) for b in baja};baja+=[r for r in fuera if C.key(r['u']) not in ya]
        for n,d in (('registros.json',quedan),('dadas_de_baja.json',baja)):
            json.dump(d,open(os.path.join(C.ROOT,'data',n),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))

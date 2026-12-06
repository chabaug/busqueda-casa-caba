"""Utilidades compartidas por los scrapers: filtros, normalizacion de barrios, subte y banderas."""
import json,math,os,re,unicodedata
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(HERE)
def nz(s): return ''.join(c for c in unicodedata.normalize('NFD',s or '') if unicodedata.category(c)!='Mn').lower().strip()
EXCLUIDOS={nz(x) for x in "Liniers, Mataderos, Flores, Villa Devoto, Parque Chacabuco, Parque Avellaneda, Villa Luro, Floresta, Versalles, Barracas, Villa Lugano, Nueva Pompeya, Vélez Sarsfield, Villa Soldati, Villa Riachuelo, La Boca, Constitución, Parque Patricios, San Telmo, San Cristóbal, Villa del Parque, Villa Pueyrredón, Barrio Samore".split(', ')}
# nombre de portal (sin tildes) -> nombre canonico usado en registros.json
ALIAS={'nunez':'Núñez','agronomia':'Agronomía','villa ortuzar':'Villa Ortúzar','san nicolas':'San Nicolás','la paternal':'Paternal',
 'villa general mitre':'Villa Gral. Mitre','abasto':'Balvanera','barrio chino':'Belgrano','bajo belgrano':'Belgrano','las canitas':'Palermo',
 'pompeya':'Nueva Pompeya','boca':'La Boca','floresta norte':'Floresta','floresta sur':'Floresta','flores norte':'Flores','flores sur':'Flores','cid campeador':'Parque Chacabuco','san pedro':'Villa Devoto','centro':'San Nicolás','parque rivadavia':'Caballito','lomas de nunez':'Núñez','belgrano chico':'Belgrano','villa del parque':'Villa del Parque','caballito norte':'Caballito','caballito sur':'Caballito','belgrano c':'Belgrano C','belgrano r':'Belgrano R','belgrano':'Belgrano'}
CANON={nz(b):b for b in ['Agronomía','Almagro','Balvanera','Barrio Norte','Belgrano','Belgrano R','Boedo','Caballito','Chacarita','Coghlan','Colegiales','Congreso','Monserrat','Monte Castro','Núñez','Once','Palermo','Palermo Hollywood','Palermo Soho','Palermo Viejo','Parque Centenario','Parque Chas','Paternal','Recoleta','Retiro','Saavedra','San Nicolás','Santa Rita','Villa Crespo','Villa Gral. Mitre','Villa Ortúzar','Villa Real','Villa Santa Rita','Villa Urquiza']}
def barrio(raw):
    k=nz(raw)
    return ALIAS.get(k) or CANON.get(k) or (raw or '').strip()
def excluido(b): return nz(b) in EXCLUIDOS
_est=[(f['properties']['estacion'],f['geometry']['coordinates'][1],f['geometry']['coordinates'][0]) for f in json.load(open(os.path.join(HERE,'cache','estaciones_de_subte.geojson'),encoding='utf-8'))['features']]
def hav(la1,lo1,la2,lo2):
    R=6371000;p1,p2=math.radians(la1),math.radians(la2)
    a=math.sin((p2-p1)/2)**2+math.cos(p1)*math.cos(p2)*math.sin(math.radians(lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(a))
def subte(lat,lon):
    if lat is None or lon is None: return None,None,None
    d,n=min((hav(lat,lon,la,lo),n) for n,la,lo in _est)
    return d<=400,round(d,1),n
RC_RE=re.compile(r'\b(ph|p\.h\.|departamento|depto|dpto|dto)\b',re.I)
DM_RE=re.compile(r'refacci|a refaccionar|demoler|demolici|a reciclar|reciclar|estado de obra|a demoler',re.I)
AMPLIO_RE=re.compile(r'\bampli[oa]s?\b',re.I)
def flags(r,umbral=35.3):
    t=r.get('title') or r['d'] or ''
    r['dm']=bool(DM_RE.search(t))
    if r['t']=='Casa' and re.search(r'\b(ph|departamento|depto)\b',t,re.I) and not re.search(r'\bcasa\b',t,re.I):
        r['t']='PH';r['rc']=True
    else: r.setdefault('rc',False)
    r['br']=bool((r['m'] and r['a'] and r['m']/r['a']>=umbral) or AMPLIO_RE.search(t))
    return r
ESCALERA_RE=re.compile(r'por escalera|escalera de acceso|\b1er\.? piso|primer piso|\b1[°º] piso|(?:ph|departamento|depto|dpto)\s+(?:\w+\s+){0,3}(?:en|a)\s+planta alta',re.I)
def motivo_descripcion(txt):
    m=ESCALERA_RE.search(txt or '')
    return m.group(0).lower() if m else None
def cargar():
    reg=json.load(open(os.path.join(ROOT,'data','registros.json'),encoding='utf-8'))
    baja=json.load(open(os.path.join(ROOT,'data','dadas_de_baja.json'),encoding='utf-8'))
    return reg,baja,{a['u'] for a in reg}|{a['u'] for a in baja}
def umbral_ratio(reg):
    v=sorted(r['m']/r['a'] for r in reg if r['m'] and r['a']);return v[int(len(v)*0.75)]

def key(u):
    """Clave estable de un aviso (los slugs/dominios de MercadoLibre y ArgenProp cambian, el id no)."""
    m=re.search(r'mercadolibre\.com\.ar/MLA-?(\d+)',u)
    if m: return 'MLA'+m.group(1)
    m=re.search(r'argenprop\.com/.*--(\d+)$',u)
    if m: return 'AP'+m.group(1)
    m=re.search(r'mudafy\.com\.ar/(?:propiedad|casas|ph)/.*-(\d+)$',u)
    if m: return 'MU'+m.group(1)
    return u

# --- Clasificacion de planta (nov 2026) ---------------------------------------------------------
# Objetivo: Casa o PH al que se entra a nivel de calle. Se descarta solo lo que tiene ACCESO por escalera
# o esta ubicado en primer piso/planta alta. Un PH duplex con entrada en PB y dormitorios arriba es valido,
# igual que una PB con departamentos arriba.
_ALTO=[r'(?:se\s+)?accede\s+(?:por|mediante|a\s+traves\s+de)\s+(?:una\s+)?escalera',r'acceso\s+(?:por|mediante)\s+(?:una\s+)?escalera',
 r'escalera\s+de\s+acceso',r'accede\s+al?\s+(?:\w+\s+){0,2}piso\s+(?:por|mediante)\s+(?:una\s+)?(?:\w+\s+)?escalera',r'(?:subiendo|al\s+subir)\s+(?:por\s+)?(?:la\s+|una\s+)?escalera',r'por\s+escalera\s+(?:se\s+llega|llegamos|accedemos|independiente)',
 r'(?:ubicad[oa]|situad[oa]|ph|unidad|departamento|depto)\s+(?:\w+\s+){0,2}(?:en|al)\s+(?:el\s+)?(?:1(?:er|ro|°|º)?\.?|primer)\s+piso',
 r'(?:ph|unidad|departamento|depto)\s+(?:\w+\s+){0,3}(?:en|de)\s+planta\s+alta',r'en\s+(?:el\s+)?(?:1(?:er|ro|°|º)?\.?|primer|segundo|2(?:do|°|º))\s+piso\s+por\s+escalera',
 r'\bph\s+(?:al\s+)?(?:contrafrente|frente)?\s*(?:en\s+)?(?:1(?:er|°|º)?|primer)\s+piso',r'(?:1(?:er|ro|°|º)?\.?|primer|segundo|2(?:do|°|º))\s+piso\s+(?:por|x)\s+escalera',
 r'piso\s+(?:n(?:ro|°|º)?\.?\s*)?(?:1|2|uno|dos)\b\s+(?:por|x)\s+escalera',r'(?:ubicad[oa]|situad[oa]|ph|unidad|departamento|depto|emplazad[oa])\s+(?:\w+\s+){0,2}(?:en|al)\s+(?:el\s+)?piso\s+(?:n(?:ro|°|º)?\.?\s*)?(?:1|2|uno|dos)\b']
_PB=[r'planta\s+baja',r'\bp\.?\s?b\.?\b',r'a\s+nivel\s+(?:de\s+)?(?:la\s+)?(?:calle|vereda)',r'sin\s+escaleras?',r'(?:todo|toda)\s+en\s+una\s+planta',
 r'(?:con|tiene)\s+(?:dos|2|tres|3|\d)?\s*(?:departamentos|deptos|unidades)\s+(?:arriba|encima|en\s+planta\s+alta)',r'entrada\s+(?:independiente\s+)?(?:a\s+nivel|desde\s+la\s+calle|por\s+pasillo)',
 r'por\s+pasillo',r'al\s+fondo\s+(?:por\s+pasillo|en\s+pb)',r'primer[oa]?\s+(?:unidad\s+)?(?:al|del)\s+pasillo']
_ALTO=[re.compile(x,re.I|re.M) for x in _ALTO];_PB=[re.compile(x,re.I) for x in _PB]
_INT_ANTES=re.compile(r'(?:desde|en)\s+(?:el|la|los|las)\s+(?:living|cocina|comedor|patio|planta\s+baja|pb|hall|recibidor|lavadero|pasillo\s+interno)[^.]{0,25}$')
_INT_DESPUES=re.compile(r'^[^.]{0,15}?(?:a|al|hacia|que\s+lleva\s+a|se\s+llega\s+a)\s+(?:un|una|el|la|los|las)?\s*(?:(?:\w+\s+){0,2})?(?:nivel\s+superior|entrepiso|planta\s+(?:alta|superior)|terraza|altillo|dormitorio|segunda\s+planta|primera\s+planta|quincho|azotea|suite|escritorio|mansarda)')
def _interna(t,m):
    """Escalera interna de la unidad (living->dormitorios, cocina->terraza), no acceso desde la calle."""
    if 'piso' in m.group(0) and 'escalera' in m.group(0): return False
    return bool(_INT_ANTES.search(t[max(0,m.start()-60):m.start()]) or _INT_DESPUES.search(t[m.end():m.end()+70]) or re.search(r'escalera\s+de\s+acceso\s+a\s+(?:la\s+)?(?:planta\s+alta|terraza|altillo)',t[m.start():m.end()+40]))
def planta(texto,tipo):
    """('PB'|'alto'|'?', evidencia). Para Casa solo cuenta un acceso por escalera explicito."""
    t=nz(texto)
    def ctx(m): return re.sub(r'\s+',' ',t[max(0,m.start()-50):m.end()+50]).strip()
    ma=next((m for r in _ALTO for m in r.finditer(t) if not _interna(t,m)),None);mp=next((m for r in _PB for m in [r.search(t)] if m),None)
    alto=ma.group(0) if ma else None;pb=mp.group(0) if mp else None
    res=_planta(t,tipo,alto,pb)
    return res[0],(ctx(ma) if res[0]=='alto' and ma else ctx(mp) if res[0]=='PB' and mp else None)
def _planta(t,tipo,alto,pb):
    if tipo=='Casa':
        if alto and re.search(r'acce|escalera de acceso|subiendo|al subir',alto): return 'alto',alto
        return ('PB',pb) if pb else ('?',None)
    # acceso por escalera explicito ("piso 1 por escalera", "se accede por escalera"): gana aunque se mencione PB o
    # "entrada independiente desde la calle" (la puerta esta en la calle pero la unidad esta arriba)
    if alto and (('piso' in alto and 'escalera' in alto) or re.search(r'acce|subiendo|al subir',alto)): return 'alto',alto
    if alto and not (pb and re.search(r'entrada|acceso|ingreso',t[max(0,t.find(pb)-40):t.find(pb)+40])): return 'alto',alto
    if pb: return 'PB',pb
    return ('alto',alto) if alto else ('?',None)
_EXTRA={'patio':r'\bpatio','terraza':r'terraza','parrilla':r'parrilla','cochera':r'cochera|garage|garaje','credito':r'apto\s+cr[eé]dito|apto\s+banco',
 'sin_expensas':r'sin\s+expensas','luminoso':r'luminos','jardin':r'jard[ií]n','reciclar':r'a\s+reciclar|a\s+refaccionar|para\s+refaccionar|demoler'}
_EXTRA={k:re.compile(v,re.I) for k,v in _EXTRA.items()}
def extras(texto): return [k for k,r in _EXTRA.items() if r.search(texto or '')]

# PH con "piso 1" / "1er piso" / "planta alta" en el titulo o la URL: la unidad esta arriba.
TITULO_ALTO_RE=re.compile(r'\bpiso\s*(?:n(?:ro|°|º)?\.?\s*)?(?:1|2|uno|dos)\b|\b(?:1er|1ro|primer|2do|segundo)\s+piso\b|\b1[°º]\s*piso\b|\bph\s+(?:en\s+)?planta\s+alta\b',re.I)
def titulo_alto(tipo,*textos):
    if tipo!='PH': return None
    for x in textos:
        t=nz(x or '').replace('-',' ').replace('_',' ')
        m=TITULO_ALTO_RE.search(t)
        # 'PB y 1er piso' / 'planta baja y primer piso' = duplex que incluye la PB: no se descarta
        if m and not re.search(r'(?:\bpb|planta\s+baja)\s*(?:y|\+|/)\s*$',t[max(0,m.start()-20):m.start()]): return m.group(0)
    return None

# --- Espacios grandes para reciclar (nov 2026): galpones, oficinas, locales -----------------------------
# Buscados para convertir en vivienda con un ambiente grande (sala de ensayo / sala + living).
GRANDES=('Galpón','Oficina','Local')
M2_MIN_GRANDES=70
PMIN_GRANDES=60000
_M2_RE=re.compile(r'(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d{2,4}(?:,\d+)?)\s*(?:m2|m²|mts2?|metros\s+cuadrados|mt2)',re.I)
def m2_texto(texto):
    """Mayor superficie mencionada en el texto (m²), 0 si no hay."""
    v=[float(x.replace('.','').replace(',','.')) if re.match(r'^\d{1,3}\.\d{3}$',x) else float(x.replace(',','.')) for x in _M2_RE.findall(nz(texto))]
    v=[x for x in v if 15<=x<=5000]
    return int(max(v)) if v else 0
# Oficina en edificio, piso alto: no sirve (sin acceso a nivel de calle, vecinos encima y debajo)
OF_ALTO_RE=re.compile(r'\bsemi\s*piso\b|\bpiso\s+(?:n(?:ro|°|º)?\.?\s*)?\d{1,2}\b|\b\d{1,2}\s*(?:°|º|er|ro|do|to|vo|no|mo)\s*piso\b|\b(?:primer|segundo|tercer|cuarto|quinto|sexto|septimo|octavo|noveno|decimo)\s+piso\b|\bpiso\s+alto\b|\bplanta\s+alta\b|\btorre\b|\bentrepiso\b|\bsubsuelo\b',re.I)
NO_GRANDE_RE=re.compile(r'\bfondo\s+de\s+comercio\b|\bgaleria\b|\bcochera\b(?!.*\bgalp)|^\s*(?:venta\s+(?:de\s+)?)?(?:terreno|lote)\b(?!.*galp)',re.I)
# Un ambiente grande: planta libre, salon, nave, quincho, taller, doble altura, loft, o un ambiente de 25 m2 o mas
_AG=[r'planta\s+libre',r'\bsalon\b(?!\s+de\s+usos)',r'\bnave\b',r'\bquincho\b',r'\btaller\b',r'doble\s+altura',r'\bloft\b',r'\bsotano\b',r'gran\s+(?:ambiente|espacio|living)',
     r'(?:living|ambiente|espacio|salon|estar)(?:\s+\w+){0,3}\s+de\s+(?:2[5-9]|[3-9]\d|\d{3})\s*(?:m2|m²|mts)']
_AG=[re.compile(x,re.I) for x in _AG]
_AG_DIM=re.compile(r'(?:living|ambiente|espacio|salon|estar|comedor)(?:\s+\w+){0,3}\s+de\s+(\d+(?:[.,]\d+)?)\s*(?:m(?:ts)?\.?\s*)?x\s*(\d+(?:[.,]\d+)?)',re.I)
def ambiente_grande(texto,tipo,m=0,a=0):
    """Evidencia (str) de que hay al menos un ambiente grande, o None."""
    t=nz(texto)
    if tipo in ('Galpón','Local') and m>=M2_MIN_GRANDES: return f'{tipo.lower()} de {m} m²'
    for r in _AG:
        x=r.search(t)
        if x: return re.sub(r'\s+',' ',x.group(0))
    for x in _AG_DIM.finditer(t):
        a1,a2=(float(g.replace(',','.')) for g in x.groups())
        if 25<=a1*a2<=400: return re.sub(r'\s+',' ',x.group(0))
    if tipo=='Oficina' and m>=M2_MIN_GRANDES and (a<=2 or m/a>=30): return f'oficina de {m} m² en {a or 1} ambiente(s)'
    return None
def filtro_grande(x,texto):
    """Motivo para descartar un galpon/oficina/local, o None si sirve."""
    t=nz(' '.join(filter(None,[x.get('title'),x.get('u','').replace('-',' ')])))
    if NO_GRANDE_RE.search(t): return 'no es un espacio reciclable ('+NO_GRANDE_RE.search(t).group(0)+')'
    if x['t']=='Oficina':
        mo=OF_ALTO_RE.search(nz(texto+' '+t))
        if mo: return 'oficina en piso alto ('+mo.group(0)+')'
    pl,ev=planta(texto,'Casa')
    if pl=='alto': return 'acceso por escalera ('+ev+')'
    return None

# --- Vecinos arriba/abajo y luz natural (dic 2026) ------------------------------------------------
# Regla desde el 04/12: se descarta lo que tiene otra unidad encima o debajo, aunque sea PB. Un duplex propio vale.
# Los patrones corren sobre texto sin tildes y en minuscula, y son compatibles con JavaScript (ArgenProp se
# clasifica dentro del navegador).
VEC_SI=[r'\b(?:departamentos?|deptos?|dptos?|unidad(?:es)?|vecinos?|viviendas?|ph|local(?:es)?)\s+(?:(?:en|por)\s+)?(?:arriba|encima|debajo|abajo)\b',
 r'(?<!sin )(?<!no hay )(?<!no tiene )(?<!no posee )(?<!no es )(?<!administracion de )\bconsorcio\b',
 r'\b(?:planta baja|pb|local|unidad|oficina|galpon)\s+(?:\w+\s+){0,2}(?:de|en)\s+(?:un\s+)?edificio\b',
 r'\bedificio\s+de\s+(?:\w+\s+)?(?:\d+|dos|tres|cuatro|cinco)\s+(?:pisos|plantas|niveles)\b',
 r'\b(?:normativa|reglamento|encargado|amenities|hall de entrada)\s+del\s+edificio\b']
VEC_NO=[r'\b(?:sin|no tiene|no hay)\s+(?:nadie|vecinos?|unidad(?:es)?|departamentos?)\s+(?:ni\s+)?(?:arriba|encima|por encima)',
 r'\bnada\s+(?:ni nadie\s+)?(?:por\s+)?(?:arriba|encima)', r'\bnadie\s+(?:por\s+)?(?:arriba|encima)',
 r'\bcasa\s+(?:totalmente\s+|completamente\s+)?independiente\b', r'\blote\s+propio\b']
SIN_LUZ=r'\bsin\s+(?:ventanas?|luz\s+natural|ventilacion\s+(?:ni|e)\s+iluminacion)\b|\bno\s+(?:tiene|posee|cuenta con)\s+luz\s+natural\b'
LUZ={'patio':r'(?<!sin )\b(?:patios?|jardin)\b(?!\s+de\s+(?:comidas|infantes))','terraza':r'(?<!sin )\b(?:terrazas?|azotea)\b',
 'luminoso':r'\bluminos|\bluz\s+natural\b|\bmucha\s+luz\b'}
# En Casa/PH 'consorcio' solo no prueba que haya alguien arriba (puede ser un PH de pasillo): solo cuenta en espacios grandes
_PA=r'(?:pa\b|p\.a\b|planta\s+alta)'
VEC_SI+=[r'\b(?:una?|la)\s+(?:\w+\s+){0,2}en\s+(?:pb\b|p\.b\.|planta\s+baja)\s*(?:y|,|;)\s*(?:la\s+)?otr[ao]\s+(?:\w+\s+){0,2}en\s+(?:la\s+)?'+_PA,
 r'\b(?:2|3|4|dos|tres|cuatro)\s+(?:unidades|viviendas|casas|ph|departamentos|deptos)\b[^.]{0,50}?\b(?:otr[ao]\s+(?:\w+\s+){0,2}en\s+(?:la\s+)?'+_PA+r'|arriba\b)',
 r'\b(?:otr[ao]|segund[ao])\s+(?:casa|ph|departamento|depto|dpto|unidad|vivienda)\s+(?:\w+\s+){0,2}(?:en|de)\s+(?:la\s+)?'+_PA,
 r'\b(?:ph|departamento|depto|dpto|unidad|vivienda|casa)\s+(?:independiente\s+)?en\s+(?:la\s+)?(?:pa\b|p\.a\b)',
 r'\b(?:ph|departamento|depto|dpto|unidad|vivienda|casa)\s+de\s+arriba\b',
 r'\b(?:ph|unidades|viviendas|casas|departamentos|deptos)\b[^.()]{0,20}?\buno\s+en\s+(?:pb\b|planta\s+baja)\s*(?:y|,)?\s*(?:el\s+)?otro\s+(?:en\s+|el\s+)(?:la\s+)?'+_PA,
 r'\b'+_PA+r'\s*:?[^.]{0,60}?\botra\s+unidad\b',
 r'\b(?:\d|dos|tres)\s+abajo\s+y\s+(?:\d|dos|tres)\s+arriba\b']
# "casa" que en la descripcion se presenta como PH: no se da por hecho que no tenga vecinos
CASA_ES_PH=r'(?<!no es )(?<!no es un )(?<!sin ser )\b(?:hermoso|excelente|lindo|amplio|impecable|calido|este|venta\s+de|vendo|tipo)\s+(?:\w+\s+)?ph\b'
def casa_es_ph(texto): return bool(re.search(CASA_ES_PH,re.sub(r'\s+',' ',nz(texto))))
_VSI_CASA=[re.compile(x) for x in VEC_SI if 'consorcio' not in x]
_VSI=[re.compile(x) for x in VEC_SI];_VNO=[re.compile(x) for x in VEC_NO]
def luz_codigo(luz):
    """['patio','terraza'] -> 'pt' ('x' = el aviso dice que no tiene luz natural)."""
    return 'x' if 'sin_luz' in luz else ''.join(k[0] for k in luz)
def ambiente(texto,tipo):
    """(vec, evidencia, luz): vec 'si' (hay unidades arriba/abajo), 'no' (confirmado independiente) o None;
    luz = lista de 'patio','terraza','luminoso' mencionados, o ['sin_luz']."""
    t=re.sub(r'\s+',' ',nz(texto))
    luz=['sin_luz'] if re.search(SIN_LUZ,t) else [k for k,r in LUZ.items() if re.search(r,t)]
    def ctx(m): return t[max(0,m.start()-40):m.end()+40].strip()
    mn=next((m for r in _VNO for m in [r.search(t)] if m),None)
    if mn: return 'no',ctx(mn),luz
    ms=next((m for r in (_VSI if tipo in GRANDES else _VSI_CASA) for m in [r.search(t)] if m),None)
    if ms: return 'si',ctx(ms),luz
    return None,None,luz

# --- Sala de ensayo y living (dic 2026) -----------------------------------------------------------
# Sala: una habitacion de 20 m2 o mas ademas del living (o que el aviso hable de sala de ensayo).
SALA_MIN=20
_CUARTO=r'(living|comedor|estar|ambiente|espacio|salon|dormitorio|habitacion|cuarto|quincho|taller|sotano|playroom|escritorio|estudio|deposito)'
ROOM_DIM=r'\b'+_CUARTO+r'(?:\s+(?!(?:lote|terreno|propio|patio|terraza|jardin|fondo|casa|ph|propiedad|superficie)\b)[a-z]+){0,3}?\s*[:(\-]?\s*(?:de\s+)?(\d{1,2}(?:[.,]\d+)?)\s*(?:m(?:ts)?\.?)?\s*x\s*(\d{1,2}(?:[.,]\d+)?)'
ROOM_M2=r'\b'+_CUARTO+r'(?:\s+(?!(?:lote|terreno|propio|patio|terraza|jardin|fondo|casa|ph|propiedad|superficie)\b)[a-z]+){0,3}?\s*(?:de|:|\()\s*(\d{2,3})(?:[.,]\d+)?\s*(?:m2|m²|mts2|mts\b|metros\s+cuadrados)'
NO_CUARTO=r'aire\s+libre|descubiert|terraza|patio|lote'
SALA_RE=r'\bsala\s+de\s+(?:ensayo|grabacion|musica)\b'
LIVING_RE=r'\b(?:amplio|gran|enorme|espacioso)\s+(?:y\s+\w+\s+)?(?:living|estar|comedor)|\b(?:living|estar)(?:[\s\-/,]+(?:y\s+)?(?:comedor|cocina)){1,2}\s+(?:\w+\s+)?integrad|\bcocina\s+integrada\s+al?\s+(?:living|comedor|estar)|\bliving[\s\-/]*comedor\s+(?:muy\s+)?(?:amplio|grande|espacioso)'
def espacios(texto,tipo,m=0):
    """(evidencia de sala o None, hay living amplio/integrado)."""
    t=re.sub(r'\s+',' ',nz(texto))
    cuartos={}
    for x in re.finditer(ROOM_DIM,t):
        a=float(x.group(2).replace(',','.'))*float(x.group(3).replace(',','.'))
        if SALA_MIN<=a<=300 and not re.search(NO_CUARTO,x.group(0)): cuartos[(x.group(1),round(a))]=x.group(0)
    for x in re.finditer(ROOM_M2,t):
        a=int(x.group(2))
        if SALA_MIN<=a<=300 and not re.search(NO_CUARTO,x.group(0)): cuartos[(x.group(1),a)]=x.group(0)
    sociales=[v for (n,_),v in cuartos.items() if n in('living','comedor','estar')]
    otros=[v for (n,_),v in cuartos.items() if n not in('living','comedor','estar')]
    s=re.search(SALA_RE,t)
    sala=s.group(0) if s else (otros[0] if otros else sociales[1] if len(sociales)>1 else None)
    if not sala and tipo in('Galpón','Local') and (m or 0)>=M2_MIN_GRANDES: sala=f'{tipo.lower()} de {m} m²'
    return sala,bool(sociales or re.search(LIVING_RE,t))

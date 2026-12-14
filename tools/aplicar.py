"""Aplica el resultado de actualizar.py a data/*.json:
 - agrega los avisos nuevos a registros.json (campo n = fecha de alta, la pagina los marca como NUEVO)
 - actualiza el precio de los que cambiaron
 - pasa a dadas_de_baja.json los que ya no estan publicados (ArgenProp: ausente del relevamiento completo;
   MercadoLibre/Remax: se verifica el aviso uno por uno, porque el listado no es exhaustivo)
Uso: python tools/aplicar.py <dir_pickles>
"""
import json,os,pickle,re,sys,datetime,time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
from actualizar import get
D=sys.argv[1];hoy=datetime.date.today().isoformat();PMAX=230000
def PMINr(r): return C.PMIN_GRANDES if r['t'] in C.GRANDES else 120000
reg,baja,_=C.cargar()
nuevos,archivo=pickle.load(open(os.path.join(D,'resultado.pkl'),'rb'))
live={}
for f,fn in [('Remax','remax'),('ArgenProp','argenprop'),('MercadoLibre','ml'),('Migliorisi','migliorisi')]:
    p=os.path.join(D,fn+'.pkl')
    if os.path.exists(p): live[f]={C.key(x['u']):x for x in pickle.load(open(p,'rb'))}  # sin datos: no se da de baja nada de ese portal
def verificar(r):
    """True = sigue publicado (y devuelve precio actual), False = dado de baja, None = no se pudo saber."""
    try:
        if r['f']=='Remax':
            j=json.loads(get("https://api-ar.redremax.com/remaxweb-ar/api/listings/findBySlug/"+r['u'].rsplit('/',1)[1])).get('data')
            if not j: return False,None
            return (j.get('listingStatus') or {}).get('value')=='active',int(j.get('price') or 0)
        s=get(r['u'])
        if re.search(r'Publicaci.n (?:finalizada|pausada)|ya no est. disponible',s): return False,None
        p=re.search(r'"currency_id":"USD"[^}]*?"price":\s*(\d+)|"price":\s*(\d+)[^}]*?"currency_id":"USD"',s)
        return True,int(next(g for g in p.groups() if g)) if p else None
    except Exception as e:
        if 'HTTP Error 404' in str(e) or 'HTTP Error 410' in str(e): return False,None
        return None,None
ausentes=[r for r in reg if r['f'] in live and r['f']!='Migliorisi' and C.key(r['u']) not in live[r['f']]]
con_check=[r for r in ausentes if r['f']!='ArgenProp']
with ThreadPoolExecutor(4) as ex: res=list(ex.map(verificar,con_check))
estado={C.key(r['u']):v for r,v in zip(con_check,res)}
quedan=[];bajas=[];cambios=0;dudosos=0
for r in reg:
    f=r['f'];k=C.key(r['u'])
    if f in live and k in live[f]:
        p=live[f][k]['p']
        if p!=r['p'] and PMINr(r)<=p<=PMAX: r['p']=p;cambios+=1
        quedan.append(r);continue
    if f=='ArgenProp' and f in live: bajas.append(dict(r,motivo='baja (ya no figura en el relevamiento)',fecha=hoy));continue
    if k in estado:
        vivo,precio=estado[k]
        if vivo is None: dudosos+=1;quedan.append(r);continue
        if vivo and (precio is None or PMINr(r)<=precio<=PMAX):
            if precio and precio!=r['p']: r['p']=precio;cambios+=1
            quedan.append(r);continue
        bajas.append(dict(r,motivo='baja (validado)' if not vivo else 'baja (precio fuera de rango)',fecha=hoy));continue
    quedan.append(r)
for x in nuevos: x['n']=hoy
registros=quedan+nuevos
conocidas={C.key(b['u']) for b in baja}
baja_total=baja+[b for b in bajas+archivo if C.key(b['u']) not in conocidas]
json.dump(registros,open(os.path.join(C.ROOT,'data','registros.json'),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
json.dump(baja_total,open(os.path.join(C.ROOT,'data','dadas_de_baja.json'),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print('registros',len(reg),'->',len(registros),'| nuevos',len(nuevos),'| bajas',len(bajas),'| archivados por descripcion',len(archivo),'| precio actualizado',cambios,'| sin poder verificar (se dejan)',dudosos)

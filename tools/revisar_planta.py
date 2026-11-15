"""Re-revisa la planta de los avisos YA cargados con el clasificador actual (common.planta + common.titulo_alto)
y archiva los que resultan en primer piso / acceso por escalera.

Uso:
  python tools/revisar_planta.py detectar <dir>     -> <dir>/revision_planta.json (ML, Remax, Mudafy por HTTP + titulo/URL de todos)
  python tools/revisar_planta.py archivar <dir> [ap_alto.txt]
      archiva lo detectado + los ids de ArgenProp listados en ap_alto.txt ("<id>|<evidencia>" por linea;
      ArgenProp bloquea el detalle por HTTP, se revisa desde el navegador)
"""
import json,os,sys,datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
from actualizar import detalle_ml,detalle_remax,get
import re,html

def detalle_mu(x):
    s=get(x['u'])
    return html.unescape((re.search(r'name="description" content="([^"]*)',s) or [0,''])[1])
DET={'MercadoLibre':detalle_ml,'Remax':detalle_remax,'Mudafy':detalle_mu}

def revisar(r):
    ta=C.titulo_alto(r['t'],r['u'],r['d'])
    if ta: return 'título/URL: '+ta
    if r['f'] not in DET: return None
    try: d=DET[r['f']](dict(r))
    except Exception: return None
    pl,ev=C.planta(d,r['t'])
    return ev if pl=='alto' else None

if __name__=='__main__':
    modo,D=sys.argv[1],sys.argv[2]
    reg,baja,_=C.cargar()
    if modo=='detectar':
        with ThreadPoolExecutor(6) as ex: res=list(ex.map(revisar,reg))
        out={r['u']:ev for r,ev in zip(reg,res) if ev}
        json.dump(out,open(os.path.join(D,'revision_planta.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=0)
        print('revisados',len(reg),'a archivar',len(out))
    else:
        det=json.load(open(os.path.join(D,'revision_planta.json'),encoding='utf-8'))
        if len(sys.argv)>3:
            for l in open(sys.argv[3],encoding='utf-8'):
                if '|' not in l: continue
                i,ev=l.strip().split('|',1)
                for r in reg:
                    if C.key(r['u'])=='AP'+i: det.setdefault(r['u'],ev)
        hoy=datetime.date.today().isoformat()
        quedan=[r for r in reg if r['u'] not in det]
        nuevas=[dict(r,motivo='descripción: acceso por escalera / planta alta ('+det[r['u']]+')',fecha=hoy) for r in reg if r['u'] in det]
        json.dump(quedan,open(os.path.join(C.ROOT,'data','registros.json'),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
        json.dump(baja+nuevas,open(os.path.join(C.ROOT,'data','dadas_de_baja.json'),'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
        print('registros',len(reg),'->',len(quedan),'| archivados',len(nuevas))

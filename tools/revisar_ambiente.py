"""Relee la descripcion de los avisos cargados (portales que responden por HTTP) y guarda vecinos/luz.
Uso: python tools/revisar_ambiente.py <dir>   -> <dir>/ambiente.json {url: {texto}}  (se puede cortar y retomar)
ArgenProp y Remax bloquean el detalle por HTTP: se clasifican desde el navegador.
"""
import json,os,re,sys,html
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
from actualizar import detalle_ml,get,desc_ld
def limpio(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
def texto(r):
    try:
        if r['f']=='MercadoLibre': return limpio(detalle_ml(dict(r)))
        if r['f'] in('ArgenProp','Remax'): return None
        s=get(r['u'])
        m=re.search(r'class="section-description[^"]*"[^>]*>(.{0,8000}?)</section>',s,re.S)
        if m: return limpio(m.group(1))
        m=re.search(r'(?:name="description"|property="og:description")\s+content="([^"]*)',s)
        corto=limpio(m.group(1)) if m else ''
        largo=limpio(desc_ld(s))
        return largo if len(largo)>len(corto) else corto
    except Exception: return None
if __name__=='__main__':
    out=os.path.join(sys.argv[1],'ambiente.json')
    done=json.load(open(out,encoding='utf-8')) if os.path.exists(out) else {}
    reg=C.cargar()[0];pend=[r for r in reg if r['u'] not in done and r['f'] not in('ArgenProp','Remax')]
    with ThreadPoolExecutor(4) as ex:
        for i in range(0,len(pend),100):
            lote=pend[i:i+100]
            for r,t in zip(lote,ex.map(texto,lote)):
                if t: done[r['u']]=t
            json.dump(done,open(out,'w',encoding='utf-8'),ensure_ascii=False)
            print(i+len(lote),'/',len(pend),'con texto',len(done),flush=True)

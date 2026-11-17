"""Recorre MercadoLibre Inmuebles (Casas y PH, CABA, USD 120k-230k) por franjas de precio (ML corta a ~42 paginas)."""
import urllib.request,re,html,time
TIPOS={'casas':'Casa','ph':'PH','galpones':'Galpón','oficinas':'Oficina','locales':'Local'}
GRANDES={'galpones','oficinas','locales'}
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def get(u,tries=3):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode('utf-8','replace')
        except Exception as e:
            err=e;time.sleep(2+i*3)
    raise err
def parse(s,tipo):
    out=[]
    for blk in s.split('<li class="ui-search-layout__item')[1:]:
        a=re.search(r'class="poly-component__title"[^>]*>(.*?)</a>',blk,re.S);h=re.search(r'href="(https://[^"]*?/MLA-?\d+[^"#]*)',blk)
        if not a or not h: continue
        u=re.sub(r'\?.*','',h.group(1))
        pr=re.search(r'aria-label="(\d+) d.lares"',blk)
        if not pr: continue
        attrs=[html.unescape(x) for x in re.findall(r'poly-attributes_list__item[^>]*>(.*?)</li>',blk,re.S)]
        amb=next((re.search(r'(\d+)',x).group(1) for x in attrs if 'amb' in x),None)
        mm=next((re.findall(r'\d+',x) for x in attrs if 'm²' in x or 'm\xb2' in x),None)
        loc=html.unescape((re.search(r'poly-component__location">(.*?)</span>',blk,re.S) or [0,''])[1])
        parts=[x.strip() for x in loc.split(',')]
        out.append(dict(p=int(pr.group(1)),t=TIPOS[tipo],b=parts[-2] if len(parts)>=2 else '',a=int(amb) if amb else 0,
            m=int(mm[-1]) if mm else 0,d=parts[0].title() if parts else '',f='MercadoLibre',u=u,title=html.unescape(a.group(1)).strip(),
            vago=bool(re.search(r'\d\s*a\s*\d',' '.join(attrs)) or 'Desde' in blk[:blk.find('poly-component__location')])))
    return out
def fetch(pmin=120000,pmax=230000,paso=10000,workers=4,pmin_grandes=60000):
    res=[]
    for tipo in TIPOS:
        for lo,hi in [(x,min(x+paso,pmax)) for x in range(pmin_grandes if tipo in GRANDES else pmin,pmax,paso)]:
            base=f"https://inmuebles.mercadolibre.com.ar/{tipo}/venta/capital-federal/%s_PriceRange_{lo}USD-{hi}USD_NoIndex_True"
            s=get(base%'');tot=int((re.findall(r'([\d.]+) resultados',s) or ['0'])[0].replace('.',''))
            page=parse(s,tipo)
            offs=list(range(49,min(tot,2000)+1,48))
            with ThreadPoolExecutor(workers) as ex:
                for pg in ex.map(lambda o:parse(get(base%f'_Desde_{o}'),tipo),offs): page+=pg
            print(tipo,lo,hi,'total',tot,'leidos',len(page),flush=True)
            res+=page
    return res
if __name__=='__main__':
    import pickle,sys
    r=fetch();pickle.dump(r,open(sys.argv[1],'wb'));print(len(r),r[0])

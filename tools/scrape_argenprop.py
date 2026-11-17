"""Recorre los listados de ArgenProp (CABA): Casas y PH USD 120k-230k, y galpones/oficinas/locales USD 60k-230k. Devuelve registros crudos."""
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
    for blk in s.split('<div class="listing__item')[1:]:
        m=re.search(r'href="(/[^"]+--(\d+))"',blk)
        if not m: continue
        pr=re.search(r'card__currency">(\w+)</span>\s*([\d.]+)',blk)
        if not pr or pr.group(1)!='USD': continue
        addr=html.unescape((re.search(r'card__address[^>]*>\s*(.*?)\s*</p>',blk,re.S) or [0,''])[1]).strip()
        title=html.unescape((re.search(r'card__title">(.*?)</h2>',blk,re.S) or [0,''])[1]).strip()
        info=html.unescape((re.search(r'card__info\s*">\s*(.*?)\s*</p>',blk,re.S) or [0,''])[1]).strip()
        feats=' | '.join(html.unescape(x).strip() for x in re.findall(r'<li>\s*<i class="basico1-icon-[^"]+"></i>\s*<span>\s*(.*?)\s*</span>',blk,re.S))
        mm=re.search(r'([\d.,]+)\s*m²\s*cubie',feats);mt=re.search(r'([\d.,]+)\s*m²\s*tot',feats);am=re.search(r'(\d+)\s*ambiente',feats)
        slug=m.group(1);bar=re.search(r'/(?:casa|ph|departamento|galpon|oficina|local)[a-z-]*-en-venta-en-(.+?)-(?:\d+-ambientes?|\d+-ambiente|monoambiente)?--\d+',slug)
        out.append(dict(p=int(pr.group(2).replace('.','')),t=TIPOS[tipo],
            b=addr.split(',')[-1].replace('Barrio','').strip() if ',' in addr else (bar.group(1).replace('-',' ').title() if bar else ''),
            a=int(am.group(1)) if am else 0,m=int(float((mm or mt).group(1).replace('.','').replace(',','.'))) if (mm or mt) else 0,
            d=addr,f='ArgenProp',u='https://www.argenprop.com'+slug,title=title,info=info,slug_barrio=bar.group(1) if bar else ''))
    return out
def fetch(pmin=120000,pmax=230000,paso=10000,workers=3,pmin_grandes=60000):
    """ArgenProp corta en la pagina 99: se recorre por franjas de precio para que cada una entre en ese limite."""
    res=[]
    for tipo in TIPOS:
        for lo in range(pmin_grandes if tipo in GRANDES else pmin,pmax,paso):
            hi=min(lo+paso,pmax)
            base=f"https://www.argenprop.com/{tipo}/venta/capital-federal/dolares-{lo}-{hi}"
            s=get(base);ns=[int(x) for x in re.findall(r'\?pagina-(\d+)',s)];n=max(ns) if ns else 1
            page=parse(s,tipo)
            with ThreadPoolExecutor(workers) as ex:
                for pg in ex.map(lambda p:parse(get(f"{base}?pagina-{p}"),tipo),range(2,n+1)): page+=pg
            tot=int((re.findall(r'([\d.]+)\s+(?:Casas|Ph|Galpones|Oficinas|Locales)',s) or ['0'])[0].replace('.',''))
            print(tipo,lo,hi,'paginas',n,'avisos',len(page),'(portal dice',tot,')',flush=True)
            res+=page
    return res
if __name__=='__main__':
    import pickle,sys
    r=fetch();pickle.dump(r,open(sys.argv[1],'wb'));print(len(r),r[0])

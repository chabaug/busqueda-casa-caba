"""Mudafy (CABA): casas y PH en venta. Listado para URLs/barrio, detalle (meta description) para precio, ambientes, m2 y coordenadas."""
import urllib.request,re,html,time,sys,os
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common as C
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode('utf-8','replace')
        except Exception as e: err=e;time.sleep(2+i*3)
    raise err
def listado():
    res={}
    for cat,tipo in (('casas','Casa'),('ph','PH')):
        p=1
        while p<40:
            s=get(f"https://mudafy.com.ar/venta/{cat}/caba"+(f"?page={p}" if p>1 else ""))
            new=0
            for m in re.finditer(r'<a href="(/(?:casas|ph)/([^"]+-en-venta-\d+))"[^>]*class="flex flex-col flex-1[^"]*"><h2[^>]*>(.*?)</h2><h3[^>]*>(.*?)</h3>',s):
                u='https://mudafy.com.ar/propiedad/'+m.group(2)
                if u in res: continue
                new+=1;h2=html.unescape(m.group(3))
                bar=re.sub(r'^.*?en venta\W*','',h2).split(',')[0].strip()
                res[u]=dict(t=tipo,b=bar,d=html.unescape(m.group(4)).strip(),u=u,f='Mudafy')
            if not new: break
            p+=1
    return list(res.values())
def detalle(x):
    s=get(x['u'])
    d=html.unescape((re.search(r'name="description" content="([^"]*)',s) or [0,''])[1])
    t=html.unescape((re.search(r'<title>([^<]*)',s) or [0,''])[1])
    pr=re.search(r'USD\s*([\d.]+)',t+' '+d);am=re.search(r'(\d+) ambiente',t+' '+d);mm=re.search(r'(\d+)\s*m²',d)
    la=re.search(r'"(?:latitude|lat)":\s*(-?\d+\.\d+)',s);lo=re.search(r'"(?:longitude|lng|lon)":\s*(-?\d+\.\d+)',s)
    x.update(p=int(pr.group(1).replace('.','')) if pr else 0,a=int(am.group(1)) if am else 0,m=int(mm.group(1)) if mm else 0,title=t,info=d)
    if la and lo: x['lat'],x['lon']=float(la.group(1)),float(lo.group(1))
    return x
def fetch():
    L=[x for x in listado() if not C.excluido(C.barrio(x['b']))]
    with ThreadPoolExecutor(4) as ex: return list(ex.map(detalle,L))
if __name__=='__main__':
    import pickle
    r=fetch();pickle.dump(r,open(sys.argv[1],'wb'));print(len(r),r[0])

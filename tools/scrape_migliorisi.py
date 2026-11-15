"""Migliorisi (inmobiliaria propia): casas y departamentos tipo casa en venta. Listado de 12 por pagina."""
import urllib.request,re,html,time
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read().decode('utf-8','replace')
        except Exception as e: err=e;time.sleep(2+i*3)
    raise err
def fetch():
    res={}
    for cat,tipo in (('casas','Casa'),('departamentostipocasa','PH')):
        p=1
        while p<60:
            s=get(f"https://www.migliorisi.com.ar/listado-de-propiedades/venta/{cat}/{p}")
            blks=s.split('class="col-sm-3 hlisting"')[1:]
            if not blks: break
            new=0
            for b in blks:
                h=re.search(r'href="(/propiedad/ver/[^"]+)"',b);pr=re.search(r'U\$S\s*([\d.]+)',b);t=re.search(r'<h2 class="adr">(.*?)</h2>',b,re.S)
                if not h or not pr or not t: continue
                u='https://www.migliorisi.com.ar'+h.group(1)
                if u in res: continue
                new+=1;title=html.unescape(t.group(1)).strip()
                am=re.search(r'de (\d+) ambiente',title);bar=re.search(r'en Venta en ([^.]+)$',title)
                res[u]=dict(p=int(pr.group(1).replace('.','')),t=tipo,b=bar.group(1).strip() if bar else '',a=int(am.group(1)) if am else 0,m=0,
                    d=title.split('.')[0].title(),f='Migliorisi',u=u,title=title,info=html.unescape((re.search(r'description">(.*?)</p>',b,re.S) or [0,''])[1]))
            if not new: break
            p+=1
    return list(res.values())
if __name__=='__main__':
    import pickle,sys
    r=fetch();pickle.dump(r,open(sys.argv[1],'wb'));print(len(r),r[0])

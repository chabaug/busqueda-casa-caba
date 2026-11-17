"""Trae avisos de Remax (API publica) en CABA, USD 120k-230k, tipo casa/PH. Devuelve registros crudos."""
import json,urllib.request
B="https://api-ar.redremax.com/remaxweb-ar/api/listings/findAllWithEntrepreneurships"
TIPOS={'casa':'Casa','casa_duplex':'Casa','casa_triplex':'Casa','ph':'PH','galpon':'Galpón','deposito':'Galpón','oficina':'Oficina','local':'Local'}
GRANDES={'Galpón','Oficina','Local'}
def fetch(pmin=60000,pmax=230000,pmin_casas=120000):
    out=[];p=0
    while True:
        d=json.load(urllib.request.urlopen(B+f"?page={p}&pageSize=500&in=operationId:1&gte=price:{pmin}&lte=price:{pmax}&in=currencyId:1",timeout=90))['data']
        out+=d['data'];p+=1
        if p>=d['totalPages']:break
    res=[]
    for x in out:
        if 'Capital Federal' not in (x.get('geoLabel') or ''): continue
        t=TIPOS.get(x['type']['value'])
        if not t or not x.get('location'): continue
        if t not in GRANDES and x['price']<pmin_casas: continue
        lon,lat=x['location']['coordinates']
        res.append(dict(p=int(x['price']),t=t,b=x['geoLabel'].split(',')[0].strip(),a=x.get('totalRooms') or 0,
            m=round(x.get('dimensionTotalBuilt') or x.get('dimensionCovered') or 0),d=x.get('displayAddress') or x.get('title') or '',
            f='Remax',u=f"https://www.remax.com.ar/listings/{x['slug']}",lat=lat,lon=lon,title=x.get('title','')))
    return res
if __name__=='__main__':
    import pickle,sys
    r=fetch();print(len(r));print(r[0])
    if len(sys.argv)>1: pickle.dump(r,open(sys.argv[1],'wb'))

import re,unicodedata,collections
def nz(s): return ''.join(c for c in unicodedata.normalize('NFD',s or '') if unicodedata.category(c)!='Mn').lower().strip()
STOP={'avenida','av','calle','pasaje','pje','al','de','del','la','las','los','doctor','dr','general','gral','coronel','cnel','ingeniero','ing','presidente','pres','teniente','tte','almirante','almte','capitan','cap','libertador','santa','san','y','e','ph','piso','pb','depto','dto','comuna'}
def addr_key(d):
    """(street tokens, number) or None. Titles (no digits / long text) are rejected."""
    if not d or len(d)>45: return None
    s=nz(d).split(',')[0]; s=re.sub(r'\([^)]*\)','',s)  # ArgenProp agrega ', Barrio' al final
    s=re.sub(r'\b(entre|esq|esquina|piso|pb|depto|dto)\b.*$','',s)
    m=re.findall(r'\d{2,5}',s)
    if not m: return None
    num=int(m[-1])
    street=re.sub(r'[\d.,]+',' ',s); street=re.sub(r'[^a-z ]',' ',street)
    toks=[t for t in street.split() if t not in STOP and len(t)>1]
    if not toks: return None
    return (' '.join(sorted(toks)),num)
def ok_pair(a,b,tier):
    if a['f']==b['f']: return False
    if tier==1:
        if abs(a['p']-b['p'])>0.04*max(a['p'],b['p']): return False
        if a['m'] and b['m'] and abs(a['m']-b['m'])>0.12*max(a['m'],b['m']): return False
        if a['a'] and b['a'] and abs(a['a']-b['a'])>1: return False
        return True
    # tier 2: no usable address on one side -> exact fingerprint
    return a['b']==b['b'] and a['p']==b['p'] and a['m'] and a['m']==b['m'] and a['a']==b['a']
def group(recs,verbose=False):
    n=len(recs);parent=list(range(n));members={i:{i} for i in range(n)}
    def find(x):
        while parent[x]!=x: parent[x]=parent[parent[x]];x=parent[x]
        return x
    def try_union(i,j,tier):
        ri,rj=find(i),find(j)
        if ri==rj: return False
        portals_i={recs[k]['f'] for k in members[ri]};portals_j={recs[k]['f'] for k in members[rj]}
        if portals_i&portals_j and tier!=3: return False
        parent[rj]=ri;members[ri]|=members.pop(rj);return True
    keys=[addr_key(r['d']) for r in recs]
    # tier 1: same street tokens, number within same hundred block (+-1 block tolerance handled by |diff|<=60)
    bystreet=collections.defaultdict(list)
    for i,k in enumerate(keys):
        if k: bystreet[k[0]].append(i)
    t1=0
    for st,idx in bystreet.items():
        for x in range(len(idx)):
            for y in range(x+1,len(idx)):
                i,j=idx[x],idx[y]
                if abs(keys[i][1]-keys[j][1])<=60 and ok_pair(recs[i],recs[j],1):
                    if try_union(i,j,1): t1+=1
    # tier 2
    fp=collections.defaultdict(list)
    for i,r in enumerate(recs):
        if r['m'] and r['a']: fp[(r['b'],r['p'],r['m'],r['a'])].append(i)
    t2=0
    for idx in fp.values():
        if len(idx)<2 or len(idx)>4: continue
        for x in range(len(idx)):
            for y in range(x+1,len(idx)):
                i,j=idx[x],idx[y]
                if (keys[i] is None or keys[j] is None) and ok_pair(recs[i],recs[j],2):
                    if try_union(i,j,2): t2+=1
    # tier 3: repetidos del MISMO portal (reposts): misma calle y numero exactos, mismo m2 y ambientes, precio casi igual
    t3=0
    for st,idx in bystreet.items():
        for x in range(len(idx)):
            for y in range(x+1,len(idx)):
                i,j=idx[x],idx[y]
                a,b=recs[i],recs[j]
                if a['f']!=b['f'] or keys[i][1]!=keys[j][1]: continue
                if not(a['m'] and b['m'] and a['a']==b['a']): continue
                if abs(a['m']-b['m'])>0.03*max(a['m'],b['m']): continue
                if abs(a['p']-b['p'])>0.02*max(a['p'],b['p']): continue
                if try_union(i,j,3): t3+=1
    # tier 4: misma calle y numero exactos + mismos m2 (+-3%), aunque el precio difiera (hasta 25%: baja de precio, distinto portal o repost)
    t4=0
    for st,idx in bystreet.items():
        for x in range(len(idx)):
            for y in range(x+1,len(idx)):
                i,j=idx[x],idx[y];a,b=recs[i],recs[j]
                if keys[i][1]!=keys[j][1] or not(a['m'] and b['m']): continue
                if abs(a['m']-b['m'])>0.03*max(a['m'],b['m']): continue
                if abs(a['p']-b['p'])>0.25*max(a['p'],b['p']): continue
                if a['b']!=b['b'] and not(a['f']!=b['f']): continue
                if try_union(i,j,3): t4+=1
    # tier 5: misma calle y numero, mismo precio (+-1%) y mismos ambientes en portales distintos (los m2 suelen venir como cubiertos vs totales)
    t5=0
    for st,idx in bystreet.items():
        for x in range(len(idx)):
            for y in range(x+1,len(idx)):
                i,j=idx[x],idx[y];a,b=recs[i],recs[j]
                if keys[i][1]!=keys[j][1] or a['f']==b['f'] or not(a['a'] and a['a']==b['a']): continue
                if abs(a['p']-b['p'])>0.01*max(a['p'],b['p']): continue
                if try_union(i,j,5): t5+=1
    if verbose: print('tier1 unions',t1,'tier2 unions',t2,'tier3 (mismo portal) unions',t3)
    groups=collections.defaultdict(list)
    for i in range(n): groups[find(i)].append(i)
    return list(groups.values())

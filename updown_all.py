"""전국에서 번호가 이어지는 하천 지점의 짝을 모으고, 사이에 있는 하수처리장이 내보내는 총인에 따라 아래가 얼마나 높은지 세어 data/updown_all.json에 적는다.

    python updown_all.py net.pkl adm.geojson ww.json <earth-recovery 폴더>
net.pkl은 물환경 수질측정망(공공데이터포털 15111319)을 지점과 달마다 한 줄로 편 표, adm.geojson은 vuski/admdongkor의 행정동 경계,
ww.json은 OpenStreetMap의 man_made=wastewater_plant(Overpass 응답)이다. 짝과 묶음을 정하는 규칙은 결과를 보기 전에 정했다. numpy와 pandas가 필요하다.
"""
import sys,json,re,math
sys.path.insert(0,sys.argv[4])
import numpy as np,pandas as pd,build
from build_region import place
rng=np.random.default_rng(1)
km=lambda a,b:math.hypot((a[0]-b[0])*111,(a[1]-b[1])*89)
# 읍면동 경계
G={}
for f in json.load(open(sys.argv[2],encoding='utf-8'))['features']:
    p=f['properties'];g=f['geometry'];polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
    G.setdefault(place(p['sidonm'],p['sggnm']),[]).append((p['adm_nm'].split()[-1],[np.array(q[0]) for q in polys]))
def near(pt,polys):
    y,x=pt;d=9e9
    for q in polys:
        X,Y=q[:,0],q[:,1];X2,Y2=np.roll(X,-1),np.roll(Y,-1)
        with np.errstate(all='ignore'): c=((Y>y)!=(Y2>y))&(x<(X2-X)*(y-Y)/(Y2-Y)+X)
        if c.sum()%2: return 0
        d=min(d,np.hypot((X-x)*89,(Y-y)*111).min())
    return d
W=[(e.get('center',e)['lat'],e.get('center',e)['lon'],e['tags'].get('name','')) for e in json.load(open(sys.argv[3],encoding='utf-8'))['elements']]
base=lambda s:re.sub(r'\d|제|·.*|동$|읍$|면$|리$','',s)
plants=[];lost=[]
old={}
for y in(2020,2021,2023,2024):
    for d in build.rows(y): old.setdefault(build.key(d),[]).append(d['addr'])
for d in build.rows(2025):
    if d['out']<5000: continue
    a=re.sub(r'[(),]',' ',d['addr']).split();sido=a[0] if a else '';gu=place(sido,' '.join(a[1:3])) if len(a)>1 else ''
    if gu not in G: gu=next((k for k in (f"{build.SHORT.get(d['sido'],d['sido'][:2])} {d['gu']}",) if k in G),None)
    if not gu: lost.append(d['name']);continue
    a=a+[t for x in old.get(build.key(d),[]) for t in re.sub(r'[(),]',' ',x).split()]
    gus=[g for g in {gu,*(place(x.split()[0],' '.join(x.split()[1:3])) for x in old.get(build.key(d),[]) if len(x.split())>1)} if g in G]
    dong=[q for t in a[1:] if re.search(r'(읍|면|동|가)$',t) and len(t)>1 for g in gus for n,q in G[g] if n==t or (base(n)==base(t) and len(base(t))>1)]
    core=build.key(d)[2]
    c=[w for w in W if dong and min(near(w[:2],q) for q in dong)<=1.5]
    named=[w for w in W if w[2] and len(core)>1 and core[:2] in w[2] and min(near(w[:2],q) for g in gus for _,q in G[g])<=1.5]
    pick=named if named else c
    if pick and max(km(pick[0],w) for w in pick)<1.5: plants.append(dict(d,lat=pick[0][0],lon=pick[0][1],how='name' if named else 'dong'))
    else: lost.append((d['name'],len(pick)))
print('처리장',len(plants),'못 찾음',len(lost),pd.Series([p['how'] for p in plants]).value_counts().to_dict())
r=pd.read_pickle(sys.argv[1])
for c in('tp','tn','flow'): r[c]=pd.to_numeric(r[c],errors='coerce')
r=r[(r.type!='호소')&r.year.between(2021,2025)];r['name']=r.name.str.replace(r'<[^>]+>|\s*\(\d{4}\)','',regex=True).str.strip()
S=r.groupby('no').agg(name=('name','last'),lat=('lat','last'),lon=('lon','last')).astype({'lat':float,'lon':float})
st={}
for no,s in S.iterrows():
    m=re.match(r'^(\D+?)(\d+)$',s['name'])
    if m: st.setdefault((m[1],no[:2]),{})[int(m[2])]=(no,s.lat,s.lon)
V={k:{i:g.set_index(['year','month'])[i][lambda x:x>0] for i in('tp','tn')} for k,g in r.drop_duplicates(['no','year','month']).groupby('no')}
rows=[]
for (n,b),d in st.items():
    ks=sorted(d)
    for i,j in zip(ks,ks[1:]):
        if j!=i+1: continue
        u,v=d[i],d[j];L=km(u[1:],v[1:])
        if L>25 or L<.3: continue
        P=[p for p in plants if km((p['lat'],p['lon']),u[1:])+km((p['lat'],p['lon']),v[1:])<=max(1.25*L,L+2)]
        o={'river':n,'i':i,'up':u[0],'down':v[0],'L':round(L,1),'np':len(P),'plants':','.join(p['name'] for p in P),'zone':''.join(sorted({p['zone'] for p in P})),'out':sum(p['out'] for p in P)}
        o['etp']=sum(p['out']*p['tp'] for p in P)/o['out'] if P else np.nan
        ok=True
        for it in('tp','tn'):
            x=pd.concat([V[u[0]][it],V[v[0]][it]],axis=1,join='inner')
            if len(x)<36: ok=False;break
            o[it+'u'],o[it+'d']=x.iloc[:,0].mean(),x.iloc[:,1].mean()
        if ok: rows.append(o)
T=pd.DataFrame(rows);T['d']=T.tpd-T.tpu;T['lr']=np.log(T.tpd/T.tpu);T['ln']=np.log(T.tnd/T.tnu)
T['g']=np.select([T.np==0,T.etp<=.1,T.etp<=.2],['없음','0.1이하','0.1~0.2'],'0.2초과')
out={'groups':{}}
for g,t in T.groupby('g'):
    out['groups'][g]=[len(t),round(float(t.d.median()),3),int((t.d>0).sum())]
a,b=T[T.g=='0.2초과'].d.values,T[T.g=='0.1이하'].d.values
z=[np.median(rng.choice(a,len(a)))-np.median(rng.choice(b,len(b))) for _ in range(4000)]
out['diff']=[round(float(np.median(a)-np.median(b)),3),*(round(float(x),3) for x in np.percentile(z,[2.5,97.5]))]
P=T[T.np>0].sort_values('d',ascending=False)
out['pairs']=[[r.river,int(r.i),r.plants,round(r.etp,3),round(r.tpu,3),round(r.tpd,3)] for r in P.itertuples()]
json.dump(out,open('data/updown_all.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print(out['groups'],out['diff'])

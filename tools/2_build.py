import csv,json,math,re,collections,time
import pyarrow.parquet as pq,pyarrow.compute as pc,pyarrow as pa,shapely
from shapely.strtree import STRtree
from shapely.geometry import Point,LineString
KX=111320*math.cos(math.radians(40.73));KY=110950;OX,OY=-73.97,40.73
xy=lambda lon,lat:((lon-OX)*KX,(lat-OY)*KY)
ll=lambda x,y:(round(y/KY+OY,6),round(x/KX+OX,6))
def geo(b):
    g=shapely.from_wkb(b); return shapely.transform(g,lambda a:(a-[OX,OY])*[KX,KY])
R=lambda f:csv.DictReader(open('gtfs/'+f,encoding='utf-8-sig'))
cx=json.load(open('data/stations.json')); st={i['id']:i for c in cx for i in c['stations']}
cid=collections.defaultdict(collections.Counter)
for e in json.load(open('data/entrances.json')):
    for i in e['gtfs_stop_id'].split(';'): cid[i.strip()][e['complex_id']]+=1
ncx=[]
for c in cx:
    by=collections.defaultdict(list)
    for i in c['stations']: by[cid[i['id']].most_common(1)[0][0] if cid[i['id']] else None].append(i)
    if None in by and len(by)>1:
        x=by.pop(None);by[next(iter(by))]+=x
    if len({z['name'] for z in c['stations']})==1: by={0:c['stations']}
    if len(by)>1: print('split by MTA complex:',[[z['name'] for z in y] for y in by.values()])
    ncx+=[dict(stations=y) for y in by.values()]
print('complexes',len(cx),'->',len(ncx));cx=ncx
# --- direction of travel at each platform id, from track shapes
trips={t['trip_id']:t for t in R('trips.txt')}
shp=collections.defaultdict(list)
for r in R('shapes.txt'): shp[r['shape_id']].append((int(r['shape_pt_sequence']),*xy(float(r['shape_pt_lon']),float(r['shape_pt_lat']))))
L={k:LineString([p[1:] for p in sorted(v)]) for k,v in shp.items() if len(v)>1}
seen=set();tan=collections.defaultdict(list)
for r in R('stop_times.txt'):
    t=trips[r['trip_id']];k=(t['shape_id'],r['stop_id'])
    if k in seen or t['shape_id'] not in L: continue
    seen.add(k);s=st[r['stop_id'][:-1]];l=L[t['shape_id']];d=l.project(Point(xy(s['lon'],s['lat'])))
    a=l.interpolate(max(0,d-60));b=l.interpolate(min(l.length,d+60));dx,dy=b.x-a.x,b.y-a.y;n=math.hypot(dx,dy)
    if n: tan[r['stop_id']].append((dx/n,dy/n,t['route_id']))
bad=[k for k,v in tan.items() if any(v[0][0]*x+v[0][1]*y<.5 for x,y,_ in v)]
print('direction ids',len(tan),'inconsistent between routes:',bad)
# --- platforms
T=pq.read_table('data/inf_nyc.parquet');T=T.filter(pc.equal(T['class'],'platform'))
P=[]
for r in T.to_pylist():
    t=dict(r['source_tags'] or [])
    if (t.get('network') in('NYC Subway','Staten Island Railway') or(t.get('subway')=='yes' and t.get('network')!='PATH')):
        P.append(dict(g=geo(r['geometry']),lv=r['level'],name=(r['names'] or {}).get('primary') or '',dest=t.get('destination')))
routes=lambda n:set(re.findall(r'\b[A-Z0-9]\b',m.group(1))) if (m:=re.search(r'\(([^)]*)\)',n)) else set()
own=collections.defaultdict(list)
for p in P:
    q=[]
    for i,s in st.items():
        d=p['g'].distance(Point(xy(s['lon'],s['lat'])))
        if d<140:
            rs={x[0] for v in s['platforms'].values() for x in v};al=0;c=list(p['g'].minimum_rotated_rectangle.exterior.coords) if p['g'].geom_type=='Polygon' else list(p['g'].coords)*2
            e=max(zip(c,c[1:]),key=lambda z:math.dist(*z));u=((e[1][0]-e[0][0]),(e[1][1]-e[0][1]));n=math.hypot(*u) or 1;u=(u[0]/n,u[1]/n)
            tv=[t for D in 'NS' for t in tan.get(i+D,[])]
            al=max((abs(t[0]*u[0]+t[1]*u[1]) for t in tv),default=0)
            rn=routes(p['name']);q.append((d+(0 if not rn or rn&rs else 300)+(1-al)*120,i,u,al))
    if q:
        b=min(q);p['ax']=b[2]
        if b[0]<200:own[b[1]].append(p)
print('platforms',len(P),'assigned',sum(map(len,own.values())),'stations with none',[ (i,st[i]['name']) for i in st if i not in own])
# --- streets
S=pq.read_table('data/seg_nyc.parquet');S=S.filter(pc.equal(S['subtype'],'road'))
W={'Street':'St','Avenue':'Av','Boulevard':'Blvd','Place':'Pl','Road':'Rd','Square':'Sq','Parkway':'Pkwy','Drive':'Dr','West':'W','East':'E','North':'N','South':'S','Lane':'Ln','Court':'Ct','Plaza':'Plz'}
def ab(n):
    n=re.sub(r'\b(\d+)(st|nd|rd|th)\b',r'\1',n)
    if n in('Avenue of the Americas','6th Avenue'):n='6 Avenue'
    w=n.split();return ' '.join(W.get(x,x) if (i==0 or i==len(w)-1 or x in('Street','Avenue')) and not(i==0 and len(w)<3 and x not in('West','East')) else x for i,x in enumerate(w))
OKC={'residential','primary','secondary','tertiary','unclassified','living_street','trunk','pedestrian'}
seg=[];node=collections.defaultdict(set);steps=[]
for r in S.to_pylist():
    n=(r['names'] or {}).get('primary')
    if r['class']=='steps': steps.append(geo(r['geometry']))
    elif n and r['class'] in OKC:
        g=geo(r['geometry']);a=ab(n);seg.append((g,a))
        for c in g.coords:node[(round(c[0]),round(c[1]))].add(a)
tree=STRtree([s[0] for s in seg]);X=[(k,sorted(v)) for k,v in node.items() if len(v)>1];xt=STRtree([Point(k) for k,_ in X]);stt=STRtree(steps)
def brg(pt,name):
    b=min((seg[j] for j in tree.query(Point(pt).buffer(60)) if seg[j][1]==name),key=lambda s:s[0].distance(Point(pt)),default=None)
    if not b:return None
    d=b[0].project(Point(pt));a=b[0].interpolate(max(0,d-25));c=b[0].interpolate(min(b[0].length,d+25));v=(c.x-a.x,c.y-a.y);n=math.hypot(*v) or 1;return(v[0]/n,v[1]/n)
def corner(x,y):
    p=Point(x,y);near=sorted((X[j] for j in xt.query(p.buffer(130))),key=lambda k:math.dist(k[0],(x,y)))
    if not near:
        z=[seg[j] for j in tree.query(p.buffer(150))];return (min(z,key=lambda s:s[0].distance(p))[1] if z else 'Street exit'),''
    # nearest intersection, but on a street the entrance is actually beside
    side=sorted({(round(min(s[0].distance(p) for s in [q for q in (seg[j] for j in tree.query(p.buffer(60))) if q[1]==n]),1),n) for n in {seg[j][1] for j in tree.query(p.buffer(60))}})
    k=min(near,key=lambda k:math.dist(k[0],(x,y))+(0 if side and side[0][1] in k[1] else 60));ns=k[1]
    if side: ns=sorted(ns,key=lambda n:next((d for d,m in side if m==n),99))
    ns=ns[:2];d=math.dist(k[0],(x,y));vs=[brg(k[0],n) for n in ns]
    if d>65 or None in vs:return f'{ns[0]} near {ns[1]}',''
    i=0 if abs(vs[0][1])>abs(vs[1][1]) else 1;n=vs[i];n=n if n[1]>0 else(-n[0],-n[1]);e=vs[1-i];e=e if e[0]>0 else(-e[0],-e[1])
    det=n[0]*e[1]-n[1]*e[0]
    if abs(det)<.5:return f'{ns[i]} & {ns[1-i]}',''
    dx,dy=x-k[0][0],y-k[0][1];cn=(dx*e[1]-dy*e[0])/det;ce=(n[0]*dy-n[1]*dx)/det
    return f'{ns[i]} & {ns[1-i]}',('N' if cn>0 else 'S')+('E' if ce>0 else 'W')
ent=collections.defaultdict(list)
for e in json.load(open('data/entrances.json')):
    x,y=xy(float(e['entrance_longitude']),float(e['entrance_latitude']))
    ids=[i.strip() for i in e['gtfs_stop_id'].split(';')];c,q=corner(x,y)
    ent[ids[0] if ids[0] in st else next(i for i in ids if i in st)].append([round(y/KY+OY,6),round(x/KX+OX,6),c,q,e['entrance_type'],(1 if e['entry_allowed']=='YES' else 0)+(2 if e['exit_allowed']=='YES' else 0)])
out=[]
for c in cx:
    o=[]
    for s in c['stations']:
        i=s['id'];pl=[];ps=own.get(i,[])
        for p in ps:
            g=p['g'].simplify(1.2);co=g.exterior.coords if g.geom_type=='Polygon' else g.coords
            sp=[ll(*steps[j].centroid.coords[0]) for j in stt.query(p['g'].buffer(4)) if steps[j].centroid.within(p['g'].buffer(4))]
            pl.append(dict(p=[ll(*q) for q in co],l=None if p['lv'] is None else p['lv'],d=p['dest'],s=sp))
        dr=[]
        for D in 'NS':
            for k,w in s['platforms'].get(D,{}).items():
                v=[t for t in tan.get(i+D,[]) if t[2]==k]
                if not v: continue
                m=(sum(t[0] for t in v),sum(t[1] for t in v));n=math.hypot(*m)
                if n<.5*len(v): print('WARN route reverses',i,D,k);continue
                m=(m[0]/n,m[1]/n)
                if ps:
                    b=max(ps,key=lambda p:p['g'].area)['ax'];z=b[0]*m[0]+b[1]*m[1]
                    if abs(z)>.75:m=(b[0]*(1 if z>0 else-1),b[1]*(1 if z>0 else-1))
                r=k[:-1] if k in('6X','7X','FX') else k
                e=next((q for q in dr if q['r']==r and q['d']==D),None)
                if e: e['to']=list(dict.fromkeys(e['to']+w['to']))[:3];continue
                dr.append(dict(r=r,d=D,to=w['to'],nx=w['next'],v=[round(m[0],3),round(m[1],3)]))
        o.append(dict(id=i,n=s['name'],at=[s['lat'],s['lon']],dir=dr,pl=pl,ex=ent.get(i,[])))
    out.append(o)
NM={'GS':'S','FS':'S','H':'S','SI':'SIR'}
col={r['route_id']:'#'+(r['route_color'] or '808183') for r in R('routes.txt')}
sibs=0;idx=[];shards=collections.defaultdict(dict);N=24
for n,c in enumerate(out):
    for s in c:
        if not s['pl']:
            q=[z for z in c if z is not s and z['pl'] and math.dist(xy(*z['at'][::-1]),xy(*s['at'][::-1]))<60]
            if q: s['pl']=q[0]['pl'];sibs+=1
    pts=[Point(xy(e[1],e[0])) for s in c for e in s['ex']]+[Point(xy(s['at'][1],s['at'][0])) for s in c]
    hull=shapely.MultiPoint(pts).convex_hull.buffer(140);str_=[]
    for j in tree.query(hull):
        g=seg[j][0].intersection(hull).simplify(1.5)
        for q in getattr(g,'geoms',[g]):
            if q.geom_type=='LineString' and q.length>15: str_.append([seg[j][1],[ll(*z) for z in q.coords]])
    names=list(dict.fromkeys(s['n'] for s in c))
    idx.append([n,' / '.join(names),round(sum(s['at'][0] for s in c)/len(c),5),round(sum(s['at'][1] for s in c)/len(c),5),sorted({d['r'] for s in c for d in s['dir']})])
    shards[n%N][n]=dict(s=c,st=str_)
for k,v in shards.items(): json.dump(v,open(f'site/data/st{k:02d}.json','w'),separators=(',',':'))
json.dump(dict(stations=idx,colors=col,names=NM,shards=N),open('site/data/index.json','w'),separators=(',',':'))
print('sibling platforms used',sibs,'still none',[s['n'] for c in out for s in c if not s['pl']])
CAT={'hotel':'Hotel','lodging':'Hotel','inn':'Hotel','resort':'Hotel','bed_and_breakfast':'Hotel','museum':'Museum','park':'Park','hospital':'Hospital','college_university':'College','library':'Library','department_store':'Store','shopping_mall':'Mall','courthouse':'Courthouse','performing_arts_venue':'Venue','music_venue':'Venue','stadium_arena':'Arena','theatre_venue':'Theater','movie_theater':'Cinema','monument':'Landmark','historic_site':'Landmark','train_station':'Train station','public_plaza':'Plaza','zoo':'Zoo','aquarium':'Aquarium','garden':'Garden','beach':'Beach','bridge':'Bridge','convention_center':'Venue','comedy_club':'Venue'}
sp=STRtree([Point(xy(s['lon'],s['lat'])) for s in st.values()])
PT=pq.read_table('data/pl2.parquet');PT=PT.filter(pc.and_(pc.greater(PT['confidence'],.9),pc.is_in(PT['basic_category'],value_set=pa.array(list(CAT)))))
pls={}
for r in PT.to_pylist():
    nm=(r['names'] or {}).get('primary');g=shapely.from_wkb(r['geometry']);p=Point(xy(g.x,g.y))
    if nm and len(nm)<70 and len(sp.query(p.buffer(600))):
        ad=((r['addresses'] or [{}])[0].get('freeform') or '')[:40];pls.setdefault((nm.lower(),round(g.x,3),round(g.y,3)),[nm,CAT[r['basic_category']],ad,round(g.y,5),round(g.x,5)])
json.dump(list(pls.values()),open('site/data/places.json','w'),separators=(',',':'),ensure_ascii=False)
I={}
for k,v in X:
    if len(sp.query(Point(k).buffer(400))): I.setdefault(tuple(v[:2]),[' & '.join(v[:2]),*[round(z,5) for z in ll(*k)]])
json.dump(list(I.values()),open('site/data/corners.json','w'),separators=(',',':'),ensure_ascii=False)
print('places',len(pls),'corners',len(I),[p for p in pls.values() if 'Martinique' in p[0]])
print('Bway/32',I.get(('Broadway','W 32 St')))

import csv,json,collections
g='gtfs/'
R=lambda f:csv.DictReader(open(g+f,encoding='utf-8-sig'))
stops={s['stop_id']:s for s in R('stops.txt')}
trips={t['trip_id']:t for t in R('trips.txt')}
seq=collections.defaultdict(list)
for r in R('stop_times.txt'): seq[r['trip_id']].append((int(r['stop_sequence']),r['stop_id']))
pl=collections.defaultdict(lambda:collections.defaultdict(lambda:[collections.Counter(),collections.Counter()]))
for t,s in seq.items():
    s.sort(); tr=trips[t]
    for i,(_,p) in enumerate(s):
        c=pl[p][tr['route_id']]
        c[0][stops[s[-1][1]]['stop_name']]+=1
        if i+1<len(s): c[1][stops[s[i+1][1]]['stop_name']]+=1
par={k:v for k,v in stops.items() if v['location_type']=='1'}
f={k:k for k in par}
def find(x):
    while f[x]!=x:x=f[x]
    return x
for t in R('transfers.txt'):
    a,b=t['from_stop_id'],t['to_stop_id']
    if a in f and b in f:f[find(a)]=find(b)
cx=collections.defaultdict(list)
for k in par:cx[find(k)].append(k)
out=[]
for root,ids in cx.items():
    out.append(dict(id=root,stations=[dict(id=i,name=par[i]['stop_name'],lat=float(par[i]['stop_lat']),lon=float(par[i]['stop_lon']),
      platforms={d:{r:dict(to=[x for x,_ in c[0].most_common(3)],next=[x for x,_ in c[1].most_common(2)]) for r,c in sorted(pl[i+d].items())} for d in 'NS' if i+d in pl}) for i in ids]))
json.dump(out,open('data/stations.json','w'),separators=(',',':'))
print(len(par),'stations',len(out),'complexes')
for c in out:
    if any(s['id'] in('D17','R17') for s in c['stations']):print(json.dumps(c,indent=1))

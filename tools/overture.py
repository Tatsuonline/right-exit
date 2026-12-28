import pyarrow.parquet as pq, pyarrow.fs as fs, pyarrow as pa, sys, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
theme,typ,out=sys.argv[1:4]; X0,Y0,X1,Y1=map(float,sys.argv[4:8]); cols=sys.argv[8].split(',')
rel=re.findall(r'<Prefix>release/([^</]+)',urllib.request.urlopen('https://overturemaps-us-west-2.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/').read().decode())[-1]
kw={}
if os.environ.get('HTTPS_PROXY'):kw['proxy_options']=os.environ['HTTPS_PROXY']
if os.environ.get('SSL_CERT_FILE'):kw['tls_ca_file_path']=os.environ['SSL_CERT_FILE']
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',request_timeout=30,connect_timeout=15,**kw)
t=time.time()
files=[f for f in s3.get_file_info(fs.FileSelector(f'overturemaps-us-west-2/release/{rel}/theme={theme}/type={typ}/')) if f.size]
print(rel,len(files),'files',flush=True)
def foot(f):
    p=pq.ParquetFile(s3.open_input_file(f.path)); m=p.metadata; hit=[]
    ix={m.schema.column(i).path:i for i in range(m.num_columns)}
    for g in range(m.num_row_groups):
        r=m.row_group(g); S=lambda c:r.column(ix[c]).statistics
        if S('bbox.xmin').min<=X1 and S('bbox.xmax').max>=X0 and S('bbox.ymin').min<=Y1 and S('bbox.ymax').max>=Y0: hit.append(g)
    return f.path,hit
with ThreadPoolExecutor(24) as ex: hits=[h for h in ex.map(foot,files) if h[1]]
print('row groups',sum(len(h[1]) for h in hits),round(time.time()-t),'s',flush=True)
import pyarrow.compute as pc
def rd(a):
    path,g=a; p=pq.ParquetFile(s3.open_input_file(path),pre_buffer=True); T=p.read_row_group(g,columns=[c for c in cols if c in p.schema_arrow.names]+['bbox'])
    b=T['bbox'].combine_chunks(); b=b.chunk(0) if isinstance(b,pa.ChunkedArray) else b
    f=lambda n:b.field(n)
    return T.filter(pc.and_(pc.and_(pc.less_equal(f('xmin'),X1),pc.greater_equal(f('xmax'),X0)),pc.and_(pc.less_equal(f('ymin'),Y1),pc.greater_equal(f('ymax'),Y0))))
with ThreadPoolExecutor(6) as ex: T=pa.concat_tables(list(ex.map(rd,[(p,g) for p,gs in hits for g in gs])),promote_options='default')
pq.write_table(T,out); print(T.num_rows,'rows',round(time.time()-t),'s')

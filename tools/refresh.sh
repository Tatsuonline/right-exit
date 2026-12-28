#!/bin/sh
# Rebuild site/data from source. Needs python3, curl, unzip and network access.
set -e
cd "$(dirname "$0")/.."
mkdir -p data gtfs
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip -q install pyarrow shapely
N="-74.26 40.49 -73.69 40.92"
curl -fsS -o data/gtfs_subway.zip https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip &
p0=$!
curl -fsS -o data/entrances.json 'https://data.ny.gov/resource/i9wp-a4ja.json?$limit=5000' &
p1=$!
.venv/bin/python tools/overture.py transportation segment data/seg_nyc.parquet $N geometry,names,subtype,class &
p2=$!
.venv/bin/python tools/overture.py base infrastructure data/inf_nyc.parquet $N geometry,names,subtype,class,level,source_tags &
p3=$!
.venv/bin/python tools/overture.py places place data/pl2.parquet $N geometry,names,basic_category,taxonomy,confidence,addresses &
p4=$!
for p in $p0 $p1 $p2 $p3 $p4; do wait "$p"; done
unzip -oq data/gtfs_subway.zip -d gtfs
.venv/bin/python tools/1_stations.py
.venv/bin/python tools/2_build.py
python3 tools/3_sw.py

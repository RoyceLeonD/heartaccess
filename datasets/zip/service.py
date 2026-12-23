"""Keep only area boundaries, label positions, state projection and place names."""
import csv
import gzip
import json
import math
import re
from pathlib import Path

from services.validation.files import check


def vector(value, n):
    check(len(value) == n and all(isinstance(x, (float, int)) and math.isfinite(x) for x in value),
          'Invalid projection or label')
    return value


def boundary(path):
    check(isinstance(path, str) and re.fullmatch(r'M[0-9MZ,. -]*Z', path), 'Unexpected map path')
    return path


def project(source: Path, target: Path):
    """A readable, aggregate-only map table. Drop lat/lon and all unused attributes."""
    def read(name):
        return json.loads(gzip.decompress((source/(name+'.bin')).read_bytes()))
    labels = json.loads((source/'labels.json').read_text())
    states, national = read('states'), read('us')
    check(states.keys() == national.keys() == labels.keys() and len(labels) == 51, 'Missing state')
    target.mkdir(parents=True, exist_ok=True)
    places = {(s,z): (city,county) for z,s,city,county,*_ in read('places')}
    outline = {}
    for st, (name, projection, outline_path, _) in states.items():
        check(re.fullmatch('[A-Z]{2}',st) and name == national[st][0], st)
        outline[st] = dict(state_name=name, label=vector(labels[st],2),
                           projection=vector(projection,4), national_path=boundary(national[st][1]),
                           state_path=boundary(outline_path))
        with (target/(st+'.tsv')).open('w', newline='') as f:
            w = csv.writer(f,delimiter='\t',lineterminator='\n')
            w.writerow(['zcta','place','county','label_x','label_y','boundary_path'])
            for z,(path,x,y) in read(st).items():
                check(re.fullmatch('[0-9]{5}',z),z)
                city,county = places.pop((st,z))
                check(not any('@' in v or '\n' in v for v in [city,county]), z)
                w.writerow([z, city, county, *vector([x,y],2), boundary(path)])
    check(not places, 'Place outside map')
    (target/'states.json').write_text(json.dumps(outline,ensure_ascii=False,indent=2)+'\n')


def build(source: Path, target: Path):
    def write(name, obj):
        data = json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
        (target/(name+'.bin')).write_bytes(gzip.compress(data,6,mtime=0))
    target.mkdir(exist_ok=True,parents=True)
    outline = json.loads((source/'states.json').read_text())
    states, national, labels, places = {}, {}, {}, []
    for st, row in outline.items():
        check(re.fullmatch('[A-Z]{2}',st), st)
        states[st] = [row['state_name'], vector(row['projection'],4), boundary(row['state_path'])]
        national[st] = [row['state_name'],boundary(row['national_path'])]
        labels[st] = vector(row['label'],2)
        areas = {}
        with (source/(st+'.tsv')).open() as f:
            reader=csv.reader(f,delimiter='\t')
            check(next(reader)==['zcta','place','county','label_x','label_y','boundary_path'],st)
            for z,city,county,x,y,path in reader:
                check(re.fullmatch('[0-9]{5}',z) and z not in areas, (st,z))
                areas[z] = [boundary(path), *vector([float(x),float(y)],2)]
                places.append([z,st,city,county,None,None])
        write(st,areas)
    write('states',states)
    write('us',national)
    write('places',places)
    (target/'labels.json').write_text(json.dumps(labels))
    return {(s,z) for z,s,*_ in places}

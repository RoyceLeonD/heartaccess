"""Materialize the original flat module names for the study's pinned research scripts."""
import argparse
import shutil
from pathlib import Path

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('workspace',type=Path)
args=parser.parse_args()
dest=args.workspace.resolve()/'nat/src'
dest.mkdir(exist_ok=True,parents=True)
paths=[root/p for p in ('datasets/roads','datasets/clinics','datasets/housing','datasets/parcels',
                        'datasets/access','datasets/lookups','services/geography','services/statistics',
                        'services/validation','services/routing')]
omit={'__init__.py','schema.py','service.py','repository.py','freeze.py','build.py','migrate.py',
      'roundtrip.py','files.py','compare_grid.py'}
selected={}
for folder in paths:
    for f in folder.iterdir():
        if f.name in omit or f.suffix not in ('.py','.hpp','.cpp','.json'):
            continue
        if f.name=='grid.py' and folder.name=='geography':
            continue
        if f.name in selected:
            raise ValueError(f.name)
        selected[f.name]=f
for name,f in selected.items():
    target=dest/name
    if target.exists() and target.read_bytes()!=f.read_bytes():
        raise SystemExit(f'Use a fresh workspace. Existing file differs at {target}')
for name,f in selected.items():
    shutil.copyfile(f,dest/name)
print('Prepared',len(selected),'research modules')

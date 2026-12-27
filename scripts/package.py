"""Produce a reproducible, checksummed static release from the verified web build only."""
import hashlib
import json
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
site = root/'build/site'
dest = root/'build/release'
dest.mkdir(parents=True,exist_ok=True)
paths=sorted(f for f in site.rglob('*') if f.is_file())
if site/'index.html' not in paths or site/'data/manifest.json' not in paths:
    raise SystemExit('Missing static build')
meta=json.loads((site/'data/manifest.json').read_text())
version=meta['snapshot'].replace('-', '.')
if version != (root/'releases/active').read_text().strip():
    raise SystemExit('Build the active release before packaging')
manifest=json.loads((root/'releases'/version/'manifest.json').read_text())
if meta['version'] != manifest['lookup_id']:
    raise SystemExit('Build and release lookup IDs differ')
path = dest/f'HeartAccess-{version}.zip'
with zipfile.ZipFile(path,'w') as out:
    for f in paths:
        if f.is_symlink() or (f not in (site/'HeartAccess-data.zip', site/'blog/virginia-heart-care/study.zip') and f != site/'_headers' and f.suffix not in {'.md','.png','.svg','.js','.html','.css','.csv','.json','.bin','.txt','.xml'}):
            raise SystemExit('Unexpected file: '+f.name)
        entry=zipfile.ZipInfo(str(f.relative_to(site)), (1980,1,1,0,0,0))
        entry.external_attr=0o100644 << 16
        out.writestr(entry,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
with zipfile.ZipFile(path) as z:
    if z.testzip() is not None:
        raise SystemExit('Invalid ZIP')
with path.open('rb') as f:
    checksum=hashlib.file_digest(f,'sha256').hexdigest()
(dest/'SHA256SUMS').write_text(f'{checksum}  {path.name}\n')
print(path.name,len(paths),'entries',checksum)


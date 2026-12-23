import csv,requests,concurrent.futures as cf,sys,json,pathlib
rows=list(csv.DictReader(open('atlas/registry/US-parcel-sources.csv')))
rows+=[{} for _ in range(1000)]
for item in pathlib.Path("nat/meta").glob("*.item"):
 r=json.loads(item.read_text());rows[int(item.stem)]=dict(url=r["url"],state="ext",county="")

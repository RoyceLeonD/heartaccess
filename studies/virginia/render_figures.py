"""Regenerate four figures in PNG and SVG from the supplied tables. Run with Python 3, numpy, pandas and matplotlib."""
from pathlib import Path
import pandas as pd, os
import matplotlib
matplotlib.use("Agg")
os.chdir(Path(__file__).resolve().parent)
area=pd.read_csv('data/origins.csv',dtype={'zcta':str}).set_index('zcta')
maps=pd.read_csv('data/maps.csv',dtype={'zcta':str})
pop=pd.read_csv('data/population.csv',dtype={'area':str}).set_index('area')
Path('art').mkdir(exist_ok=True)
import io, numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'svg.fonttype':'none','axes.unicode_minus':False})
ink,grey,teal,red,line,paper='#142F41','#4D6572','#046F68','#B34122','#D5DFDE','#FCFBF6'
art={}
def sheet(num,topic,title,deck):
    f=plt.figure(figsize=(12,7.65),facecolor=paper)
    def put(x,y,s,size=11,c=ink,w='normal',ha='left',family='DejaVu Sans'):
        return f.text(x,y,s,fontsize=size,color=c,weight=w,ha=ha,va='center',family=family)
    put(.052,.943,'HeartAccess    /    VIRGINIA                                     '+topic.upper(),11,teal,'bold')
    put(.948,.943,'FIELD NOTES    /    '+num,10,grey,'bold','right')
    f.add_artist(mpl.lines.Line2D([.052,.948],[.909,.909],transform=f.transFigure,color=ink,lw=1))
    put(.052,.843,title,25,ink,'normal','left','DejaVu Serif')
    put(.052,.778,deck,12,grey)
    return f,put
def publish(f,put,name,foot,source):
    f.add_artist(mpl.lines.Line2D([.052,.948],[.120,.120],transform=f.transFigure,color=line,lw=1))
    put(.052,.085,foot,10,ink)
    put(.052,.046,source,9.5,grey)
    for ext in ['png','svg']:
        buf=io.BytesIO()
        f.savefig(buf,dpi=200,format=ext,facecolor=paper)
        art[name+'.'+ext]=buf.getvalue()
    plt.show()
    plt.close(f)
def line_at(f,x1,x2,y,color,width):
    f.add_artist(mpl.lines.Line2D([x1,x2],[y,y],transform=f.transFigure,color=color,lw=width,solid_capstyle='butt'))
f,put=sheet('01','The starting point','Who falls outside the drive estimate?','Share without both routes in the selected blocks. Each row counts a different thing.')
put(.052,.68,'WHAT WE COUNT',10,grey,'bold')
put(.313,.68,'MISSING SHARE',10,grey,'bold')
put(.946,.68,'MISSING / TOTAL',10,grey,'bold','right')
for j,(k,label) in enumerate([('blocks','Blocks with housing'),('units','Housing units'),('people','Residents in those blocks')]):
    y=.601-.162*j
    put(.052,y-.021,label,12,ink,'bold')
    for i,(g,col) in enumerate([('Rural',red),('Urban',teal)]):
        yy=y-i*.048
        total=pop.at[g,k];miss=pop.at[g,'miss_'+k];frac=miss/total
        put(.313,yy,g,11,col,'bold')
        line_at(f,.385,.72,yy,line,8)
        line_at(f,.385,.385+.335*frac,yy,col,8)
        put(.794,yy,f'{frac:.2%}',11,ink,'bold','right')
        put(.947,yy,f'{miss:,} / {total:,}',11,ink,'normal','right')
publish(f,put,'01-people','Residents are Census 2020 counts in blocks with housing. These figures do not measure patients or searches.',
        'Source   /   U.S. Census Bureau, 2020 block attributes via TIGER/Line 2025   •   HeartAccess, 10 selected Virginia ZIP areas')
f,put=sheet('02','Starting points','The same ZIP area, a different denominator','Monterey, Virginia  ·  Median one-way time to a listed adult congenital heart clinic.')
for x,n,tot,med,label in [(.052,247,974,88.73,'Census housing units'),(.53,36,43,90.905,'Screened parcel records')]:
    put(x,.664,label,15,ink,'bold')
    put(x,.523,f'{med:.1f} min',31,ink,'normal','left','DejaVu Serif')
    line_at(f,x,x+.405,.409,line,20);line_at(f,x,x+.405*n/tot,.409,teal,20)
    put(x,.335,f'{n:,} of {tot:,} with routes',13,teal,'bold')
    put(x,.268,f'{n/tot:.1%} of this source had both drives.',11,grey)
put(.052,.165,'A nearly identical drive time can come from a much smaller set of starting points.',13,ink,'bold')
publish(f,put,'02-monterey','The 43 parcel records are a screened subset. Their coverage rate cannot stand in for the share of homes reached.',
        'Source   /   HeartAccess, December 23, 2026   •   ZIP Code Tabulation Area 24465   •   Census housing and Virginia parcel data')
f,put=sheet('03','Travel times','The destination changes the trip','Median minutes from routed housing units. The right column shows how much housing contributed.')
ds=area.sort_values(['group','median_clinic_minutes'],ascending=[False,True])
put(.052,.692,'AREA',10,grey,'bold');put(.296,.692,'●  Listed clinic',10,teal,'bold');put(.476,.692,'◆  Accredited site',10,red,'bold')
put(.946,.692,'ROUTED / HOUSING',10,grey,'bold','right')
for i,(z,r) in enumerate(ds.iterrows()):
    y=.64-.046*i-(.024 if i>3 else 0)
    if i==4:line_at(f,.052,.948,y+.034,line,1)
    put(.052,y,('Urban' if i<4 else 'Rural'),10,grey);put(.12,y,r.place,11,ink,'bold')
    a=.30+.41*r.median_clinic_minutes/220;b=.30+.41*r.median_accredited_minutes/220
    line_at(f,a,b,y,'#B3C6CA',2)
    for x,v,mark,c,shift,ha in [(a,r.median_clinic_minutes,'o',teal,-.012,'right'),(b,r.median_accredited_minutes,'D',red,.012,'left')]:
        f.add_artist(mpl.lines.Line2D([x],[y],marker=mark,ms=7,mec=paper,mew=.6,color=c,transform=f.transFigure))
        put(x+shift,y,f'{v:.1f}',10,c,'bold',ha)
    put(.946,y,f'{r.paired_units:,} / {r.housing_units:,}',11,ink,'normal','right')
publish(f,put,'03-destinations','Listed locations include satellites. The second destination uses only the locations explicitly marked accredited by ACHA.',
        'Source   /   HeartAccess, December 23, 2026   •   Housing-weighted one-way minutes   •   Selected areas only')
f,put=sheet('04','Search visibility','One location, two ways to ask','Richmond 23220   /   First three Google Maps cards in one signed-in desktop session.')
for j,(phrase,title) in enumerate([('cardiologist','Cardiologist'),('adult congenital heart disease clinic','Adult congenital heart disease clinic')]):
    x=.052+.464*j
    put(x,.678,title,14,teal,'bold')
    put(x,.631,'near Richmond, VA 23220',11,grey)
    for i,r in enumerate(maps[(maps.zcta=='23220')&(maps.phrase==phrase)].itertuples()):
        y=.541-i*.137
        put(x,y,f'{i+1:02d}',11,grey,'bold')
        put(x+.042,y,r.result,12,ink,'bold')
        put(x+.042,y-.05,r.street,11,red if r.same_street_as_modal_listed else grey)
        if i<2:line_at(f,x,x+.414,y-.087,line,.8)
put(.052,.165,'417 N 11th St matches the listed VCU address. The result names a physician.',12,ink,'bold')
publish(f,put,'04-richmond-search','The searches specified a place. Personalization, date and location can change results. A street match cannot confirm an appointment.',
        'Source   /   Google Maps, December 2026 session   •   ACHA directory snapshot, December 19, 2026   •   VCU Health')

for k,blob in art.items():
    (Path("art")/k).write_bytes(blob)

"""Build this dated three-page research brief and four standalone charts from aggregate tables."""
from pathlib import Path
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import fitz
import math
D=Path(__file__).parent
base=Path('/usr/share/fonts/truetype/artifacts')
for family,doc,default in [('Text','dm-sans/DMSans_400Regular','Helvetica'),('Bold','dm-sans/DMSans_700Bold','Helvetica-Bold'),('Serif','lora/Lora_400Regular','Times-Roman'),('Mono','dm-mono/DMMono_400Regular','Courier')]:
    f=base/(doc+'.ttf')
    if f.exists():pm.registerFont(TTFont(family,str(f)))
    else:pm.registerFont(pm.Font(family,default,'WinAnsiEncoding'))
a=pd.read_csv(D/'data/areas.csv',dtype={'zcta':str})
r=a.query("group=='Rural'").sort_values('pct_units_missing',ascending=False)
u=a.query("group=='Urban'").sort_values('zcta')
g=pd.read_csv(D/'data/groups.csv').set_index('group')
q=pd.read_csv(D/'data/scenarios.csv')
assert (r.pct_units_missing>r.pct_blocks_missing).all()
assert g.at['Rural','missing_units']==3664 and g.at['Urban','missing_units']==196
src='https://github.com/RoyceLeonD/heartaccess/blob/271f3a20c808a885da4dad0ae1a7502cbbd7d11e/'
h2='https://data.census.gov/table/DECENNIALDHC2020.H2?g=860XX00US'+','.join(sorted(a.zcta))
defs='https://www2.census.gov/geo/pdfs/maps-data/data/tiger/tgrshp2025/TGRSHP2025_TechDoc.pdf#page=130'
faq='https://support.google.com/trends/answer/4365533?hl=en'
atlas=src+'datasets/access/housing/2026.12.23/zip/south-atlantic.csv'
geo=src+'METHODOLOGY.md#how-the-drives-are-modeled'
W,H=648,850
x0,x1=40,608
ink='#132F3E'; slate='#475F6E'; teal='#006B64'; orange='#AB3B1E'; bg='#FCFCF9'; rule='#D5DCDC'; pale='#E6F1EE'; peach='#F9E9DF'; gray='#EFF3F4'; white='#FFFFFF'
pdf=D/'HeartAccess-Virginia-Research.pdf'
c=canvas.Canvas(str(pdf),pagesize=(W,H))
c.setTitle('Who gets a drive time?  |  HeartAccess Virginia research')
c.setAuthor('HeartAccess')
def col(s):return HexColor(s)
def rect(x,y,w,h,color):c.setFillColor(col(color));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def line(x,y,z,w,color=rule,wt=.75):
    c.setStrokeColor(col(color));c.setLineWidth(wt);c.line(x,H-y,z,H-w)
def circle(x,y,r,color,fill=True):
    c.setStrokeColor(col(color));c.setFillColor(col(color if fill else bg));c.setLineWidth(1.35);c.circle(x,H-y,r,stroke=1,fill=1)
def t(x,y,s,f='Text',size=11,color=ink,align='l',url=None):
    s=str(s);w=pm.stringWidth(s,f,size);left=x-{'l':0,'r':w,'c':w/2}[align]
    assert left>=0 and left+w<W,(s,left,w)
    c.setFillColor(col(color));c.setFont(f,size);c.drawString(left,H-y,s)
    if url:
        c.linkURL(url,(left,H-y-3,left+w,H-y+size),relative=0,thickness=0)
        line(left,y+1.9,left+w,y+1.9,color,.45)
    return w
def para(x,y,s,width=568,size=11.35,lead=16,color=slate,f='Text',limit=None):
    ss=simpleSplit(s,f,size,width)
    if limit and len(ss)>limit:print('WRAP',len(ss),s)
    for j,k in enumerate(ss):t(x,y+j*lead,k,f,size,color)
    return y+(len(ss)-1)*lead
def start(i,sec,title,deck):
    rect(0,0,W,H,bg);rect(40,28,5,14,teal)
    t(51,40,'HeartAccess','Bold',13.8);t(151,39,'FIELD NOTES    /    VIRGINIA    +    10 SELECTED AREAS','Mono',8.8,slate)
    t(x1,39,f'{sec}   /   0{i}','Mono',9,teal,'r');line(x0,53,x1,53,ink,1)
    t(39,96,title,'Serif',29.2)
    para(40,122,deck,size=12.2,lead=17.2,limit=3)
def foot(links):
    line(40,785,608,785)
    x=40;x+=t(x,802,'SOURCES','Mono',8.2,slate)+14
    for label,url in links:x+=t(x,802,label,'Bold',8.7,teal,url=url)+14
    t(40,825,'HEARTACCESS    /    RELEASE 2026.12.23','Mono',8.4,slate)
    t(608,825,'RESEARCH DESK     •     DEC 26, 2026','Mono',8.4,slate,'r')
    c.showPage()
def sec(y,num,name):
    t(40,y,num,'Mono',9.2,teal);t(80,y,name,'Bold',13.4)
def note(y,title,msg):
    rect(40,y,568,71,pale);rect(40,y,3,71,teal);t(54,y+19,title,'Bold',11.2,teal)
    para(54,y+37,msg,537,10.1,13,ink,limit=3)
start(1,'COVERAGE','Who gets a drive time?',
      'HeartAccess could not model a drive for 40.0% of rural housing units and 0.29% of urban units in ten selected Virginia ZIP areas. In every rural area, counting blocks alone understated the share of housing left out.')
sec(179,'01','Missing routes affected a larger share of rural housing than blocks')
t(40,197,'Each bar shows the share without a modeled drive. Numbers at right count housing units.','Text',10.3,slate)
rect(42,212,12,7,slate);t(60,219,'Blocks with housing','Bold',9.6,slate)
rect(184,212,12,7,orange);t(202,219,'Housing units','Bold',9.6,orange)
t(607,219,'Missing / total','Bold',9.6,slate,'r')
for v in [0,20,40,60,80]:
    xx=159+v*3.78
    line(xx,244,xx,457);t(xx,238,str(v)+'%','Mono',8.5,slate,'c')
for j,b in enumerate(r.itertuples()):
    y=258+j*36
    t(41,y+4,b.place,'Bold',10.2,ink,url=b.missing_map)
    for dy,p,cl in [(-7,b.pct_blocks_missing,slate),(3,b.pct_units_missing,orange)]:
        rect(159,y+dy,3.78*p,6.7,cl)
        t(163+3.78*p,y+dy+6.2,f'{p:.1f}%','Bold',8.6,cl)
    t(607,y+4,f'{b.missing_units:,} / {b.housing_units:,}','Mono',10.1,ink,'r')
t(40,478,'Virginia  /  HeartAccess 2026.12.23  •  Census 2020  •  © OpenStreetMap contributors  •  GeoNames','Text',9.0,slate)
line(40,494,608,494)
sec(518,'02','Why the denominator matters')
para(40,539,'The 214 missing rural blocks held 17.1 units each on average, against 10.1 for the 544 routed blocks. A 28.2% loss of blocks therefore removes 40.0% of the housing. Jonesville and Independence together account for 2,027 of 3,664 missing rural units (55.3%). Monterey has the highest missing rate.',size=11.1,lead=15.3,limit=3)
rect(40,590,568,84,gray)
t(53,610,'Rural representation = rural share of routed units ÷ rural share of all units','Bold',11.2)
t(53,633,'(5,495 / 72,552) ÷ (9,159 / 76,412) = 0.632','Mono',11.2,teal)
para(53,654,'The rural share falls from 11.99% to 7.57%. A ratio of 1 would preserve the starting share.',539,10.3,13,slate,limit=1)
note(694,'The map starts at a Census point','All 214 missing rural blocks failed the 300-meter road match at the block point. The three missing urban blocks lacked a connected path. Neither result tells us whether residents have a driveway, internet service or access to the website.')
foot([('Census H2 • 10 areas',h2),('Block definitions',defs),('Route model',geo),('Release manifest',src+'releases/2026.12.23/research.json'),('Credits',src+'METHODOLOGY.md#credits-and-reuse')])
start(2,'DRIVE TIMES','How far is the right clinic?',
      'The median drive to a listed adult congenital heart clinic took 6 minutes in the urban sample and 99 in the rural one. For individually accredited locations, the corresponding medians were 19 and 165 minutes. Both comparisons use units with two routes.')
sec(184,'03','Two destinations, ten places')
t(40,201,'Virginia  /  Housing-weighted one-way minutes  •  HeartAccess 2026.12.23  •  © OpenStreetMap contributors','Text',10.1,slate)
xs=[40,175,298,373,450,541,604]
labs=['Location','ZCTA','Routed / all','Coverage','Listed','Accredited','Extra']
rect(40,212,568,22,ink)
for j,(x,l) in enumerate(zip(xs,labs)):t(x+4 if j==0 else x,227,l,'Bold',9.5,white,'l' if j==0 else 'r')
def tabrow(y,b,is_group=False):
    if is_group:rect(40,y-14,568,20,pale)
    else:line(40,y+6,608,y+6,rule,.4)
    vals=[(b.name+' total') if is_group else b.place,'—' if is_group else b.zcta,f'{b.paired_units:,.0f} / {b.housing_units:,.0f}',f'{b.paired_pct:.2f}%',f'{b.median_clinic_minutes:.2f}',f'{b.median_accredited_minutes:.2f}',f'{b.median_extra_minutes:.2f}']
    for j,(x,val) in enumerate(zip(xs,vals)):
        url=None if is_group else (b.profile if j==0 else b.census if j==1 else None)
        t(x+4 if j==0 else x,y,val,'Bold' if (j==0 or is_group) else 'Text',9.7,teal if url or is_group else (orange if j==3 and b.paired_pct<50 else ink),'l' if j==0 else 'r',url)
y=249
for group,part in [('Urban',u),('Rural',r)]:
    tabrow(y,g.loc[group],True);y+=20
    for b in part.itertuples():tabrow(y,b);y+=20
para(40,493,'Extra is the median increase at each starting point. The two group medians can come from different blocks. A listed clinic may also be accredited. Rust marks coverage below 50%.',size=9.8,lead=12.9,limit=2)
sec(544,'04','Could missing routes erase the difference?')
t(40,561,'The line spans the possible all-unit medians. The dot marks the median among routed units.','Text',10.1,slate)
for v in [0,60,120,180]:
    xx=159+v*1.69;line(xx,586,xx,668);t(xx,580,str(v)+'m','Mono',8.4,slate,'c')
t(606,580,'Lower to upper (min)','Bold',9.1,slate,'r')
for j,(name,field) in enumerate([('Urban','clinic'),('Rural','clinic'),('Urban','accredited'),('Rural','accredited')]):
    b=g.loc[name];cl=teal if name=='Urban' else orange
    y=596+j*21
    lo=b[field+'_lower_minutes'];hi=b[field+'_upper_minutes'];median=b['median_'+field+'_minutes']
    t(40,y+3,name+' · '+('listed' if field=='clinic' else 'accredited'),'Bold',9.4,cl)
    line(159+1.69*lo,y,159+1.69*hi,y,cl,2.1)
    for val in [lo,hi]:line(159+1.69*val,y-4,159+1.69*val,y+4,cl,1.2)
    circle(159+1.69*median,y,3.3,cl)
    t(606,y+3,f'{lo:.2f} – {hi:.2f}','Mono',9.7,ink,'r')
t(40,682,'Virginia  /  Bounds rank all missing trips below or above all measured trips. HeartAccess  •  © OpenStreetMap contributors','Text',9.1,slate)
note(699,'Which estimate depends most on the choice of places?','Leave one area out at a time. The urban median to an accredited site ranges from 15.97 to 103.66 minutes. For a listed clinic it varies from 5.17 to 7.12 minutes. Removing Arlington alone moves the accredited median from 18.57 to 103.66 minutes.')
foot([('Published ZIP data',atlas),('Weighted medians',src+'services/statistics/blockstats.py#L20'),('Clinic register',src+'datasets/clinics/sources/2026.12.23/clinics.csv'),('ACHA accreditation','https://www.achaheart.org/your-heart/programs/accreditation/')])
start(3,'SEARCH','What can we say about searchers?',
      'We cannot count the people searching in these ten areas from Google Trends. We can ask how many might live in blocks without a modeled drive under different assumptions about search behavior.')
sec(184,'05','How search behavior would change the picture')
t(40,204,'Hypothetical allocation of 1,000 rural searchers across the six rural areas. No local searchers were counted.','Text',10,slate)
for v in [0,200,400,600]:
    yy=381-.232*v;line(78,yy,587,yy);t(71,yy+3,str(v),'Mono',8.5,slate,'r')
t(78,226,'Searchers living in blocks without a route','Bold',9.5,ink)
x=lambda k:78+k*509/3
y=lambda z:381-.232*z
pts=[(x(b.ratio),y(b.illustrative_missing_per_thousand)) for b in q.itertuples()]
for (xx,yy),(xx2,yy2) in zip(pts,pts[1:]):line(xx,yy,xx2,yy2,teal,2.2)
for v in [0,.5,1,1.5,2,2.5,3]:
    t(x(v),396,f'{v:g}×','Mono',8.6,slate,'c')
for k in [.5,1,2]:
    n=q.loc[q.ratio==k,'illustrative_missing_per_thousand'].iloc[0]
    circle(x(k),y(n),4.2,orange)
    t(x(k),y(n)-10,str(round(n)),'Bold',11.6,orange,'c')
t(318,415,'Searchers per housing unit in missing blocks relative to routed blocks','Bold',9.6,ink,'c')
t(40,434,'HeartAccess  /  Illustrative scenarios using 3,664 missing and 5,495 routed rural units.','Text',9.1,slate)
rect(40,450,568,84,gray)
t(53,470,'For total rural searchers N and a relative search rate k','Bold',11)
t(53,490,'Searchers in missing blocks = N × (3,664 × k) / (5,495 + 3,664 × k)','Mono',10.6,teal)
para(53,509,'The rate is distinct searchers per housing unit over a fixed period. At equal rates, 400 of 1,000 would live in missing blocks. Half or double the rate gives 250 or 571. These scenarios assume each person has one home block.',541,9.9,12.3,limit=2)
sec(563,'06','Keep statewide interest separate from local access')
para(40,583,'The December 2026 five-year U.S. snapshot gave Virginia a score of 66 for “cardiologist near me.” Each state score describes the share of all searches in that state, scaled to the leading state. A score of 66 cannot be turned into 66 people or assigned to a ZIP area. The general query also covers people seeking other types of cardiology.',size=10.75,lead=14.5,limit=4)
para(40,648,'A website can still show an area summary when a block lacks a route. To estimate regional searchers, survey a representative sample of residents about a defined interval, including people who never reached the tool. Separately track aggregate lookup outcomes, such as a route shown, an area summary only or no match.',size=10.75,lead=14.5,limit=4)
note(704,'Scope of the comparison','The ten areas include only fully urban or fully rural housing by Census classification. Local zoning is a separate question. Each 2020 Census housing unit, occupied or vacant, receives its block’s travel time. The study measures modeled travel, with no direct observation of appointments, medical need or visits.')
foot([('Live Trends query','https://trends.google.com/trends/explore?date=today%205-y&geo=US&q=cardiologist%20near%20me'),('How Google scales search data',faq),('Census geography','https://www.census.gov/programs-surveys/geography/guidance/geo-areas/urban-rural.html'),('Housing counts',h2)])
c.save()
doc=fitz.open(pdf)
for i,p in enumerate(doc):
    print('Page',i+1,'links',len(p.get_links()))
for i,a0,b0,filename in [(0,161,489,'01-missing-routes'),(1,167,517,'02-travel-table'),(1,525,694,'03-travel-bounds'),(2,167,445,'04-search-scenarios')]:
    fig=fitz.open();panel=fig.new_page(width=604,height=b0-a0)
    panel.show_pdf_page(panel.rect,doc,i,clip=fitz.Rect(22,a0,626,b0))
    out=D/'art'/filename
    panel.get_pixmap(matrix=fitz.Matrix(4,4)).save(str(out)+'.png')
    (Path(str(out)+'.svg')).write_text(panel.get_svg_image(text_as_path=True))

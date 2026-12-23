#include "model.hpp"
struct Street{
 Label best;float len;uint8_t fw,bw;uint16_t has;
};
struct Result{
 uint16_t clinic[2],gap,status;
 uint32_t meters[2],seconds[2];
};
struct Link{U seg,next;};
int main(int argc,char**argv){
 if(argc<3)return 2;
 string state=argv[1];if(!valid_slug(state))return 2;auto path="nat/best/"+state+".best.zst";
 FILE*g=popen(("zstd -q -dc "+path).c_str(),"r");
 vector<Street> roads;vector<Seg> segs;vector<Link> links;
 size_t n=filesystem::file_size("nat/road/"+state+".road.zst")/25;
 roads.reserve(n);segs.reserve(4*n);links.reserve(6*n);
 unordered_map<int64_t,U> grid;grid.reserve(n*2);
 unordered_map<U,vector<Site>> sites;
 ifstream cf("nat/best/clinics.tsv");Site site;
 while(cf>>site.state>>site.id>>site.acc>>site.match.edge>>site.match.along>>site.match.gap)
  if(site.state==state&&site.match.gap<=500)sites[site.match.edge].push_back(site);
 const int DX=1850,DY=1400;
 readfile(state,[&](U i,Arc a,XY*shp){
  Street st;st.len=a.meters;st.fw=a.fw;st.bw=a.bw;st.has=sites.count(i);
  if(!fread(&st.best,sizeof(Label),1,g))throw runtime_error("label count mismatch");
  roads.push_back(st);if(st.best.ends[0][0].id<0)return;
  parts(i,a,shp,[&](const Seg& seg){
   U id=segs.size();segs.push_back(seg);
   int x=seg.a.x/DX,y=seg.a.y/DY,xx=seg.b.x/DX,yy=seg.b.y/DY;
   for(int r=min(x,xx);r<=max(x,xx);++r)for(int c=min(y,yy);c<=max(y,yy);++c){
    auto &head=grid[cell(r,c)];links.push_back({id,head});head=links.size();
   }
  });
 });
 if(fgetc(g)!=EOF||pclose(g))throw runtime_error("bad labels");
 const auto& mapgrid=grid;const auto& sitelist=sites;
 auto decide=[&](XY point){
  Result row{};
  if(!point.x||!point.y){row.status=1;return row;}
  const double kx=dxscale(point.y);
  Match match={NA,0,300.001f};int x=point.x/DX,y=point.y/DY;
  // Exact search within the 300 m road-match limit, including the neighboring grid cells.
  auto scan=[&](int ix,int iy){
   auto it=mapgrid.find(cell(ix,iy));if(it==mapgrid.end())return;
   for(U h=it->second;h;h=links[h-1].next){
    const auto &sg=segs[links[h-1].seg];consider(point,sg,match,kx);
   }
  };
  scan(x,y);
  int xmin=(point.x-int(match.gap/kx+1))/DX,xmax=(point.x+int(match.gap/kx+1))/DX;
  int ymin=(point.y-int(match.gap/.11116+1))/DY,ymax=(point.y+int(match.gap/.11116+1))/DY;
  for(int i=xmin;i<=xmax;i++)for(int j=ymin;j<=ymax;j++)if(i!=x||j!=y)scan(i,j);
  if(match.edge==NA||match.gap>300){row.status=2;return row;}
  row.gap=lround(match.gap);
  const Street &st=roads[match.edge];float d=clamp(match.along,0.f,st.len);
  for(int c=0;c<2;c++){
   const V *ep=st.best.ends[c];
   V v=min(d==0?ep[0]:ep[0].plus(d,st.bw),d==st.len?ep[1]:ep[1].plus(st.len-d,st.fw));
   if(st.has)for(auto &s:sitelist.at(match.edge)){
    if(c&&!s.acc)continue;
    float diff=s.match.along-d;
    v=min(v,V{0,0,s.id}.plus(abs(diff),diff==0?1:diff>0?st.fw:st.bw));
   }
   if(v.id>0){row.clinic[c]=v.id;row.meters[c]=lround(v.m);row.seconds[c]=lround(v.seconds);}
   else row.status|=(4<<c);
  }
  return row;
 };
 cerr<<state<<" "<<segs.size()<<" segments indexed"<<endl;
 for(int a=2;a<argc;++a){
  string input=argv[a], dest=input+".routes";
  FILE*in=fopen(input.c_str(),"rb");if(!in)throw runtime_error(input);
  auto*out=fopen((dest+".tmp").c_str(),"wb");size_t total=0;
  vector<XY> xy(131072);vector<Result> result(xy.size());
  while(size_t count=fread(xy.data(),sizeof(XY),xy.size(),in)){
   #pragma omp parallel for schedule(dynamic,2048)
   for(int i=0;i<int(count);++i)result[i]=decide(xy[i]);
   if(fwrite(result.data(),sizeof(Result),count,out)!=count)throw runtime_error("write error");
   total+=count;
  }
  fclose(in);fclose(out);filesystem::rename(dest+".tmp",dest);
  cerr<<input<<" "<<total<<" parcels"<<endl;
 }
}

#include "shared.hpp"
using U=uint32_t;
struct V {float seconds=INFINITY,m=INFINITY; int id=0;
 V plus(float delta,int spd)const {if(!spd)return {};return {seconds+3.6f*delta/spd,m+delta,id};}
 bool operator<(const V&other)const{return tie(seconds,m,id)<tie(other.seconds,other.m,other.id);}
};
struct Label{V ends[2][2];}; // class, end (a,b)
struct Site{string state;int id,acc;XY p;Match match={NA,0,1e9f};};
struct DSU{
 vector<int> p;
 int root(int a){return p[a]<0?a:p[a]=root(p[a]);}
 void unite(int a,int b){a=root(a);b=root(b);if(a==b)return;if(p[a]>p[b])swap(a,b);p[a]+=p[b];p[b]=a;}
 int size(int a){return -p[root(a)];}
};
struct Neigh{U from;float meters;int speed;};
struct Seg{XY a,b;float start,len;U e;};
inline void consider(XY q,const Seg& s,Match &out,double kx){
 double x=(q.x-s.a.x)*kx,y=(q.y-s.a.y)*.11116,vx=(s.b.x-s.a.x)*kx,vy=(s.b.y-s.a.y)*.11116;
 double t=clamp((x*vx+y*vy)/max(1e-10,vx*vx+vy*vy),0.,1.);
 double d2=(x-t*vx)*(x-t*vx)+(y-t*vy)*(y-t*vy);
 if(d2<out.gap*out.gap)out={s.e,float(s.start+s.len*t),float(sqrt(d2))};
}
inline bool valid_slug(const string& s){ return !s.empty() && s.size()<=32 && s.find_first_not_of("abcdefghijklmnopqrstuvwxyz-")==string::npos; }
template<class Fn>U readfile(string state,Fn fn){
 if(!valid_slug(state))throw runtime_error("invalid state slug");
 FILE*f=popen(("zstd -q -dc nat/road/"+state+".road.zst").c_str(),"r");Arc a;U i=0;vector<XY> shp(65536);
 while(fread(&a,sizeof(Arc),1,f)){
  if(fread(shp.data(),sizeof(XY),a.count,f)!=a.count)throw runtime_error("road segment truncated");
  fn(i++,a,shp.data());
 }
 if(pclose(f)!=0||!i)throw runtime_error("read road "+state);
 return i;
}
template<class Fn>inline void parts(U e,Arc a,XY*shp,Fn fn){
 if(!a.count)return;
 float m=0;XY p=shp[0];
 for(int j=1;j<a.count;++j){
  XY b{p.x+shp[j].x,p.y+shp[j].y};float len=dist(p,b);
  fn(Seg{p,b,m,len,e});m+=len;p=b;
 }
}
inline int64_t cell(int x,int y){return int64_t(x)*100000000+y;}
struct Step{double sec,meters;int id;U u;
 bool operator<(const Step&o)const{return tie(sec,meters,id)>tie(o.sec,o.meters,o.id);}
};

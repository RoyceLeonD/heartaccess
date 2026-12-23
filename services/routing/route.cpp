#include "model.hpp"
#include "memory.hpp"
int main(int argc,char**argv){
 if(argc<1)return 2;
 vector<string> states;string t;ifstream ls("nat/states.txt");while(ls>>t){if(!valid_slug(t))return 2;states.push_back(t);}
 vector<Site> sites;Site site;ifstream fd("nat/sites.tsv");
 while(fd>>site.state>>site.id>>site.acc>>site.p.x>>site.p.y)sites.push_back(site);
 if(sites.empty()||states.empty())return 1;
 ArcsOnDisk arcs;vector<Id> ids;
 size_t guess=0;for(auto&s:states)guess+=filesystem::file_size("nat/road/"+s+".road.zst")/23;
 arcs.reserve(guess);ids.reserve(2*guess);
 map<string,U> base,num;
 for(auto &s:states){
  base[s]=arcs.size();num[s]=readfile(s,[&](U i,Arc a,XY*){
   ids.push_back(a.a);ids.push_back(a.b);arcs.push_back(a);});
 }
 cerr<<"Sorting "<<arcs.size()<<" road segments"<<endl;
 sort(ids.begin(),ids.end());ids.erase(unique(ids.begin(),ids.end()),ids.end());
 const U n=ids.size();cerr<<"Graph nodes "<<n<<endl;
 const int bits=10;vector<U> ofs((ids.back()>>bits)+2);
 U k=0;
 for(U b=0;b<ofs.size();++b){while(k<n&&(ids[k]>>bits)<b)++k;ofs[b]=k;}
 auto node=[&](Id id)->U{U z=id>>bits;return lower_bound(ids.begin()+ofs[z],ids.begin()+ofs[z+1],id)-ids.begin();};
 vector<U> ptr(n+1);DSU ds;ds.p.assign(n,-1);
 for(auto &a:arcs){
  a.a=node(a.a);a.b=node(a.b);ds.unite(a.a,a.b);
  ptr[a.b+1]+=a.fw>0;ptr[a.a+1]+=a.bw>0;
 }
 vector<Id>().swap(ids);vector<U>().swap(ofs);
 partial_sum(ptr.begin(),ptr.end(),ptr.begin());cerr<<"Directed arcs "<<ptr.back()<<endl;
 vector<Neigh> adj(ptr.back());vector<U> here=ptr;
 for(auto &e:arcs){
  if(e.fw)adj[here[e.b]++]={U(e.a),e.meters,e.fw};
  if(e.bw)adj[here[e.a]++]={U(e.b),e.meters,e.bw};
 }
 vector<U>().swap(here);
 // Use any large road component, including disconnected islands, to locate endpoints.
 for(auto &a:arcs)if(ds.size(a.a)<200)a.count=0;
 vector<int>().swap(ds.p);
 for(auto&s:states){
  unordered_map<int64_t,vector<U>> cells;
  for(U i=0;i<sites.size();++i)if(sites[i].state==s){
   XY p=sites[i].p;
   for(int x=p.x/25000-1;x<=p.x/25000+1;x++)for(int y=p.y/25000-1;y<=p.y/25000+1;y++)cells[cell(x,y)].push_back(i);
  }
  if(cells.empty())continue;
  U first=base[s];
  readfile(s,[&](U i,Arc a,XY*shp){
   if(!arcs[i+first].count)return;
   parts(i+first,a,shp,[&](const Seg& seg){
    int x=seg.a.x/25000,y=seg.a.y/25000,xx=seg.b.x/25000,yy=seg.b.y/25000;
    for(int u=min(x,xx);u<=max(x,xx);++u)for(int v=min(y,yy);v<=max(y,yy);++v){
     auto it=cells.find(cell(u,v));if(it==cells.end())continue;
     for(U q:it->second)consider(sites[q].p,seg,sites[q].match,dxscale(sites[q].p.y));
    }
   });
  });
 }
 ofstream so("nat/best/clinics.tsv");so<<setprecision(9);
 for(auto&s:sites){
  if(!base.count(s.state))continue;
  if(s.match.edge!=NA)s.match.along=clamp(s.match.along,0.f,arcs[s.match.edge].meters);
  so<<s.state<<"\t"<<s.id<<"\t"<<s.acc<<"\t"<<(s.match.edge==NA?NA:s.match.edge-base[s.state])<<"\t"<<s.match.along<<"\t"<<s.match.gap<<"\n";
 }
 so.close();
 vector<V> results[2];
 for(int cls=0;cls<2;cls++){
  auto& out=results[cls];out.resize(n);
  priority_queue<Step> q;vector<double> tentative(n,INFINITY);
  auto push=[&](U u,double secs,double m,int id){if(secs<=tentative[u]&&!out[u].id){tentative[u]=secs;q.push({secs,m,id,u});}};
  for(auto&s:sites){
   if((cls&&!s.acc)||s.match.gap>500||s.match.edge==NA)continue;
   auto &e=arcs[s.match.edge];double left=s.match.along,right=e.meters-left;
   if(e.fw||left==0)push(e.a,3.6*left/max(1,int(e.fw)),left,s.id);
   if(e.bw||right==0)push(e.b,3.6*right/max(1,int(e.bw)),right,s.id);
  }
  U reached=0;
  while(!q.empty()){
   auto top=q.top();q.pop();U u=top.u;
   if(out[u].id)continue;
   out[u]={float(top.sec),float(top.meters),top.id};++reached;
   for(U k=ptr[u];k<ptr[u+1];++k){auto a=adj[k];if(out[a.from].id)continue;
    push(a.from,top.sec+3.6*a.meters/a.speed,top.meters+a.meters,top.id);
   }
  }
  cerr<<"Class "<<cls<<" reached "<<reached<<" nodes"<<endl;
 }
 vector<Neigh>().swap(adj);vector<U>().swap(ptr);
 for(auto&s:states){
  FILE*g=popen(("zstd -q -f -2 -o nat/best/"+s+".best.zst").c_str(),"w");
  for(U k=base[s];k<base[s]+num[s];++k){
   auto &a=arcs[k];Label l;
   for(int c=0;c<2;c++){
    l.ends[c][0]=results[c][a.a];l.ends[c][1]=results[c][a.b];
   }
   if(!a.count)l.ends[0][0].id=-1;
   fwrite(&l,sizeof(l),1,g);
  }
  if(pclose(g))return 2;
 }
}

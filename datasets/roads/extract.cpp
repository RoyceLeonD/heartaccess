#include "shared.hpp"
#include <osmium/io/pbf_input.hpp>
#include <osmium/io/reader.hpp>
#include <osmium/visitor.hpp>
#include <osmium/handler.hpp>
struct Node{ Id id;XY p;};
struct Way{uint32_t end;uint8_t fw,bw,snap;};
static int speed(const char *tag,int def){
 if(!tag)return def;
 int n=atoi(tag);
 if(strstr(tag,"mph")||strstr(tag,"MPH"))n=lround(n*1.609344);
 if(n<5||n>145)return def;
 return min(130,n);
}
struct H:public osmium::handler::Handler{
 bool collecting=false;
 vector<Id> refs;size_t cursor=0;
 vector<Node> nodes;
 vector<uint8_t> degree;vector<uint32_t> idx;
 vector<Way> ways;
 unordered_map<string_view,int> speed_table={{"motorway",105},{"motorway_link",55},{"trunk",89},{"trunk_link",48},{"primary",65},{"primary_link",40},{"secondary",56},{"secondary_link",35},{"tertiary",48},{"tertiary_link",32},{"unclassified",40},{"residential",32},{"living_street",12},{"service",16}};
 void node(const osmium::Node& n){
  if(!refs.empty()){
   while(cursor<refs.size()&&refs[cursor]<n.id())cursor++;
   if(cursor==refs.size()||refs[cursor]!=n.id())return;
  }
  nodes.push_back({n.id(),{int(lround(n.location().x()/10.)),int(lround(n.location().y()/10.))}});
 }
 void way(const osmium::Way& w){
  const auto &t=w.tags();string_view type=t.get_value_by_key("highway","");
  auto si=speed_table.find(type);if(si==speed_table.end()||w.nodes().size()<2)return;
  auto tag=[&](const char*k)->string_view{return t.get_value_by_key(k,"");};
  if(tag("area")=="yes")return;
  string_view access;
  for(auto k:{"motorcar","motor_vehicle","vehicle","access"}){access=tag(k);if(!access.empty())break;}
  for(auto v:{"no","private","military","agricultural","forestry","emergency","delivery","permit","customers","bus","psv"})if(access==v)return;
  if(type=="service")for(auto v:{"driveway","parking_aisle","drive-through","emergency_access"})if(tag("service")==v)return;
  auto oneway=tag("oneway:motorcar");if(oneway.empty())oneway=tag("oneway:motor_vehicle");if(oneway.empty())oneway=tag("oneway");
  bool f=oneway!="-1"&&oneway!="reverse";
  bool b=oneway!="yes"&&oneway!="1"&&oneway!="true";
  if(oneway.empty()&&(type=="motorway"||type=="motorway_link"||tag("junction")=="roundabout"||tag("junction")=="circular"))b=false;
  bool snap=type!="motorway" && type!="trunk" && type.find("_link")==string_view::npos && tag("bridge")!="yes" && tag("tunnel")!="yes";
  int sp=speed(t.get_value_by_key("maxspeed"),si->second);
  int fw=f?speed(t.get_value_by_key("maxspeed:forward"),sp):0,bw=b?speed(t.get_value_by_key("maxspeed:backward"),sp):0;
  if(type=="service"||type=="living_street"){fw=min(fw,25);bw=min(bw,25);}
  if(collecting){for(const auto &p:w.nodes())refs.push_back(p.ref());return;}
  if(!degree.size()){if(!is_sorted(nodes.begin(),nodes.end(),[](auto a,auto b){return a.id<b.id;}))throw runtime_error("not sorted");degree.resize(nodes.size());}
  size_t last=idx.size();
  for(const auto& n:w.nodes()){
   Id id=n.ref();auto it=lower_bound(nodes.begin(),nodes.end(),id,[](const Node& a,Id id){return a.id<id;});
   if(it==nodes.end()||it->id!=id){idx.resize(last);return;}
   uint32_t u=it-nodes.begin();idx.push_back(u);if(degree[u]<2)degree[u]++;
  }
  degree[idx[last]]=degree[idx.back()]=2;
  ways.push_back({(uint32_t)idx.size(),(uint8_t)fw,(uint8_t)bw,(uint8_t)snap});
 }
 void save(){
  uint32_t start=0;size_t edges=0;vector<XY> shape;
  for(auto w:ways){
   uint32_t a=start;
   double len=0;
   shape.clear();XY prev=nodes[idx[a]].p;
   shape.push_back(prev);
   for(uint32_t k=a+1;k<w.end;++k){
    XY p=nodes[idx[k]].p;len+=dist(p,prev);
    shape.push_back({p.x-prev.x,p.y-prev.y});prev=p;
    if(degree[idx[k]]<2&&shape.size()<65534)continue;
    if(idx[a]!=idx[k]){
     Arc arc{nodes[idx[a]].id,nodes[idx[k]].id,float(max(len,0.01)),uint16_t(w.snap?shape.size():0),w.fw,w.bw};
     fwrite(&arc,sizeof(arc),1,stdout);
     if(arc.count)fwrite(shape.data(),sizeof(XY),arc.count,stdout);
     ++edges;
    }
    a=k;shape.clear();shape.push_back(p);len=0;
   }
   start=w.end;
  }
  cerr<<nodes.size()<<" nodes, "<<ways.size()<<" ways, "<<edges<<" segments"<<endl;
 }
};
int main(int argc,char**argv){
 if(argc<2)return 2;
 H h;
 if(filesystem::file_size(argv[1])>460000000){
  h.collecting=true;
  osmium::io::Reader pre{argv[1],osmium::osm_entity_bits::way};
  osmium::apply(pre,h);pre.close();h.collecting=false;
  sort(h.refs.begin(),h.refs.end());h.refs.erase(unique(h.refs.begin(),h.refs.end()),h.refs.end());
  h.nodes.reserve(h.refs.size());
 }else h.nodes.reserve(filesystem::file_size(argv[1])/7);
 osmium::io::Reader reader{argv[1],osmium::osm_entity_bits::node|osmium::osm_entity_bits::way};
 osmium::apply(reader,h);reader.close();h.save();
}

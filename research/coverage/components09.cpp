// Diagnostic only. Measure proximity to the pinned geometries, never return a drive.
#include "model.hpp"

struct Probe {
    XY point;
    Match all{NA,0,2000.01f};
    Match indexed{NA,0,2000.01f};
    double kx;
    int node=-1;
};

int main() {
    constexpr int tile = 30000;
    vector<Probe> probes;
    unordered_map<int64_t,vector<int>> cells;
    XY point;
    while(cin>>point.x>>point.y) {
        if(point.x>=0 || point.y<29000000 || point.y>31000000) return 2;
        cells[cell(point.x/tile,point.y/tile)].push_back(probes.size());
        probes.push_back({point,{NA,0,2000.01f},{NA,0,2000.01f},dxscale(point.y)});
    }
    FILE *labels=popen("zstd -qd -c nat/best/louisiana.best.zst","r");
    if(!labels || probes.empty()) return 3;
    unordered_map<Id,int> ids;
    DSU ds;
    vector<uint8_t> reach;
    auto node=[&](Id id) {
        auto [it,added]=ids.emplace(id,int(ids.size()));
        if(added){ds.p.push_back(-1);reach.push_back(0);}
        return it->second;
    };
    readfile("louisiana",[&](U i,Arc a,XY *pts){
        Label label;
        if(fread(&label,sizeof(Label),1,labels)!=1) throw runtime_error("Missing label");
        if(label.ends[0][0].id>=0)return;
        int u=node(a.a), v=node(a.b);
        ds.unite(u,v);
        for(int c=0;c<2;++c){
            if(isfinite(label.ends[c][0].seconds))reach[u]|=1<<c;
            if(isfinite(label.ends[c][1].seconds))reach[v]|=1<<c;
        }
        parts(i,a,pts,[&](const Seg& seg){
            // One tile spans more than 2 km on either axis at 29–31 N.
            int x0=min(seg.a.x,seg.b.x)/tile-1,x1=max(seg.a.x,seg.b.x)/tile+1;
            int y0=min(seg.a.y,seg.b.y)/tile-1,y1=max(seg.a.y,seg.b.y)/tile+1;
            for(int x=x0;x<=x1;++x) for(int y=y0;y<=y1;++y){
                auto it=cells.find(cell(x,y));
                if(it==cells.end())continue;
                for(int id:it->second){
                    auto& p=probes[id];
                    consider(p.point,seg,p.all,p.kx);
                    if(p.all.edge==i)p.node=u;
                }
            }
        });
    });
    if(fgetc(labels)!=EOF || pclose(labels)!=0) return 4;
    // Check if a component shares any node with a retained index edge.
    labels=popen("zstd -qd -c nat/best/louisiana.best.zst","r");
    if(!labels)return 5;
    readfile("louisiana",[&](U,Arc a,XY *){
        Label label;
        if(fread(&label,sizeof(Label),1,labels)!=1) throw runtime_error("Missing label");
        if(label.ends[0][0].id<0)return;
        for(auto id:{a.a,a.b})if(ids.count(id))reach[ids.at(id)]|=4;
    });
    if(fgetc(labels)!=EOF || pclose(labels)!=0)return 6;
    for(int i=0;i<int(ids.size());++i)reach[ds.root(i)]|=reach[i];
    cout<<setprecision(10);
    for(auto& p:probes){
        if(p.node<0){cout<<"-1 -1 0 0\n"; continue;}
        int r=ds.root(p.node);
        cout<<p.all.gap<<" "<<r<<" "<<ds.size(r)<<" "<<int(reach[r])<<"\n";
    }
}

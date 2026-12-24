// Diagnostic only. Measure proximity to the pinned geometries, never return a drive.
#include "model.hpp"

struct Probe {
    XY point;
    Match all{NA,0,2000.01f};
    Match indexed{NA,0,2000.01f};
    double kx;
};

int main() {
    constexpr int tile = 30000;
    vector<Probe> probes;
    unordered_map<int64_t,vector<int>> cells;
    XY point;
    while(cin>>point.x>>point.y) {
        if(point.x>=0 || point.y<36000000 || point.y>38000000) return 2;
        cells[cell(point.x/tile,point.y/tile)].push_back(probes.size());
        probes.push_back({point,{NA,0,2000.01f},{NA,0,2000.01f},dxscale(point.y)});
    }
    FILE *labels=popen("zstd -qd -c nat/best/california.best.zst","r");
    if(!labels || probes.empty()) return 3;
    readfile("california",[&](U i,Arc a,XY *pts){
        Label label;
        if(fread(&label,sizeof(Label),1,labels)!=1) throw runtime_error("Missing label");
        parts(i,a,pts,[&](const Seg& seg){
            // One tile spans more than 2 km on either axis at 36–38 N.
            int x0=min(seg.a.x,seg.b.x)/tile-1,x1=max(seg.a.x,seg.b.x)/tile+1;
            int y0=min(seg.a.y,seg.b.y)/tile-1,y1=max(seg.a.y,seg.b.y)/tile+1;
            for(int x=x0;x<=x1;++x) for(int y=y0;y<=y1;++y){
                auto it=cells.find(cell(x,y));
                if(it==cells.end())continue;
                for(int id:it->second){
                    auto& p=probes[id];
                    consider(p.point,seg,p.all,p.kx);
                    if(label.ends[0][0].id>=0) consider(p.point,seg,p.indexed,p.kx);
                }
            }
        });
    });
    if(fgetc(labels)!=EOF || pclose(labels)!=0) return 4;
    cout<<setprecision(10);
    for(auto& p:probes) cout<<p.all.gap<<" "<<p.indexed.gap<<"\n";
}

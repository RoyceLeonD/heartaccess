// Compare the graph's indexed and excluded segments. No routing or reassignment.
#include "model.hpp"
struct Audit {
    XY pt;
    double kx;
    Match retained{NA,0,300.01f};
    Match excluded{NA,0,300.01f};
    int endpoint=-1;
    int forward=0, backward=0, labeled=0, usable=0;
};
int main(int argc,char **argv) {
    if(argc!=2) return 1;
    string state(argv[1]);
    if(state!="texas" && state!="pennsylvania") return 2;
    constexpr int step=4200; // more than 300 m on either axis between 29 and 43 N
    vector<Audit> probes;
    unordered_map<int64_t,vector<int>> cells;
    XY xy;
    while(cin>>xy.x>>xy.y) {
        if(xy.x>=0 || xy.y<29000000 || xy.y>43000000) return 3;
        cells[cell(xy.x/step,xy.y/step)].push_back(probes.size());
        probes.push_back({xy,dxscale(xy.y)});
    }
    if(!cin.eof() || probes.empty()) return 4;
    string command="zstd -qd -c nat/best/"+state+".best.zst";
    FILE *labels=popen(command.c_str(),"r");
    if(!labels) return 5;
    DSU ds;
    unordered_map<Id,int> ids;
    auto node=[&](Id v) {
        auto [it,added]=ids.emplace(v,int(ids.size()));
        if(added)ds.p.push_back(-1);
        return it->second;
    };
    readfile(state,[&](U edge,Arc a,XY *shape){
        Label label;
        if(fread(&label,sizeof(Label),1,labels)!=1)throw runtime_error("Missing label");
        bool excluded=label.ends[0][0].id<0;
        int u=-1;
        if(excluded) {
            u=node(a.a);
            int v=node(a.b);
            ds.unite(u,v);
        }
        parts(edge,a,shape,[&](const Seg& s){
            int x0=min(s.a.x,s.b.x)/step-1, x1=max(s.a.x,s.b.x)/step+1;
            int y0=min(s.a.y,s.b.y)/step-1, y1=max(s.a.y,s.b.y)/step+1;
            for(int x=x0;x<=x1;++x)for(int y=y0;y<=y1;++y){
                auto it=cells.find(cell(x,y));
                if(it==cells.end())continue;
                for(int i:it->second){
                    Audit &p=probes[i];
                    Match &m=excluded?p.excluded:p.retained;
                    float old=m.gap;
                    consider(p.pt,s,m,p.kx);
                    if(m.gap>=old)continue;
                    if(excluded){p.endpoint=u;continue;}
                    p.forward=a.fw; p.backward=a.bw;
                    float d=clamp(m.along,0.f,a.meters);
                    p.labeled=p.usable=0;
                    for(int k=0;k<2;++k){
                        auto *e=label.ends[k];
                        if(e[0].id>0||e[1].id>0)p.labeled|=1<<k;
                        if((e[0].id>0&&(d==0||a.bw))||(e[1].id>0&&(d==a.meters||a.fw)))p.usable|=1<<k;
                    }
                }
            }
        });
    });
    if(fgetc(labels)!=EOF||pclose(labels)!=0)return 6;
    cout<<setprecision(10);
    for(auto &p:probes){
        bool has=p.endpoint>=0 && p.excluded.gap<=300;
        cout<<(p.retained.gap<=300?p.retained.gap:-1)<<" "<<(has?p.excluded.gap:-1)<<" "
            <<(has?ds.root(p.endpoint):-1)<<" "<<(has?ds.size(p.endpoint):0)<<" "
            <<p.forward<<" "<<p.backward<<" "<<p.labeled<<" "<<p.usable<<"\n";
    }
}

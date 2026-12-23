#include <bits/stdc++.h>
using namespace std;
using Id=int64_t;
struct XY {int x,y;}; // lon/lat in millionths of a degree
struct Arc{Id a,b;float meters;uint16_t count;uint8_t fw,bw;}; // count 0 for unsnappable segments
static inline double dxscale(double lat){return cos(lat*(M_PI/180000000))*0.11132;}
static inline float dist(XY a,XY b){return hypot((a.x-b.x)*dxscale(0.5*(a.y+b.y)),(a.y-b.y)*0.11116);}
struct Edge{uint32_t a,b;float meters;uint8_t fw,bw;uint16_t unused;};
struct Match{uint32_t edge;float along,gap;};
static constexpr uint32_t NA=UINT32_MAX;

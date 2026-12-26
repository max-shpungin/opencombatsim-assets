// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
// Endpoint quadrics over a single welded component at a time. Retain wedges
// independently at finish boundaries. Never cut a face out of a solid.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
#include <queue>
#include <tuple>
#include <limits>
using namespace std;
struct V {
    double x,y,z;
    V operator-(V w)const{return {x-w.x,y-w.y,z-w.z};}
    V operator+(V w)const{return {x+w.x,y+w.y,z+w.z};}
    V operator*(double k)const{return {x*k,y*k,z*k};}
    V cross(V w)const{return {y*w.z-z*w.y,z*w.x-x*w.z,x*w.y-y*w.x};}
    double dot(V w)const{return x*w.x+y*w.y+z*w.z;}
    double len()const{return sqrt(dot(*this));}
    V dir()const{return *this*(1/max(len(),1e-30));}
};
struct Q {
    double a[10]={};
    void plane(V n,V p,double scale){
        double v[4]={n.x,n.y,n.z,-p.dot(n)};
        int k=0;
        for(int i=0;i<4;i++)for(int j=0;j<=i;j++)a[k++]+=v[i]*v[j]*scale*(i==j?1:2);
    }
    void add(const Q &b){for(int i=0;i<10;i++)a[i]+=b.a[i];}
    double at(V p)const{
        double x=p.x,y=p.y,z=p.z;
        return x*(x*a[0]+y*a[1]+z*a[3]+a[6])+y*(y*a[2]+z*a[4]+a[7])+z*(z*a[5]+a[8])+a[9];
    }
};
struct Vertex {
    V p;
    Q quad;
    vector<int> faces;
    int version=0;
    int border=0;
    bool locked=false;
};
struct Face {
    int v[3],a[3],mat;
    V normal;
    bool gone=false;
    int find(int k)const{return v[0]==k?0:v[1]==k?1:v[2]==k?2:-1;}
};
struct Op {
    double cost;int a,b,i,j;
    bool operator<(const Op& r)const{return tie(cost,a,b)>tie(r.cost,r.a,r.b);}
};
struct Job{
    vector<Vertex> vs;
    vector<Face> fs;
    priority_queue<Op> queue;
    const double *data;
    int stride,strict;
    double seam,quality;
    const double *attribute(int k)const{return data+k*stride;}
    V normal(int k)const{
        auto t=attribute(k);return {t[3],t[4],t[5]};
    }
    void offer(int a,int b){
        auto& p=vs[a];auto& t=vs[b];
        if(p.locked||a==b||(p.border&&!t.border))return;
        double cost=max(0.,p.quad.at(t.p)+t.quad.at(t.p));
        double l=(p.p-t.p).len();
        cost+=l*l*l*quality;
        queue.push({cost,a,b,p.version,t.version});
    }
    vector<int> neighbors(int a)const{
        vector<int> result;
        for(int i:vs[a].faces)for(int x:fs[i].v)if(x!=a)result.push_back(x);
        sort(result.begin(),result.end());result.erase(unique(result.begin(),result.end()),result.end());
        return result;
    }
    int wedge(const Face& f,int j,int b){
        int u=f.a[j];auto x=attribute(u);V n=normal(u);
        double best=-1e30;
        int found=-1;
        for(int fi:vs[b].faces){
            auto& g=fs[fi]; if(f.mat!=g.mat)continue;
            int k=g.a[g.find(b)];auto y=attribute(k);
            double du=x[6]-y[6],dv=x[7]-y[7];
            double c=normal(k).dot(n)-((du*du+dv*dv)*(strict?30.:1.))+(g.find(f.v[j])>=0?.001:0.);
            if(c>best){found=k;best=c;}
        }
        if(found<0 || best<-.25)return -1;
        return found;
    }
    bool valid(int a,int b,vector<int>& transfer){
        auto& t=vs[b]; auto& p=vs[a];
        if(p.locked||p.faces.size()<2||t.faces.size()<2||p.faces.size()+t.faces.size()<=6)return false;
        int shared=0;
        vector<int> opp;
        for(int k:p.faces)if(fs[k].find(b)>=0){
            ++shared;
            for(int j:fs[k].v)if(j!=a&&j!=b)opp.push_back(j);
        }
        if(!shared||shared>2||(p.border&&shared!=1))return false;
        auto na=neighbors(a),nb=neighbors(b);
        if(na.size()==3&&nb.size()==3&&shared==2)return false;
        for(int j:na)if(binary_search(nb.begin(),nb.end(),j)&&find(opp.begin(),opp.end(),j)==opp.end())return false;
        if(na.size()+nb.size()>85)return false;
        transfer.clear();
        for(int k:p.faces){
            auto &f=fs[k];
            if(f.find(b)>=0){transfer.push_back(-1);continue;}
            int i=f.find(a),j=(i+1)%3,h=(i+2)%3;
            V u=vs[f.v[j]].p,v=vs[f.v[h]].p;
            V w=(u-t.p).cross(v-t.p);
            double l=w.len();
            if(l<1.e-12||w.dot(f.normal)<(.22+strict*.19)*l)return false;
            V old=(u-p.p).cross(v-p.p);
            if(w.dot(old)<(.23+strict*.12)*l*old.len())return false;
            int hit=wedge(f,i,b);
            // On a small metallic bevel permit an end of its face to
            // shorten. Keep its own flat tint, shading and UV island.
            if(hit<0&&strict>=2)return false;
            if(hit>=0){
                auto r=attribute(f.a[j]),s=attribute(f.a[h]);
                auto signed_area=[&](int idx){
                    auto q=attribute(idx);return (r[6]-q[6])*(s[7]-q[7])-(r[7]-q[7])*(s[6]-q[6]);
                };
                if(strict && (f.mat==9||f.mat==77||f.mat==22||f.mat==78||f.mat==79||f.mat==21||f.mat==34||f.mat==16)){
                    auto x=signed_area(f.a[i]),y=signed_area(hit);
                    if(x*y<=0||abs(y)<1.e-13)return false;
                    double ratio=(y/x)*(old.len()/l);
                    if(ratio<.28||ratio>3.5)return false;
                }
                // Keep both sides of the leading turn in the same shading
                // hemisphere as their original rolled surface. These faces
                // are slim enough to span the highlight in a single chord.
                if(f.mat==42 && strict==2){
                    if(min({normal(hit).dot(w),normal(f.a[j]).dot(w),normal(f.a[h]).dot(w)})<.53*l)return false;
                    if(min(normal(hit).dot(normal(f.a[j])),normal(hit).dot(normal(f.a[h])))<.42)return false;
                }
                if(normal(hit).dot(normal(f.a[i]))<(strict?.58:.15))hit=-1;
            }
            if(strict>=2&&hit<0)return false;
            transfer.push_back(hit);
        }
        return true;
    }
    void apply(int a,int b,vector<int>& transfer){
        auto &p=vs[a];auto &t=vs[b];
        int i=0;
        vector<int> affected=neighbors(a);
        for(int k:p.faces){
            auto &f=fs[k];int j=f.find(a);
            int h=transfer[i++];
            if(f.find(b)>=0){
                f.gone=true;
                for(int id:f.v)if(id!=a){
                    auto& list=vs[id].faces;
                    list.erase(find(list.begin(),list.end(),k));
                }
            }else{
                f.v[j]=b;if(h>=0)f.a[j]=h;
                t.faces.push_back(k);
            }
        }
        p.faces.clear();p.version++;t.version++;p.locked=true;
        t.quad.add(p.quad);
        for(int j:neighbors(b)){offer(b,j);offer(j,b);}
        // Refresh just the local neighborhood.
        for(int j:affected)if(j!=b)for(int k:neighbors(j))if(k!=b)offer(j,k);
    }
    int run(int target){
        for(int a=0;a<int(vs.size());a++){
            auto& p=vs[a];
            for(int k:p.faces){
                auto& f=fs[k];
                int i=f.find(a);int b=f.v[(i+1)%3];
                V edge=vs[b].p-p.p;
                const Face *other=nullptr;
                for(int j:p.faces)if(j!=k&&fs[j].find(b)>=0){other=&fs[j];break;}
                double weight=0;
                if(!other){p.border=vs[b].border=1;weight=8;}
                else if(other->mat!=f.mat)weight=seam;
                else if(f.normal.dot(other->normal)<.64)weight=seam*.55;
                if(weight>0){
                    V n=f.normal.cross(edge).dir();
                    p.quad.plane(n,p.p,weight*edge.len());
                    vs[b].quad.plane(n,p.p,weight*edge.len());
                }
            }
        }
        for(int a=0;a<int(vs.size());a++)for(int b:neighbors(a))offer(a,b);
        vector<int> transfer;
        int count=int(fs.size());
        while(count>target&&!queue.empty()){
            Op top=queue.top();queue.pop();
            if(top.i!=vs[top.a].version||top.j!=vs[top.b].version)continue;
            if(!valid(top.a,top.b,transfer))continue;
            for(int k:vs[top.a].faces)count-=fs[k].find(top.b)>=0;
            apply(top.a,top.b,transfer);
        }
        return count;
    }
};
extern "C" __declspec(dllexport) int reduce49(int nv,int nf,int stride,const double *points,const int*indices,const double*corners,const int*mat,const uint8_t*locks,int target,double seam,double quality,int strict,int*result){
    Job job;
    job.data=corners;job.stride=stride;job.seam=seam;job.quality=quality;job.strict=strict;
    job.vs.resize(nv);job.fs.resize(nf);
    V mean={};
    for(int i=0;i<nv;i++)mean=mean+V{points[3*i],points[3*i+1],points[3*i+2]}*(1./nv);
    for(int i=0;i<nv;i++){
        job.vs[i].p=V{points[3*i],points[3*i+1],points[3*i+2]}-mean;
        job.vs[i].locked=locks[i]!=0;
    }
    for(int i=0;i<nf;i++){
        Face &f=job.fs[i];f.mat=mat[i];
        for(int j=0;j<3;j++){
            f.v[j]=indices[3*i+j];f.a[j]=3*i+j;
            job.vs[f.v[j]].faces.push_back(i);
        }
        V p=job.vs[f.v[0]].p;
        V raw=(job.vs[f.v[1]].p-p).cross(job.vs[f.v[2]].p-p);
        f.normal=raw.dir();
        for(int j:f.v)job.vs[j].quad.plane(f.normal,p,sqrt(raw.len()));
    }
    int n=job.run(target);
    for(int i=0;i<nf;i++)for(int j=0;j<3;j++){
        auto &f=job.fs[i];
        result[i*6+j]=f.gone?-1:f.v[j];
        result[i*6+3+j]=f.a[j];
    }
    return n;
}


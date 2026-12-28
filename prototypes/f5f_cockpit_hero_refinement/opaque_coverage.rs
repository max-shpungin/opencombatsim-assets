// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
//! Geometric visibility only. No colour or image generation. A test
//! requests retention if even one sample falls in front of the surviving
//! one-sided stock. Input is little-endian f64, positions in mm.
use std::{env,fs,thread,sync::atomic::{AtomicUsize,Ordering}};

type Point=[f64;3];
type View=[f64;15];
const NEAR:f64=0.1;

fn sample(mut a:Point,mut b:Point,mut c:Point, f:f64,w:usize,h:usize,depth:&mut [f32],test:bool)->bool {
    for p in [&mut a,&mut b,&mut c] {
        let z=1./p[2];
        p[0]=p[0]*z*f+w as f64*0.5-0.5;
        p[1]=p[1]*z*f+h as f64*0.5-0.5;
        p[2]=z;
    }
    let (x0,y0,z0)=(a[0],a[1],a[2]);
    let (x1,y1,z1)=(c[0]-x0,c[1]-y0,c[2]-z0);
    let (x2,y2,z2)=(b[0]-x0,b[1]-y0,b[2]-z0);
    // Screen Y down. The reversed winding faces the camera.
    let area=x1*y2-x2*y1;
    if area<=1e-14{return false;}
    let left=(x0.min(b[0]).min(c[0]).ceil() as usize).min(w);
    let top=(y0.min(b[1]).min(c[1]).ceil() as usize).min(h);
    let xmax=(x0.max(b[0]).max(c[0]).floor()+1.).min(w as f64) as usize;
    let ymax=(y0.max(b[1]).max(c[1]).floor()+1.).min(h as f64) as usize;
    if left>=xmax || top>=ymax{return false;}
    let inv=1./area;
    for y in top..ymax {
        // Clip the horizontal span against all three half planes before
        // walking it. Thin diagonal ribs have large bounding rectangles.
        let v=y as f64-y0;
        let mut l=left;
        let mut r=xmax;
        for (sx,d) in [(y2,-x2*v),(-y1,x1*v),(y1-y2,area+(x2-x1)*v)] {
            if sx>0. {l=l.max((x0-d/sx).ceil() as usize);}
            else if sx<0. {r=r.min(((x0-d/sx).floor()+1.) as usize);}
            else if d<0. {r=0;break;}
        }
        if l>=r{continue;}
        let u=l as f64-x0;
        let first=z0+(z1*(u*y2-x2*v)+z2*(x1*v-u*y1))*inv;
        let slope=(z1*y2-z2*y1)*inv;
        let row=&mut depth[y*w+l..y*w+r];
        if test {
            for (i,z) in row.iter().enumerate(){
                if (first+i as f64*slope) as f32>=*z{return true;}
            }
        } else {
            for (i,z) in row.iter_mut().enumerate(){
                *z=z.max((first+i as f64*slope) as f32);
            }
        }
    }
    false
}

fn visit(t:&[f64],o:&View,z:&mut [f32],test:bool)->bool{
    let (w,h,f)=(o[13] as usize,o[14] as usize,o[12]);
    let mut p=[[0.;3];3];
    for (q,c) in t.chunks_exact(3).zip(p.iter_mut()) {
        let (x,y,v)=(q[0]-o[0],q[1]-o[1],q[2]-o[2]);
        for j in 0..3 {
            c[j]=x*o[3*j+3]+y*o[3*j+4]+v*o[3*j+5];
        }
    }
    if p.iter().all(|r|r[2]<NEAR){return false;}
    for (j,n) in [(0,w),(1,h)]{
        let k=n as f64/(2.*f);
        if p.iter().all(|r|r[j]>r[2]*k) || p.iter().all(|r|r[j]< -r[2]*k){return false;}
    }
    if p.iter().all(|r|r[2]>=NEAR){return sample(p[0],p[1],p[2],f,w,h,z,test);}
    let mut out=[[0.;3];4];
    let mut n=0;
    for i in 0..3{
        let (a,b)=(p[i],p[(i+1)%3]);
        if a[2]>=NEAR{out[n]=a;n+=1;}
        if (a[2]>=NEAR)!=(b[2]>=NEAR) {
            let k=(NEAR-a[2])/(b[2]-a[2]);
            out[n]=[a[0]+k*(b[0]-a[0]),a[1]+k*(b[1]-a[1]),NEAR];
            n+=1;
        }
    }
    (2..n).any(|j|sample(out[0],out[j-1],out[j],f,w,h,z,test))
}

fn main(){
    let path=env::args_os().nth(1).expect("sweep source");
    let bytes=fs::read(path).unwrap();
    assert_eq!(bytes.len()%8,0);
    let data:Vec<f64>=bytes.chunks_exact(8).map(|s|f64::from_le_bytes(s.try_into().unwrap())).collect();
    let (nv,nf,nt)=(data[0] as usize,data[1] as usize,data[2] as usize);
    let (views,tri)=data[3..].split_at(15*nv);
    let (support,removed)=tri.split_at(9*nf);
    assert_eq!(nt*9,removed.len());
    let visible:Vec<AtomicUsize>=(0..nt).map(|_|AtomicUsize::new(nv)).collect();
    let next=AtomicUsize::new(0);
    let parallel=thread::available_parallelism().map_or(4,|v|v.get()).min(10);
    thread::scope(|scope|{
        for _ in 0..parallel{
            scope.spawn(||{
                let mut depth:Vec<f32>=Vec::new();
                loop{
                    let i=next.fetch_add(1,Ordering::Relaxed);
                    if i>=nv {break;}
                    let o:&View=(&views[15*i..15*i+15]).try_into().unwrap();
                    let size=(o[13]*o[14]) as usize;
                    assert!(size>0 && size<=24000000);
                    depth.resize(size,0.);
                    depth.fill(0.);
                    for t in support.chunks_exact(9){
                        visit(t,o,&mut depth,false);
                    }
                    for (id,t) in removed.chunks_exact(9).enumerate(){
                        if visible[id].load(Ordering::Relaxed)<=i {continue;}
                        if visit(t,o,&mut depth,true){
                            visible[id].fetch_min(i,Ordering::Relaxed);
                        }
                    }
                }
            });
        }
    });
    for (id,v) in visible.into_iter().enumerate(){
        let i=v.into_inner();
        if i<nv {println!("{id} {i}");}
    }
}

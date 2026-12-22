uint endBucket(uvec2 tree,uint i){return floatBitsToUint(buf[tree.x+i].w);}
uvec3 lightFace(uvec2 tree,uint i){return floatBitsToUint(buf[tree.x+i].xyz);}
uint chooseLight(uvec2 tree,inout uint rng){
 rng=RNG_STEP;
 uint key=rng>>8u,lo=0u,hi=tree.y;
 while(lo<hi){
    uint m=lo+(hi-lo)/2u;
    if(key<endBucket(tree,m))hi=m;else lo=m+1u;
 }
 return lo;
}
float lightMass(uvec3 ids){
 uvec2 tree=lightRange();
 uint lo=0u,hi=tree.y;
 while(lo<hi){
    uint m=lo+(hi-lo)/2u;
    uvec3 f=lightFace(tree,m);
    if(all(equal(f,ids))){
       uint start=m==0u?0u:endBucket(tree,m-1u);
       return float(endBucket(tree,m)-start)/16777216.;
    }
    bool earlier=f.x!=ids.x?f.x<ids.x:(f.y!=ids.y?f.y<ids.y:f.z<ids.z);
    if(earlier)lo=m+1u;else hi=m;
 }
 return 0.;
}
vec3 centerLight(uvec2 tree,uint i){
 uvec3 f=lightFace(tree,i);
 return (point(f.x)+point(f.y)+point(f.z))/3.;
}
vec3 guideAxis(vec3 p,vec3 N){
 uvec2 tree=lightRange();
 if(tree.y==0u)return N;
 // Use the weighted median emitter as a deterministic directional proposal.
 uint lo=0u,hi=tree.y;
 while(lo<hi){
   uint m=lo+(hi-lo)/2u;
   if(endBucket(tree,m)>8388607u)hi=m;else lo=m+1u;
 }
 vec3 v=centerLight(tree,lo)-p;
 return dot(v,N)>0.?normalize(v):N;
}
float diffusePdf(vec3 p,vec3 N,vec3 l){
 return (max(dot(N,l),0.)+max(dot(guideAxis(p,N),l),0.))/(2.*PI);
}
vec3 sampleDiffuse(vec3 p,vec3 N,inout uint seed,out float pdf){
 vec3 axis=sample1(seed)<.5?N:guideAxis(p,N);
 float u=sample1(seed),v=sample1(seed);
 vec3 l=normalize(frameDir(axis,sqrt(u),2.*PI*v));
 pdf=diffusePdf(p,N,l);
 return l;
}

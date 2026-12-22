uint endBucket(uvec2 tree,uint i){return floatBitsToUint(buf[tree.x+i].w);}
uvec3 lightFace(uvec2 tree,uint i){return floatBitsToUint(buf[tree.x+i].xyz);}
uint heapBase(uvec2 tree){return tree.x+tree.y;}
uint heapWidth(uvec2 tree){return uint(buf[heapBase(tree)].x);}
float leftMass(uvec2 tree,uint parent,vec3 p){
 uint a=heapBase(tree)+4u*parent;
 vec4 x=buf[a],y=buf[a+2u],u=buf[a+1u],v=buf[a+3u];
 if(v.y==0.)return 1.;
 float dx=length(p-x.xyz)+u.x,dy=length(p-y.xyz)+v.x;
 float wx=x.w*dy*dy,wy=y.w*dx*dx;
 float fallback=u.y/(u.y+v.y);
 return .5*(fallback+(wx+wy>0.?wx/(wx+wy):fallback));
}
uint chooseLight(uvec2 tree,vec3 p,inout uint rng){
 uint k=1u,w=heapWidth(tree);
 while(k<w){
    float q=leftMass(tree,k,p);
    k=2u*k+uint(sample1(rng)>=q);
 }
 return uint(buf[heapBase(tree)+2u*k+1u].w);
}
float lightMass(uvec3 ids,vec3 p){
 uvec2 tree=lightRange();
 uint lo=0u,hi=tree.y;
 while(lo<hi){
    uint m=lo+(hi-lo)/2u;
    uvec3 f=lightFace(tree,m);
    if(all(equal(f,ids))){
       uint k=uint(buf[heapBase(tree)+2u*(heapWidth(tree)+m)+1u].z);
       float prob=1.;
       while(k>1u){
          float q=leftMass(tree,k/2u,p);
          prob*=((k&1u)==0u?q:1.-q);
          k/=2u;
       }
       return prob;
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
vec3 previousDirection=vec3(0),firstDiffuse=vec3(0);
vec3 guideAxis(vec3 p,vec3 N){
 if(dot(previousDirection,N)>0.)return previousDirection;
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
vec3 sampleDiffuse(vec3 p,vec3 N,inout uint seed,out float pdf,float conditionalU){
 vec3 axis=sample1(seed)<.5?N:guideAxis(p,N);
 float u=conditionalU>=0.?conditionalU:sample1(seed),v=sample1(seed);
 vec3 l=normalize(frameDir(axis,sqrt(u),2.*PI*v));
 if(dot(firstDiffuse,firstDiffuse)==0.)firstDiffuse=l;
 pdf=diffusePdf(p,N,l);
 return l;
}

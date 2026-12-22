vec3 densityWeights(vec3 pdf){
 float peak=max(pdf.x,max(pdf.y,pdf.z));
 if(peak<=0.)return vec3(0);
 vec3 q=pdf/peak;
 MIS_TRIPLE
}
float mis(float a,float b){
 float scale=max(a,b);if(scale<=0.)return 0.;
 if(isinf(scale))return isinf(a)?1.:0.;
 MIS_BODY
}
float phaseHG(float cos_theta,float g){PHASE_BODY}
float hgCos(float g,float xi){SAMPLE_BODY return clamp(cos_theta,-1.,1.);}
const float spherePDF=1./(4.*PI);
vec3 sphere(inout uint seed){
 float z=2.*sample1(seed)-1.;
 return frameDir(vec3(0,0,1),z,2.*PI*sample1(seed));
}
struct Medium {vec3 lo;vec3 hi;vec3 absorb;vec3 scatter;float g;vec3 emission;};
MEDIA_SOURCE
vec2 segment(Medium m,vec3 p,vec3 d,float end){
 vec2 bounds=vec2(0,end);
 for(int k=0;k<3;k++){
   if(d[k]==0.){if(p[k]<m.lo[k]||p[k]>m.hi[k])return vec2(0);}
   else{
     float a=(m.lo[k]-p[k])/d[k],b=(m.hi[k]-p[k])/d[k];
     bounds=vec2(max(bounds.x,min(a,b)),min(bounds.y,max(a,b)));
   }
 }
 return bounds.y>bounds.x?bounds:vec2(0);
}
// Integrate a closed volume by visiting all forward ray crossings.
float mediumDistance(int j,Medium m,vec3 p,vec3 d,float end,float wanted,out float collision){
 collision=INF;
 vec2 box=segment(m,p,d,end);
 if(box.y<=box.x)return 0.;
 uint directory=floatBitsToUint(buf[pc.bank.x-1u-uint(findLSB(pc.mat.w))].z);
 uvec4 layoutInfo=floatBitsToUint(buf[directory+uint(j)]);
 if(layoutInfo.z!=0u){
    // Piecewise constant density, distance in optical units.
    ivec3 dims=floatBitsToInt(buf[layoutInfo.z].xyz);
    vec3 scale=vec3(dims)/(m.hi-m.lo);
    vec3 o=(p-m.lo)*scale,r=d*scale;
    ivec3 cell=clamp(ivec3(floor(o+box.x*r)),ivec3(0),dims-1);
    float cursor=box.x,sum=0.;
    for(int iter=0;iter<=dims.x+dims.y+dims.z;iter++){
       vec3 next=vec3(INF);
       for(int k=0;k<3;k++)if(r[k]!=0.)next[k]=(float(cell[k]+int(r[k]>0.))-o[k])/r[k];
       float until=max(cursor,min(box.y,min(next.x,min(next.y,next.z))));
       uint voxel=uint(cell.x+dims.x*(cell.y+cell.z*dims.y));
       float rho=buf[layoutInfo.z+1u+voxel/4u][voxel%4u];
       float mass=(until-cursor)*rho;
       if(rho>0.&&wanted<sum+mass){collision=cursor+(wanted-sum)/rho;return sum+mass;}
       sum+=mass;
       if(until>=box.y)break;
       for(int k=0;k<3;k++)if(next[k]<=until)cell[k]+=int(sign(r[k]));
       if(any(lessThan(cell,ivec3(0)))||any(greaterThanEqual(cell,dims)))break;
       cursor=until;
    }
    return sum;
 }
 if(layoutInfo.y==0u){
    if(wanted<box.y-box.x)collision=box.x+wanted;
    return box.y-box.x;
 }
 // For each exit add min(t,end), for each entry subtract it.
 // The integral is a sum of oriented intervals, including rays starting inside.
 if(wanted==INF){
    float sum=0.,err=0.;
    for(uint f=0u;f<layoutInfo.y;f++){
       uint base=layoutInfo.x+3u*f;
       vec3 a=buf[base].xyz,b=buf[base+1u].xyz,c=buf[base+2u].xyz;
       float t=tri(p,d,a,b,c);
       if(t==INF)continue;
       float span=clamp(t-box.x,0.,box.y-box.x);
       precise float term=(dot(cross(b-a,c-a),d)>0.?span:-span)-err;
       precise float next=sum+term;
       err=(next-sum)-term;sum=next;
    }
    return clamp(sum,0.,box.y-box.x);
 }
 float cursor=0.,insideLength=0.;
 for(uint stepNo=0u;stepNo<layoutInfo.y;stepNo++){
    float nearest=INF;
    bool exitFace=false;
    for(uint f=0u;f<layoutInfo.y;f++){
       uint base=layoutInfo.x+3u*f;
       vec3 a=buf[base].xyz,b=buf[base+1u].xyz,c=buf[base+2u].xyz;
       float t=tri(p,d,a,b,c);
       if(t>cursor&&t<nearest){nearest=t;exitFace=dot(cross(b-a,c-a),d)>0.;}
    }
    if(nearest==INF)break;
    if(exitFace){
       float chord=min(end,nearest)-cursor;
       if(wanted<insideLength+chord){collision=cursor+(wanted-insideLength);break;}
       insideLength+=chord;
    }
    if(nearest>=end)break;
    cursor=nearest;
 }
 return insideLength;
}
vec3 transmittance(vec3 p,vec3 d,float end,bool shadow){
 vec3 depth=vec3(0);
 for(int j=0;j<MEDIUM_COUNT;j++){
   Medium m=mediumAt(j);
   float unused;
   depth+=mediumDistance(j,m,p,d,end,INF,unused)*(m.absorb+(shadow?m.scatter:vec3(0)));
 }
 return exp(-depth);
}
vec3 sky(vec3 p,vec3 d,uint skip,inout uint rng){
 if(!clearSun(p,d,skip,rng))return vec3(0);
 return buf[pc.bank.x+1u].rgb*transmittance(p,d,INF,true);
}
uvec2 lightRange(){
 return floatBitsToUint(buf[pc.bank.x-1u-uint(findLSB(pc.mat.w))].xy);
}
LIGHT_PROGRAM
float microPdf(vec3 o,vec3 i,vec2 widths,bool transmit,float eta){
 if(o.z<=0.||min(widths.x,widths.y)<=0.)return 0.;
 bool refracting=i.z<0.;
 if(refracting&&!transmit)return 0.;
 vec3 v=o+(refracting?eta:1.)*i;
 if(dot(v,v)==0.)return 0.;
 vec3 h=normalize(v);if(h.z<0.)h=-h;
 float oh=dot(o,h),ih=dot(i,h);
 if(oh<=0.)return 0.;
 if(transmit){
   bool tir=eta*eta<=1.-oh*oh;
   if(tir==refracting||refracting&&ih>=0.)return 0.;
 }
 float D=1./(PI*widths.x*widths.y*sqr(dot(vec3(h.xy/widths,h.z),vec3(h.xy/widths,h.z))));
 float hPdf=D*2.*oh/(o.z+projectedLength(o,widths));
 return hPdf*(refracting?abs(ih)*eta*eta/dot(v,v):.25/oh);
}
float areaPdf(uvec3 ids,float dist,vec3 d,vec3 origin){
 vec3 x=point(ids.x);
 float areaCos=abs(dot(cross(point(ids.y)-x,point(ids.z)-x),d))*.5;
 float norm=areaCos;
 return norm>0.?lightMass(ids,origin)*dist*dist/norm:0.;
}
vec3 emissionAt(uvec3 ids,vec3 w){
 uvec3 a=floatBitsToUint(vec3(buf[pc.geo.x+ids.x].w,buf[pc.geo.x+ids.y].w,buf[pc.geo.x+ids.z].w));
 int count=int(buf[a.x+10u].z);
 vec3 value=vec3(0);
 for(int i=0;i<count;i++,a+=11u)value+=interp(a+9u,w).rgb*interp(a+10u,w).x;
 return value;
}
vec3 areaSample(vec3 origin,out vec3 l,out float pdf,inout uint rng,uint skip){
 uvec2 lights=lightRange();
 pdf=0.;l=vec3(0);
 if(lights.y==0u)return vec3(0);
 uint pick=chooseLight(lights,origin,rng);
 uvec3 ids=floatBitsToUint(buf[lights.x+pick].xyz);
 float a=sqrt(sample1(rng)),b=sample1(rng);
 vec3 dest=(1.-a)*point(ids.x)+a*((1.-b)*point(ids.y)+b*point(ids.z));
 float distance=length(dest-origin);
 if(distance==0.)return vec3(0);
 l=(dest-origin)/distance;
 vec3 normal;uint tag;int alpha=0;
 float t=visibleHit(origin,l,normal,tag,skip,rng,alpha);
 if(t<=0.||t==INF||any(notEqual(hitIds,ids)))return vec3(0);
 pdf=areaPdf(ids,t,l,origin);
 return emissionAt(ids,hitWeights)*transmittance(origin,l,t,true);
}
vec3 diffuseSky(vec3 p,vec3 N,vec3 wi,vec3 color,float rough,inout uint seed){
 vec3 direction;float pdf;
 vec3 result=areaSample(offsetPoint(p,N),direction,pdf,seed,0xffffffffu);
 if(pdf>0.)result*=color*roughDiffuse(color,rough,N,wi,direction)*mis(pdf,diffusePdf(p,N,direction))/pdf;
 else result=vec3(0);
 vec3 l=sphere(seed);
 float cosine=dot(N,l);
 if(cosine<=0.)return result;
 vec3 Li=sky(offsetPoint(p,N),l,0xffffffffu,seed);
 return result+color*roughDiffuse(color,rough,N,wi,l)*Li*mis(spherePDF,diffusePdf(p,N,l))/spherePDF;
}
bool advancePath(inout vec3 p,inout vec3 d,vec3 sun,inout uint rng,inout int transparent,
  inout int volumes,int channel,int bounce,ivec3 surfaceCounts,uint skip,float forwardPdf,out float emissionWeight,
  inout vec3 L,inout vec3 throughput,out vec3 n,out uint id){
 emissionWeight=1.;
 for(int iteration=0;iteration<=VOLUME_LIMIT;iteration++){
   int ahead=transparent;
   float t=visibleHit(p,d,n,id,skip,rng,ahead);
   if(t<0.)return false;
   int collision=-1;
   for(int j=0;j<MEDIUM_COUNT;j++){
     Medium m=mediumAt(j);
     if(m.scatter[channel]<=0.)continue;
     float candidate;
     mediumDistance(j,m,p,d,t,free_path(sample1(rng),m.scatter[channel]),candidate);
     if(candidate<t){collision=j;t=candidate;}
   }
   for(int j=0;j<MEDIUM_COUNT;j++){
      Medium m=mediumAt(j);
      if(!any(greaterThan(m.emission,vec3(0))))continue;
      float picked;
      float mass=mediumDistance(j,m,p,d,t,INF,picked);
      if(mass<=0.)continue;
      // Integrate over optical mass. The outer flight already accounts for scattering survival.
      // Uniform, absorption and extinction proposals share the same measure.
      float rate=m.absorb[channel], extinction=rate+m.scatter[channel];
      bool distinct=extinction>rate && rate>0.;
      vec3 rates=vec3(0.,rate>0.?rate:extinction,distinct?extinction:0.);
      uvec2 tree=lightRange();
      uint directory=floatBitsToUint(buf[pc.bank.x-1u-uint(findLSB(pc.mat.w))].z);
      uvec4 layoutInfo=floatBitsToUint(buf[directory+uint(j)]);
      bool angular=false;
      vec4 params=vec4(0);
      if(tree.y>0u && layoutInfo.y==0u && layoutInfo.z==0u){
         vec3 center=centerLight(tree,chooseLight(tree,p,rng));
         angular=angularRange(center-(p+d*segment(m,p,d,t).x),d,mass,params);
      }
      for(int strategy=0;strategy<3;strategy++){
         bool useAngle=angular && strategy==2;
         if(!useAngle && strategy!=0 && rates[strategy]<=0.)continue;
         float u=sample1(rng);
         float x=useAngle?angularSample(params,u,mass):(strategy==0?u*mass:free_path(u,rates[strategy]));
         if(x>=mass)continue;
         vec3 pdf=rates*exp(-rates*x);
         pdf.x=1./mass;
         if(angular)pdf.z=angularDensity(params,x);
         float own=pdf[strategy];
         if(own<=0.)continue;
         mediumDistance(j,m,p,d,t,x,picked);
         if(picked<INF)L+=throughput*m.emission*transmittance(p,d,picked,false)*(densityWeights(pdf)[strategy]/own);
      }
   }
   throughput*=transmittance(p,d,t,false);
   if(collision<0){
      if(t==INF){L+=throughput*(forwardPdf>0.?mis(forwardPdf,spherePDF):1.)*buf[pc.bank.x+1u].rgb;return false;}
      if(forwardPdf>0.)emissionWeight=mis(forwardPdf,areaPdf(hitIds,t,d,p));
      transparent=ahead;p+=t*d;n=shadingNormal(n);return true;
   }
   if(JOINT_STOP)return false;
   volumes++;p+=t*d;skip=0xffffffffu;
   float g=mediumAt(collision).g;
   if(clearSun(p,sun,skip,rng))
      L+=throughput*phaseHG(dot(d,sun),g)*pc.tint.rgb*pc.light.y*transmittance(p,sun,INF,true);
   vec3 lightDir;float areaDensity;
   vec3 areaLight=areaSample(p,lightDir,areaDensity,rng,0xffffffffu);
   if(areaDensity>0.){
     float phase=phaseHG(dot(d,lightDir),g);
     L+=throughput*areaLight*phase*mis(areaDensity,phase)/areaDensity;
   }
   vec3 l=sphere(rng);
   float q=phaseHG(dot(d,l),g);
   L+=throughput*sky(p,l,skip,rng)*q*mis(spherePDF,q)/spherePDF;
   float c=hgCos(g,sample1(rng));
   d=normalize(frameDir(d,c,2.*PI*sample1(rng)));
   forwardPdf=phaseHG(c,g);
 }
 return false;
}

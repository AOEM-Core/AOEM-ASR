float safe_divide(float a,float b){return b==0.?0.:a/b;}
bool finite3(vec3 v){return !any(isnan(v))&&!any(isinf(v));}
float hLambda(float a2,float c){return .5*(sqrt(1.+a2*max(0.,1.-c*c)/max(1e-38,c*c))-1.);}
float hG(float a2,float a,float b){return 1./(1.+hLambda(a2,a)+hLambda(a2,b));}
vec2 hPair(inout uint seed){float x=sample1(seed);float y=sample1(seed);return vec2(x,y);}
float hFresnel(float ci,float eta,out float ct){
 ct=-safeRoot(1.-(1.-ci*ci)/(eta*eta));return fresnel(ci,eta);
}
vec3 sample_wh(float r,vec3 wi,vec3 wm,vec2 xi){
 mat3 basis=localFrame(wm,vec3(0),0.);
 return basis*sampleVisible(transpose(basis)*wi,r,r,xi);
}
float hScale(float mu,float rough,float eta){
 vec3 p=clamp(vec3(rough,safeRoot(mu),sqrt(abs((eta-1.)/(eta+1.)))),0.,1.)*31.;
 uvec3 ijk=uvec3(p);
 vec3 f=fract(p);
 float result=0.;
 for(uint i=0u;i<8u;i++){
   uvec3 signBits=(uvec3(i)>>uvec3(0,1,2))&1u;
   vec3 w=mix(1.-f,f,vec3(signBits));
   uvec3 k=min(ijk+signBits,uvec3(31));
   uint j=k.x+32u*(k.y+32u*k.z)+(eta<1.?32768u:0u);
   result+=w.x*w.y*w.z*buf[pc.bank.x+2u+768u+j/4u][j%4u];
 }
 return 1./result;
}
GENERATED
vec3 fullHuang(vec3 major,float coverage,float aspect,vec3 radial,vec3 T,vec3 V,vec3 L,float rough,float tilt,float eta,vec3 weights,vec3 sigma,inout uint seed){
 vec3 X=cross(T,V);
 if(dot(X,X)==0.)return vec3(0);
 X=normalize(X);
 float h=-dot(X,radial);
 if(aspect!=1.)X=normalize(major-dot(major,T)*T);
 if(aspect>1.)aspect=1./aspect;
 if(aspect<=0.)return vec3(0);
 mat3 frame=mat3(X,T,normalize(cross(X,T)));
 vec3 wi=transpose(frame)*V,wo=transpose(frame)*L;
 if(cos_theta(wo)==0.||tan(tilt)*tan_theta(wo)<-1.)return vec3(0);
 float arg=max(-tan(tilt)*tan_theta(wi),0.);
 if(arg>=1.)return vec3(0);
 float radius=safeRoot(1.-(1.-aspect*aspect)*sqr(wi.x)/(sqr(wi.x)+sqr(wi.z)));
 if(abs(h)>=radius)return vec3(0);
 float phi=aspect==1.?0.:dir_phi(wi),angle=acos(arg);
 vec2 span=vec2(phi_to_h(phi+angle,aspect,wi),phi_to_h(phi-angle,aspect,wi));
 float dh=2.;
 if(coverage<radius){
    vec2 pixelSpan=clamp(vec2(h-coverage,h+coverage),-radius,radius);
    dh=(pixelSpan.y-pixelSpan.x)/radius;
    span=vec2(max(span.x,pixelSpan.x),min(span.y,pixelSpan.y));
 }
 span=clamp(span/radius,-.999,.999);
 if(span.x>=span.y||dh<=0.)return vec3(0);
 vec3 response=h_r(wi,wo,rough,eta,tilt,aspect,weights,sigma,span,seed);
 response+=h_residual(wi,wo,rough,eta,tilt,aspect,weights,sigma,span,seed);
 return response/(dh*cos_theta(wi));
}

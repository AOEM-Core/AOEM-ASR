// Based on Blender Cycles (Apache-2.0), Chiang et al.
float sqr(float x){return x*x;}
VDH_SOURCE
MAP_v
MAP_s
MAP_m0_roughness
float chiang_logistic(float x,float s){
float t0=0.0;
float t1=x;
float t2=abs(t1);
float t3=t0-t2;
float t4=s;
float t5=t3/t4;
float t6=exp(t5);
float t7=1.0;
float t8=t7+t6;
float t9=t8*t8;
float t10=t4*t9;
float t11=t6/t10;
return t11;
}
float bsdf_principled_hair_albedo_roughness_scale(float azimuthal_roughness){
float t0=0.245;
float t1=azimuthal_roughness;
float t2=t0*t1;
float t3=5.574;
float t4=t2+t3;
float t5=t4*t1;
float t6=10.73;
float t7=t5-t6;
float t8=t7*t1;
float t9=2.532;
float t10=t8+t9;
float t11=t10*t1;
float t12=0.215;
float t13=t11-t12;
float t14=t13*t1;
float t15=5.969;
float t16=t14+t15;
return t16;
}
float logistic_cdf_branch(float arg){
float t0=1.0;
float t1=arg;
float t2=exp(t1);
float t3=t0+t2;
float t4=t0/t3;
return t4;
}
FREE_SOURCE
float variance_factor(float random,float random_roughness){
float t0=1.0;
float t1=2.0;
float t2=random;
float t3=0.5;
float t4=t2-t3;
float t5=t1*t4;
float t6=random_roughness;
float t7=t5*t6;
float t8=t0+t7;
return t8;
}
float ggx_D(float alpha2,float cos_NH){
float t0=alpha2;
float t1=3.1415927410125732;
float t2=1.0;
float t3=cos_NH;
float t4=t3*t3;
float t5=t2-t4;
float t6=t0*t4;
float t7=t5+t6;
float t8=t7*t7;
float t9=t1*t8;
float t10=t0/t9;
return t10;
}
float bessel_I0(float x){
  x = sqr(x);
  float val = 1.0 + 0.25 * x;
  float pow_x_2i = sqr(x);
  float i_fac_2 = 1;
  float pow_4_i = 16;
  for (int i = 2; i < 10; i++) {
    i_fac_2 *= i * i;
    float newval = val + pow_x_2i / (pow_4_i * i_fac_2);
    if (val == newval) {
      return val;
    }
    val = newval;
    pow_x_2i *= x;
    pow_4_i *= 4;
  }
  return val;}
float log_bessel_I0(float x){
  if (x > 12.0) {
    /* log(1/x) == -log(x) if x > 0.
     * This is only used with positive cosines. */
    return x + 0.5 * (1. / (8.0 * x) - 1.8378770664093453 - log(x));
  }
  return log(bessel_I0(x));}

float cosFromSin(float x){return sqrt(max(0.,1.-x*x));}
float longitudinal(float sin_theta_i,float cos_theta_i,float sin_theta_o,float cos_theta_o,float v){
  const float inv_v = 1.0 / v;
  const float cos_arg = cos_theta_i * cos_theta_o * inv_v;
  const float sin_arg = sin_theta_i * sin_theta_o * inv_v;
  if (v <= 0.1) {
    const float i0 = log_bessel_I0(cos_arg);
    const float val = exp(i0 - sin_arg - inv_v + 0.6931 + log(0.5 * inv_v));

    return val;
  }
  const float i0 = bessel_I0(cos_arg);
  const float val = (exp(-sin_arg) * i0) / (sinh(inv_v) * 2.0 * v);

  return val;}
float azShift(int p,float gamma_o,float gamma_t){
  return 2.0 * p * gamma_t - 2.0 * gamma_o + p * 3.141592653589793;}
float wrapAz(float a){
  return (a + 3.141592653589793) - 6.283185307179586 * floor((a + 3.141592653589793) / 6.283185307179586) - 3.141592653589793;}
OREN_SOURCE
vec3 safeRatio(vec3 a,vec3 b){vec3 x;for(int k=0;k<3;k++)x[k]=b[k]>0.?a[k]/b[k]:0.;return x;}
vec3 huangTail(float T,float R,vec3 A){HUANG_SOURCE}
vec3 fullHuang(vec3 major,float coverage,float aspect,vec3 radial,vec3 T,vec3 V,vec3 L,float rough,float tilt,float eta,vec3 weights,vec3 albedo,inout uint seed);
vec3 concentration(float eumelanin,float pheomelanin){CONCENTRATION_SOURCE}
vec3 fiberResponse(vec4 pigment,vec3 major,float coverage,inout uint seed,bool huang,vec3 weights,vec3 radial,vec3 albedo,vec4 params,float random_roughness,float random,float eta,vec3 tangent,vec3 view,vec3 key){
float factor=variance_factor(random,random_roughness);
 float az=clamp(params.y*factor,.001,1.);
 float rough=clamp(params.x*factor,.001,1.);
 float v=chiang_v(rough),s=chiang_s(az),m0=chiang_m0_roughness(clamp((1.-params.z)*rough,.001,1.));
 float alpha=-params.w;
 vec3 coefficient=log(max(albedo,vec3(uintBitsToFloat(0x00800000u))))/bsdf_principled_hair_albedo_roughness_scale(az);
 vec3 absorption=coefficient*coefficient;
 if(pigment.w==2.)absorption=pigment.xyz;
 if(pigment.w==1.){
    float melanin=-log(max(1.-pigment.x*variance_factor(random,clamp(pigment.z,0.,1.)),.0001));
    absorption+=concentration(melanin*(1.-pigment.y),melanin*pigment.y);
 }
 if(huang)return fullHuang(major,coverage,params.z,radial,tangent,view,key,rough,alpha,eta,weights,absorption,seed);
 float sin_theta_o=clamp(dot(tangent,view),-1.,1.),cos_theta_o=cosFromSin(sin_theta_o);
 float si=clamp(dot(tangent,key),-1.,1.),ci=cosFromSin(si);
 float angles[6];

  const float sin_1alpha = sin(alpha);
  const float cos_1alpha = cosFromSin(sin_1alpha);
  const float sin_2alpha = 2.0 * sin_1alpha * cos_1alpha;
  const float cos_2alpha = sqr(cos_1alpha) - sqr(sin_1alpha);
  const float sin_4alpha = 2.0 * sin_2alpha * cos_2alpha;
  const float cos_4alpha = sqr(cos_2alpha) - sqr(sin_2alpha);

  angles[0] = sin_theta_o * cos_2alpha - cos_theta_o * sin_2alpha;
  angles[1] = abs(cos_theta_o * cos_2alpha + sin_theta_o * sin_2alpha);
  angles[2] = sin_theta_o * cos_1alpha + cos_theta_o * sin_1alpha;
  angles[3] = abs(cos_theta_o * cos_1alpha - sin_theta_o * sin_1alpha);
  angles[4] = sin_theta_o * cos_4alpha + cos_theta_o * sin_4alpha;
  angles[5] = abs(cos_theta_o * cos_4alpha - sin_theta_o * sin_4alpha);
 float phi=atan(dot(cross(view,key),tangent),dot(view,key)-si*sin_theta_o);
 vec3 lateral=cross(tangent,view);
 float sin_gamma_o=clamp(dot(radial,lateral)/max(length(lateral),EPSILON),-1.,1.);
 float cos_theta_t=cosFromSin(sin_theta_o/eta);
 FIBER_SOURCE
 float f=fresnel(cos_theta_o*cos_gamma_o,eta);
 vec3 T=exp(-absorption*FIBER_DISTANCE);
 vec3 Ap[4];Ap[0]=vec3(f);
 ATTENUATION_SOURCE

 float norm=1.-2.*logistic_cdf_branch(3.141592653589793/s);
 vec3 sum=Ap[3]*longitudinal(si,ci,sin_theta_o,cos_theta_o,4.*v)/(2.*3.141592653589793);
 for(int i=0;i<3;i++){
   float m=longitudinal(si,ci,angles[2*i],angles[2*i+1],i==0?m0:i==1?.25*v:4.*v);
   sum+=Ap[i]*m*chiang_logistic(wrapAz(phi-azShift(i,gamma_o,gamma_t)),s)/norm;
 }
 return sum;
}
vec3 frameDir(vec3 n,float c,float a){
 vec3 t=normalize(cross(n,abs(n.x)<abs(n.y)?vec3(1,0,0):vec3(0,1,0)));
 return n*c+sqrt(max(0.,1.-c*c))*(t*cos(a)+cross(n,t)*sin(a));
}
bool walk(uint id,inout vec3 p,inout vec3 N,vec3 color,vec3 radius,inout uint rng,out vec3 gain){
 int ch=min(2,int(sample1(rng)*3.));
 float sigma=1./max(radius[ch],1e-16);
 float alpha=walkAlpha(color[ch]);
 gain=vec3(0);gain[ch]=3.;
 vec3 x=offsetPoint(p,-N);
 float u=sample1(rng);
 vec3 dir=frameDir(-N,sqrt(u),2.*PI*sample1(rng));
 uint region=floatBitsToUint(buf[pc.geo.z+id].w);
 for(int j=0;j<WALK_LIMIT;j++){
   float stepLength=free_path(sample1(rng),sigma);
   vec3 normal;uint hit;
   float t=traceRegion(x,dir,normal,hit,region,0xffffffffu);
   if(t==INF)return false;
   if(t<=stepLength){
     p=x+t*dir;N=dot(normal,dir)>0.?normal:-normal;return true;
   }
   if(sample1(rng)>=alpha)return false;
   x+=stepLength*dir;
   float c=2.*sample1(rng)-1.;
   dir=frameDir(dir,c,2.*PI*sample1(rng));
 }
 return false;
}
float smith(float c,float a2){
 return 2.*c/max(EPSILON,c+sqrt(a2+(1.-a2)*c*c));
}
float directSpec(float r,float nh,float nl,float nv){
 if(r<=0.||nl<=0.||nv<=0.)return 0.;
 float a2=max(EPSILON,r*r*r*r);
 return ggx_D(a2,nh)*smith(nl,a2)*smith(nv,a2)/(4.*nv);
}
vec3 coating(vec3 tint,float weight,float f){
 return mix(vec3(1),tint*(1.-f),weight);
}
float spectralAt(uint i){
 return buf[pc.bank.x+2u+i/4u][i%4u];
}
vec3 sensitivity(float opd){
 float x=clamp(2.*PI*opd/60000.,0.,1.)*511.;
 uint i=uint(x),j=min(i+1u,511u);
 vec3 S;
 for(uint c=0u;c<3u;c++)S[c]=mix(spectralAt(c*512u+i),spectralAt(c*512u+j),fract(x));
 return S;
}
vec2 polarized(float cos_theta_i,float eta,out float transmitted,out vec2 phase){
 float eta_cos_theta_t_sq=sqr(eta)-(1.-sqr(cos_theta_i));
 if(eta_cos_theta_t_sq<=0.){transmitted=0.;phase=vec2(1);return vec2(1);}
 cos_theta_i=abs(cos_theta_i);
 float cos_theta_t=-sqrt(eta_cos_theta_t_sq)/eta;
 transmitted=cos_theta_t;
 AMPLITUDES
 vec2 r=vec2(r_s,r_p);
 phase=mix(vec2(-1),vec2(1),greaterThanEqual(r,vec2(0)));
 return r*r;
}
vec3 airy(float R12,float R23,float OPD,float phasor){
 AIRY_INIT
 float accumulator=phasor;
 vec3 R=vec3(Rs+R12);
 float Cm=Rs-T121;
 for(int m=1;m<4;m++){
   Cm*=r123;
   R+=Cm*2.*accumulator*sensitivity(float(m)*OPD);
   accumulator*=phasor;
 }
 return R;
}
vec3 filmF(float ci,float substrate,float thickness,float eta){
 float film=mix(1.,eta,smoothstep(0.,1.,thickness));
 float ct,exitCos;vec2 p,q;
 vec2 top=polarized(ci,film,ct,p);
 if(all(equal(top,vec2(1))))return vec3(1);
 vec2 bottom=polarized(-ct,substrate/film,exitCos,q);
 if(all(equal(bottom,vec2(1))))return vec3(1);
 float opd=-2.*film*thickness*ct;
 return clamp(.5*(airy(top.x,bottom.x,opd,-p.x*q.x)+airy(top.y,bottom.y,opd,-p.y*q.y)),0.,1.);
}
vec3 specColor(vec2 layer,vec4 al,vec4 base,vec4 tint,float c,float eta){
 if(layer.x>0.)return filmF(c,eta,layer.x,layer.y);
 vec3 die=min(vec3(1),2.*base.w*tint.rgb*fresnel(c,eta));
 return mix(die,mix(al.rgb,vec3(1),pow(1.-c,5.)),base.y);
}





float safeRoot(float x){return sqrt(max(0.,x));}
vec3 sampleVisible(vec3 wi,float alpha_x,float alpha_y,vec2 rand){VNDF_SOURCE}
vec2 axesGGX(float roughness,float anisotropic){
 float aspect=ASPECT_SOURCE;
 return sqr(roughness)*vec2(1./aspect,aspect);
}
mat3 localFrame(vec3 N,vec3 axis,float rotation){
 vec3 T=axis-dot(axis,N)*N;
 if(dot(T,T)<=EPSILON)T=cross(N,abs(N.x)<abs(N.y)?vec3(1,0,0):vec3(0,1,0));
 T=normalize(T);
 float a=2.*PI*rotation;
 T=T*cos(a)+cross(N,T)*sin(a);
 return mat3(T,cross(N,T),N);
}
float projectedLength(vec3 v,vec2 axes){
 return length(vec3(v.xy*axes,v.z));
}
float jointGGX(vec3 wo,vec3 wi,vec2 axes){
 float a=abs(wo.z),b=abs(wi.z);
 return 2.*a*b/max(uintBitsToFloat(0x00800000u),a*projectedLength(wi,axes)+b*projectedLength(wo,axes));
}
float anisoLight(vec3 wo,vec3 wi,vec2 axes){
 if(min(wo.z,wi.z)<=0.||min(axes.x,axes.y)<=0.)return 0.;
 vec3 h=normalize(wo+wi);
 vec3 q=vec3(h.xy/axes,h.z);
 float D=1./(PI*axes.x*axes.y*sqr(dot(q,q)));
 return D*jointGGX(wo,wi,axes)/(4.*wo.z);
}

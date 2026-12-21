#version 450
layout(std430,set=0,binding=0) readonly buffer Scene {vec4 data[];};
layout(push_constant) uniform Control {
 vec4 pose, camera, light, tint;
 uvec4 geo, hair, bank, draw;
} pc;
layout(location=0) out vec4 color;
layout(location=1) out vec2 fabric;
vec3 unpackN(float x){
 uint b=floatBitsToUint(x);
 return vec3(uvec3(b,b>>10,b>>20)&1023u)/511.-1.;
}
vec3 lut(int n){return data[pc.bank.y+n].xyz;}
vec3 displayRGB(vec3 c){
 vec3 p=48.*pow(clamp(c*.125,0.,1.),vec3(1./3.));
 ivec3 k=min(ivec3(p),ivec3(47));
 vec3 w=p-vec3(k);
 int a=k.z+49*k.y+2401*k.x;
 return mix(mix(mix(lut(a),lut(a+1),w.z),mix(lut(a+49),lut(a+50),w.z),w.y),
 mix(mix(lut(a+2401),lut(a+2402),w.z),mix(lut(a+2450),lut(a+2451),w.z),w.y),w.x);
}
vec4 pointAt(uint k,bool scalp){
 uvec2 offset=scalp?pc.hair.xy:pc.geo.xy;
 return mix(data[offset.x+k],data[offset.y+k],pc.pose.z);
}
float shadow(vec3 q){
 vec2 xy=512.+q.xy*2.8;
 if(any(lessThan(xy,vec2(4)))||any(greaterThan(xy,vec2(1019))))return 0.;
 float sum=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
    ivec2 s=ivec2(xy)+ivec2(i,j)*2;
    float h=data[pc.bank.z+s.x+1024*s.y].x;
    sum+=smoothstep(1.,5.,h-q.z-220.);
 }
 return sum/9.;
}
void main(){
 uint id=gl_VertexIndex;
 fabric=vec2(-1.);
 if(pc.pose.w>=2.){
    gl_Position=vec4(id==1?3.:-1.,id==2?3.:-1.,.1,1.);
    color=vec4(1);return;
 }
 bool depth=pc.pose.w==1.;
 float tick=pc.light.x;
 int a=2*int(tick);
 vec2 rot=normalize(mix(data[a].yz,data[a+2].yz,fract(tick)));
 vec3 key=normalize(vec3(mat2(rot.x,rot.y,-rot.y,rot.x)*vec2(-.424168,-.734138),pc.light.z));
 vec3 sx=normalize(cross(vec3(0,0,1),key));
 vec3 sy=cross(key,sx);
 vec3 side=vec3(cos(pc.camera.x),sin(pc.camera.x),0);
 vec3 view=vec3(side.y,-side.x,0)*cos(pc.camera.y)+vec3(0,0,sin(pc.camera.y));
 vec3 up=cross(view,side);
 if(depth){side=sx;up=-sy;view=key;}
 bool strand=id>=pc.geo.z;
 bool scalp=id>=pc.hair.z;
 uint j=strand?(id-(scalp?pc.hair.z:pc.geo.z))/2u:id;
 if(strand&&!scalp)j+=pc.geo.z;
 vec4 v0=pointAt(j,scalp);
 precise vec3 p=v0.xyz;
 if(!strand){
    vec3 x=data[pc.geo.x+j].xyz,y=data[pc.geo.y+j].xyz;
    if(x.z==0.||y.z==0.)p=x+y;
 }
 vec3 T=vec3(0);
 int kind=0;
 if(strand){
    int flags=int(v0.w);
    kind=flags/4;
    T=normalize(pointAt(j+uint((flags&2)!=0),scalp).xyz-pointAt(j-uint((flags&1)!=0),scalp).xyz);
    vec3 axis=cross(T,view);
    float radius=fract(v0.w)*(kind==0?1.75:1.05);
    p+=axis*inversesqrt(max(dot(axis,axis),.000001))*radius*(((id-pc.geo.z)&1u)==0u?-1.:1.);
 }
 vec3 q=p-vec3(.5,-18,777);
 vec3 sunP=vec3(dot(q,sx),dot(q,sy),dot(q,key));
 if(depth){
    gl_Position=vec4((sunP.xy*2.8+512.)/vec2(960,540)-1.,.5-sunP.z*.001,1.);
    color=vec4(sunP.z+220.,0,0,1);return;
 }
 precise vec4 clip=vec4(dot(q,side)*pc.camera.z/314.,(pc.camera.w-dot(q,up))*pc.camera.z/176.625,.5-dot(q,view)*.0008,1.);
 gl_Position=clip;
 vec3 shade;
 float gain=pc.light.y;
 vec3 castLight=pc.tint.xyz*gain;
 if(strand){
    vec3 h=normalize(key+view);
    float glint=pow(max(0.,1.-pow(abs(dot(h,T)),2.)),25.);
    float seed=fract(sin(float(int(j)/32)*12.3)*312.1);
    float crown=smoothstep(-35.,145.,q.z);
    vec3 N=normalize(q-vec3(0,10,28));
    float broad=.32+.68*max(0.,dot(N,key));
    shade=vec3(.060,.041,.033)*(.62+.38*seed)*(.48+.7*crown)*(.65+castLight*broad);
    shade*=vec3(.79,.87,.96)*(.81+.19*crown);
    shade+=vec3(.087,.081,.078)*castLight*glint*broad*(.35+.65*crown);
    if(kind!=0)shade=kind==2?vec3(.096,.048,.035):vec3(.022,.012,.008);
 }else{
    vec3 N=normalize(mix(unpackN(data[pc.geo.x+id].w),unpackN(data[pc.geo.y+id].w),pc.pose.z));
    vec4 al=data[pc.geo.w+id];
    int region=int(al.w);
    vec3 base=al.rgb;
    vec3 key0=vec3(-.424168,-.734138,.53021);
    float nd=dot(N,key);
    float wrap=clamp((nd+.38)/1.38,0.,1.);
    float vis=1.-.58*shadow(sunP);
    float old=clamp((dot(N,key0)+.38)/1.38,0.,1.);
    vec3 rest=data[pc.bank.x+id].xyz;
    float jaw=smoothstep(8.,24.,abs(rest.x));
    if(region==1){
        float back=smoothstep(-37.,-4.,rest.y);
        base=mix(base,vec3(.51,.30,.247),back*.80);
    }
    if(region==2)base=vec3(.51,.421,.355);
    if(region==3)base=vec3(.168,.039,.038);
    if(region==9){
        fabric=al.xy;
        base=vec3(.51,.54,.62);
    }
    if(region==10)base=mix(vec3(.52,.33,.29),vec3(.85,.86,.92),al.z);
    if(region==1){
        float ear=smoothstep(62.,77.,abs(rest.x))*smoothstep(-32.,-10.,rest.y);
        base=mix(base,al.rgb*vec3(1.,.76,.73)*(.44+.68*old),ear);
        base=mix(base,vec3(.52,.33,.29),1.-smoothstep(716.,731.,rest.z));
    }
    shade=base*(.62+.82*wrap*castLight*vis)/(.62+.82*old);
    if(region==9)shade=base*(.57+.65*wrap*castLight*vis);
    if(region==10||region==1){
        float neck=region==10?1.:1.-smoothstep(719.,733.,rest.z);
        float occlusion=1.-.22*smoothstep(689.,729.,p.z);
        vec3 neckBase=region==10?base:vec3(.52,.33,.29);
        shade=mix(shade,neckBase*occlusion*(.72+.53*wrap*castLight*(.68+.32*vis)),neck);
    }
    if(region==1){
        float rough=data[pc.hair.w+id/4u][id%4u];
        float nh=clamp(dot(N,normalize(key+view)),0.,1.);
        float spec=distribution(nh,rough)*.009*max(0.,nd)*vis;
        shade+=castLight*spec;
        shade+=vec3(.06,.017,.008)*max(0.,-nd)*smoothstep(56.,77.,abs(rest.x));
    }
    if(region==8){
        vec3 n=normalize(vec3(N.x,N.y,N.z));
        float f=pow(1.-max(0.,dot(n,view)),5.);
        shade=mix(base*(.7+.3*castLight),vec3(.34),.005+.17*f);
        shade+=castLight*pow(max(0.,dot(n,normalize(key+view))),760.)*1.1;
    }
 }
 color=vec4(pc.tint.w>0.?shade:displayRGB(shade*pc.light.w),1.);
}

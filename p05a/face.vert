#version 450
layout(std430,set=0,binding=0) readonly buffer Scene { vec4 data[]; };
layout(push_constant) uniform Frame { vec4 state; vec4 view; vec4 sun; vec4 extra; } pc;
layout(location=0) out vec4 pixel;
const vec3 lights[3]=vec3[3](vec3(-.424168,-.734138,.530210),vec3(.696816,-.687001,.206100),vec3(.364770,.607950,.705223));
const vec3 color[3]=vec3[3](vec3(1,.935,.865),vec3(1,.925,.936),vec3(.91,.953,1));
// HELPERS
vec3 surface(int lut,int id,vec3 n,vec3 V,vec4 rot,float gain,float t){
    int count=int(pc.sun.w),offset=lut+2056,key=offset+13*count;
    int wet=key+9*count,views=wet+2*count,start=0,end=1,coeff=0;
    vec4 r=vec4(pc.sun.z,0,0,0);
    // RESPONSE
    return rgb;
}
vec3 normal(vec4 p) {
    uint b=floatBitsToUint(p.w);
    return vec3(uvec3(b,b>>10,b>>20)&1023u)/511.-1.;
}
vec3 shade(vec3 n,vec3 v,vec3 albedo,vec2 rot,float gain,int mode){
    vec3 total=.36*albedo;
    for(int i=0;i<3;i++){
        vec3 L=lights[i];
        L.xy=mat2(rot.x,rot.y,-rot.y,rot.x)*L.xy;
        float power=i==0?1.93*gain:(i==1?.68:1.05);
        float nl=max(0.,dot(n,L));
        vec3 delta=nl*albedo/3.14159265;
        if(mode==0){
            vec3 h=normalize(L+v);
            float nh=max(0.,dot(n,h)),nv=max(.001,dot(n,v)),a2=.0625;
            float d=a2/(3.14159265*pow(1.+nh*nh*(a2-1.),2.));
            float f=.028+.972*pow(1.-clamp(dot(h,v),0.,1.),5.);
            float g=nl/(nl*.72+.28)*nv/(nv*.72+.28);
            delta=(1.-f)*delta+vec3(d*f*g/(4.*nv));
        }else if(mode==1){
            float a=exp(7.286934*(clamp(dot(n,normalize(v+2.*L)),0.,1.)-1.));
            float b=exp(3.160019*(clamp(dot(L,v)-dot(n,v),0.,1.)-1.));
            delta+=vec3(.007391,.007519,.006851)*a+vec3(.022469,.009769,.009185)*b;
        }
        total+=power*color[i]*delta;
    }
    return total;
}
void main(){
    int n=int(pc.state.x),id=gl_VertexIndex,mode=int(pc.state.w);
    float key=pc.state.y;
    int idx=1028+8*n+id+int(key)*n;
    vec4 a=data[idx],b=data[idx+(key<8.?n:0)];
    // The D87 inner lip is disabled at closure. Never interpolate through the world origin.
    if(key>0. && all(equal(a.xyz,vec3(0)))) a=b;
    vec3 p=mix(a.xyz,b.xyz,fract(key)),N=normalize(mix(normal(a),normal(b),fract(key)));
    float t=key/8.;
    vec3 v=vec3(pc.view.y,-pc.view.x,0);
    gl_Position=vec4(dot(p.xy-vec2(.5,-55.),pc.view.xy)/208.,(806.-p.z)/117.,(.5-dot(v,p)*.002),1.);
    int q=int(pc.sun.x)*2;
    vec4 h=mix(data[q],data[q+2],fract(pc.sun.x));
    vec2 rot=h.yz;
    int i=1028+4*id,j=i+n*4;
    vec4 base=mix(data[i],data[j],t);
    vec3 albedo=mix(data[i+1],data[j+1],t).rgb;
    vec3 slope=mix(data[i+2],data[j+2],t).rgb;
    vec3 angle=mix(data[i+3],data[j+3],t).rgb;
    vec3 rgb;
    float gain=pc.state.z;
    if(mode==0) rgb=shade(N,v,albedo,rot,gain,mode);
    else if(mode==4) rgb=base.rgb+(gain-1.)*slope+angle*abs(pc.sun.y/28.)*(pc.sun.y>0?base.w:1.);
    else {
        vec3 refView=vec3(0,-1,0);
        vec3 delta=shade(N,v,albedo,rot,(mode==3||mode==5)?1.:gain,mode)-shade(N,refView,albedo,vec2(1,0),1.,mode);
        rgb=base.rgb+delta+((mode==3||mode==5)?(gain-1.)*slope:vec3(0));
    }
    if(mode==5 && data[i+2].w>0.){
        vec3 transferred=surface(1028+17*n,int(data[i+1].w)-1,N,v,vec4(pc.view.xy,pc.view.zw),gain,t);
        rgb=mix(rgb,transferred,data[i+2].w);
    }
    pixel=vec4(max(rgb,vec3(0)),1.);
}

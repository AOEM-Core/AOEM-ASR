#version 450
layout(std430,set=0,binding=0) readonly buffer Surface { vec4 a[]; };
layout(push_constant) uniform Control { vec4 frame, geom, rotation, ref; } pc;
layout(location=0) out vec4 pixel;

vec3 normalAt(int i) {
    vec2 u=unpackSnorm2x16(floatBitsToUint(a[i].w));
    vec3 n=vec3(u,1.-abs(u.x)-abs(u.y));
    n.xy-=clamp(-n.z,0.,1.)*mix(vec2(-1),vec2(1),greaterThanEqual(n.xy,vec2(0)));
    return normalize(n);
}
void lookup(int base, out vec4 lo, out vec4 hi) {
    int i=base+2*(int(floor(pc.ref.w))%256),j=i+514;
    float t=fract(pc.ref.w);
    lo=mix(mix(a[i],a[i+2],t),mix(a[j],a[j+2],t),pc.ref.x);
    hi=mix(mix(a[i+1],a[i+3],t),mix(a[j+1],a[j+3],t),pc.ref.x);
}
vec3 project8(int base,vec4 lo,vec4 hi){
    vec3 y=vec3(0);
    for(int b=0;b<4;++b) y+=lo[b]*a[base+1+b].xyz+hi[b]*a[base+5+b].xyz;
    return y;
}
vec3 rotateSun(vec3 l,vec2 cs) {
    return vec3(l.x*cs.x-l.y*cs.y,l.x*cs.y+l.y*cs.x,l.z);
}
const vec3 KEY=vec3(-.424168,-.734138,.530210);
const vec3 FILL=vec3(.696816,-.687001,.206100);
const vec3 RIM=vec3(.364770,.607950,.705223);
vec4 lobe(vec3 n, vec3 v, vec3 l) {
    float nl=dot(n,l), d=clamp(dot(n,normalize(v+l)),0.,1.);
    float q=d*d*d*d,q8=q*q,q16=q8*q8;
    return vec4(max(nl,0.),clamp(nl+.5,0.,1.)*vec3(q,q16*q8,q16*q16*q16*q16));
}
vec3 glossy(int b,vec3 n,vec3 v,vec2 cs,float gain) {
    float f=1.-clamp(dot(n,v),0.,1.);
    vec4 h=1.93*gain*lobe(n,v,rotateSun(KEY,cs))
              +.68*lobe(n,v,rotateSun(FILL,cs))
              +1.05*lobe(n,v,rotateSun(RIM,cs));
    vec3 y=a[b].rgb+f*a[b+1].rgb+(f*f*f*f)*a[b+2].rgb;
    for(int k=0;k<4;++k)y+=h[k]*(a[b+3+k].rgb+f*a[b+7+k].rgb);
    return y;
}
float ambientOral(vec3 n,vec2 cs,float gain) {
    return 1.05+1.93*gain*max(.0,dot(n,rotateSun(KEY,cs)))
        +.68*max(.0,dot(n,rotateSun(FILL,cs)))+1.05*max(.0,dot(n,rotateSun(RIM,cs)));
}
void main(){
    vec4 g=pc.geom,rot=pc.rotation,r=pc.ref;
    int lut=int(pc.frame.x),head=lut+2056,coeff=head+1,key=coeff+11;
    int count=int(r.y),id=gl_VertexIndex,wet=key+9*count,oral=wet+6*count;
    int size=int(a[head].x),mat=oral+size*int(a[head].y);
    int pair=int(r.z)-1,start=pair/6,end=pair%6,mode=int(pc.frame.y);
    float t=2.*fract(r.z),gain=pc.frame.z;
    bool inner=id>=count;
    if(inner)id-=count;
    int diag=mat+26*size,pitch=int(a[head].z);
    int views=diag+pitch*int(a[head].y);
    if(inner && id>=size){
        int nearest=int(g.w<.5?g.x:g.y)/count;
        if(pc.frame.w>=0. && abs(g.w-.5)<.25)nearest=int(pc.frame.w)/count;
        int elem=id-size;
        id=int(a[diag+nearest*pitch+elem/4][elem%4]);
    }
    int stepSize=inner?size:count,offset=inner?oral:0;
    int i=offset+int(g.x)/count*stepSize+id,j=offset+int(g.y)/count*stepSize+id;
    vec3 p=mix(a[i].xyz,a[j].xyz,g.w)-vec3(.5,-87,746);
    vec3 n1=normalAt(i),n2=normalAt(j);
    vec3 n=mix(n1,n2,g.w);
    if(pc.frame.w>=0.) {
        int mid=offset+int(pc.frame.w)/count*stepSize+id;
        float k=4.*g.w*(1.-g.w);
        p+=k*(a[mid].xyz-.5*(a[i].xyz+a[j].xyz));
        n+=k*(normalAt(mid)-.5*(n1+n2));
    }
    n=normalize(n);
    vec3 V=vec3(rot.y,-rot.x,0);
    float depth=120.-dot(p,V);
    gl_Position=vec4(dot(p.xy,rot.xy)/40.,-p.z/30.,depth/240.,1.);
    if(inner){
        int left=start,right=end;
        float w=t;
        if(start==0 && end>0){
            int b=6+4*(end-1);
            // Independent aperture-dependent shading knots. No new pose or change to the rig.
            float q=64.*t;
            if(q<=1.) {left=right=b;w=0.;}
            else if(q<=4.) {left=b;right=b+1;w=(q-1.)/3.;}
            else if(q<=8.) {left=b+1;right=b+2;w=(q-4.)/4.;}
            else if(q<=32.) {left=b+2;right=b+3;w=(q-8.)/24.;}
            else {left=b+3;w=(q-32.)/32.;}
        }
        vec4 c=mix(a[mat+left*size+id],a[mat+right*size+id],w);
        float response=ambientOral(n,rot.zw,gain)/ambientOral(n,vec2(1,0),1.);
        vec3 rgb=c.rgb*mix(1.,response,c.a==5. ? .15 : (c.a==7. ? .35 : .75));
        if(mode==2)rgb=vec3(c.a,0,0);
        if(mode>=3)rgb=vec3(0.);
        pixel=vec4(rgb,depth);
        return;
    }
    vec4 lo,hi;
    int attr=int(g.z)+11*id,base=int(g.z)+11*count+id;
    vec3 baseColor=mix(a[base+start*count].rgb,a[base+end*count].rgb,t);
    lookup(lut,lo,hi);
    lo-=mix(a[lut],a[lut+514],r.x);
    hi-=mix(a[lut+1],a[lut+515],r.x);
    vec3 p02=baseColor*exp(project8(attr,lo,hi));
    if(mode==1) {pixel=vec4(p02,depth);return;}
    lookup(lut+1028,lo,hi);
    int kb=key+9*id;
    vec3 raw=a[kb].rgb+project8(kb,lo,hi);
    vec3 frac=clamp(raw,0.,1.);
    vec3 light=1.+(gain-1.)*frac;
    vec4 coat=mix(a[wet+start*count+id],a[wet+end*count+id],t);
    vec3 curr=vec3(0.),fixedView=vec3(0.);
    if(coat.w>.001){
        curr=coat.rgb*glossy(coeff,n,V,rot.zw,gain);
        fixedView=coat.rgb*glossy(coeff,n,vec3(0,-1,0),rot.zw,gain);
        vec3 residual=mix(a[views+start*count+id].rgb,a[views+end*count+id].rgb,t);
        float align=max(0.,rot.z)*max(0.,rot.z);
        float gate=align*align/(1.+abs(gain-1.));
        float side=clamp(2.*rot.y,-1.,1.);
        float delta=dot(residual.xy,max(vec2(-side,side),vec2(0.)));
        curr=max(vec3(0.),curr+gate*(residual.z+delta));
        fixedView=max(vec3(0.),fixedView+gate*residual.z);
    }
    // Replace just the directional change. The original absolute highlight stays single-counted.
    vec3 baseLight=p02*light;
    vec3 rgb=baseLight+coat.a*(curr-fixedView);
    if(mode==2)rgb=vec3(1.,coat.a,any(notEqual(raw,frac))?1.:0.);
    if(mode==3)rgb=curr;
    if(mode==4)rgb=fixedView;
    if(mode==5)rgb=baseLight;
    if(mode==6)rgb=coat.rgb*glossy(coeff,n,vec3(0,-1,0),vec2(1,0),1.);
    pixel=vec4(rgb,depth);
}

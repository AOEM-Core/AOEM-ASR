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
vec2 gazeAt(int state,uint off,uint side){
    if(state==6||state==8){
        uint slot=state==6?2u:4u;
        return (data[off+side+slot].xy-data[off+side].xy)*vec2(.75,.8);
    }
    if(state==9||state==10)return vec2(0.,state==9?2.9:-2.5);
    return vec2(0.);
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
 vec3 shellNormal=vec3(0);
 float thickness=0.;
 if(!strand&&pc.draw.w!=0u&&int(data[pc.geo.w+id].w)==8){
    uvec2 eyes=uvec2(data[pc.draw.w].xy);
    uint start=pc.draw.w+1u+id-eyes.x;
    vec4 ca=data[start+uint(pc.pose.x)*eyes.y],cb=data[start+uint(pc.pose.y)*eyes.y];
    vec3 outer=mix(ca.xyz,cb.xyz,pc.pose.z);
    shellNormal=normalize(mix(unpackN(ca.w),unpackN(cb.w),pc.pose.z));
    thickness=length(outer-p);
    p=outer;
 }
 if(!strand){
    vec3 x=data[pc.geo.x+j].xyz,y=data[pc.geo.y+j].xyz;
    if(x.z==0.||y.z==0.)p=x+y;
 }
 vec3 T=vec3(0);
 vec4 fiber=vec4(.5,.5,0.,.5);
 int kind=0;
 if(strand){
    if(scalp&&pc.draw.w!=0u){
        uvec4 meta=uvec4(data[pc.draw.w]);
        if(j<meta.w){
            uint ptr=pc.draw.w+1u+meta.y*meta.z+j/4u;
            fiber=unpackUnorm4x8(floatBitsToUint(data[ptr][j%4u]));
        }
    }
    int flags=int(v0.w);
    kind=flags/4;
    T=normalize(pointAt(j+uint((flags&2)!=0),scalp).xyz-pointAt(j-uint((flags&1)!=0),scalp).xyz);
    vec3 axis=cross(T,view);
    float radius=fract(v0.w)*(kind==0?mix(1.32,.94,smoothstep(.68,1.,fiber.x)):1.1);
    if(kind!=0&&!depth){
        float spread=max(radius,.235/pc.camera.z);
        fabric=vec2(-2.-min(1.,radius/spread*(kind==2?2.25:1.32)),((id-pc.geo.z)&1u)==0u?-1.:1.);
        radius=spread;
    }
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
 float mask=1.;
 float gain=pc.light.y;
 vec3 castLight=pc.tint.xyz*gain;
 vec3 hv=key+view;
 vec3 halfDir=hv*inversesqrt(max(dot(hv,hv),1e-8));
 if(strand){
    vec3 h=halfDir;
    float glint=pow(max(0.,1.-pow(abs(dot(h,T)),2.)),25.);
    float seed=fiber.w;
    float crown=smoothstep(-35.,145.,q.z);
    vec3 N=normalize(q-vec3(0,10,28));
    float broad=.32+.68*max(0.,dot(N,key));
    shade=vec3(.060,.041,.033)*(.62+.38*seed)*(.48+.7*crown)*(.65+castLight*broad);
    shade*=vec3(.79,.87,.96)*(.81+.19*crown);
    shade+=vec3(.087,.081,.078)*castLight*glint*broad*(.35+.65*crown);
    if(kind==0){
        mask=2.;
        float rim=1.-clamp(dot(N,view),0.,1.);
        float sky=smoothstep(-.25,.8,N.z);
        float scatter=(.19+.81*rim*rim)*(.43+.57*sky);
        float through=smoothstep(.08,.93,-dot(view,key));
        vec3 skyHalf=normalize(view+vec3(.03,0.,1.18));
        float streak=pow(max(0.,1.-pow(abs(dot(T,skyHalf)),2.)),14.);
        float turn=pow(max(0.,1.-pow(abs(dot(T,key)),2.)),7.);
        shade*=1.-.22*sky;
        shade+=vec3(.031,.028,.031)*(scatter+.39*(1.-crown)+.33*max(0.,N.y));
        shade*=1.-.24*through;
        shade+=castLight*vec3(.21,.15,.12)*through*(.17+.83*rim)*(.1+.9*sky)*(.20+.80*turn);
        shade+=vec3(.065,.053,.045)*streak*(.14+.86*sky)*(.08+.92*through);
        shade+=vec3(.07,.059,.052)*castLight*glint*broad*smoothstep(.74,.98,N.z);
        int layer=int(round(fiber.z*255.));
        float fine=layer>=4?1.:0.;
        float deep=layer<2?1.:0.;
        float root=smoothstep(.0,.19,fiber.x);
        float end=smoothstep(.77,1.,fiber.x);
        float occlusion=smoothstep(63.,108.,length(vec3(q.xy-vec2(0,19),.58*(q.z-45.))));
        float flow=dot(T,halfDir);
        float secondary=exp(-36.*pow(abs(flow-.15+.06*fiber.y),2.));
        shade*=mix(.49,1.30,fiber.y)*(.68+.32*root)*(.84+.16*occlusion)*(1.-.48*deep);
        shade+=vec3(.056,.046,.041)*secondary*castLight*broad*(.6+.4*fine)*root;
        shade+=vec3(.032,.027,.024)*smoothstep(.4,1.,rim)*(.38+.62*end)*fine;
        shade+=vec3(.014,.011,.009)*end;
        float part=pow(max(0.,N.z),4.);
        float inner=(1.-smoothstep(55.,121.,length(q.xy-vec2(0,20))))*(1.-sky);
        shade*=mix(vec3(.74,.68,.65),vec3(1.),through);
        shade*=1.-.54*inner;
        shade*=1.-.32*part*(1.-through);
        float overhead=smoothstep(.60,.98,N.z);
        float bounce=smoothstep(-.15,.85,-dot(normalize(vec3(key.xy,.0)),N));
        float skyTint=(.22+.78*rim*rim)*overhead+.28*bounce*sky;
        shade+=vec3(.090,.072,.067)*skyTint*(.73+.54*fiber.y)*(.62+.38*root);
        shade+=vec3(.019,.015,.014)*smoothstep(.58,.99,rim)*(.35+.65*end);
        shade+=vec3(.10,.083,.072)*pow(max(0.,1.-abs(flow+.08)),9.)*broad*castLight*root*sky;
    }
    if(kind!=0)shade=kind==2?vec3(.054,.026,.016):vec3(.022,.012,.008);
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
        // Neutral projection can include cool studio background at grazing angles.
        // Correct before dynamic tint and interpolation, never on lit pixels.
        float spill=smoothstep(.0,.06,base.b-base.g)*smoothstep(.20,.35,base.b)
                    *smoothstep(17.,32.,abs(rest.x))*(1.-smoothstep(-28.,-10.,rest.y));
        base=mix(base,vec3(.46,.269,.231),spill);
        float back=smoothstep(-37.,-4.,rest.y);
        base=mix(base,vec3(.51,.30,.247),back*.80);
    }
    if(region==2)base=vec3(.51,.421,.355);
    if(region==3){
        // Light entering the mouth falls off toward the back and sides.
        float aperture=smoothstep(48.,74.,-p.y)*(1.-smoothstep(2.,16.,abs(p.x)));
        base=mix(vec3(.046,.009,.011),vec3(.52,.171,.17),aperture*aperture);
    }
    if(region==9){
        fabric=al.xy;
        base=vec3(.52,.55,.62);
    }
    if(region==10)base=mix(vec3(.57,.339,.29),vec3(.85,.86,.92),al.z);
    if(region==1){
        float ear=smoothstep(52.,71.,abs(rest.x))*smoothstep(-41.,-14.,rest.y);
        base=mix(base,al.rgb*vec3(1.04,.71,.65)*(.43+.67*old),ear);
        base=mix(base,vec3(.52,.33,.29),1.-smoothstep(716.,731.,rest.z));
    }
    shade=base*(.62+.82*wrap*castLight*vis)/(.62+.82*old);
    if(region==9)shade=base*(.62+.53*wrap*castLight*vis);
    if(region==10||region==1){
        float neck=region==10?1.:1.-smoothstep(711.,729.,rest.z);
        float occlusion=1.-.35*smoothstep(687.,727.,p.z);
        vec3 neckBase=region==10?base:vec3(.52,.33,.29);
        shade=mix(shade,neckBase*occlusion*(.72+.53*wrap*castLight*(.68+.32*vis)),neck);
    }
    if(region==1){
        mask=3.;
        float cover=fract(al.w)*(1.-.94*smoothstep(65.,79.,abs(rest.x)));
        shade*=1.-vec3(.74,.9,.95)*cover*smoothstep(0.,.47,cover);

        float edge=pow(1.-clamp(dot(N,view),0.,1.),2.);
        float earZone=smoothstep(62.,78.,abs(rest.x))*smoothstep(-37.,-9.,rest.y);
        float trans=smoothstep(-.12,.80,-nd);
        shade+=vec3(.075,.021,.009)*castLight*(.6*edge+trans)*(.28+.72*earZone);
        shade*=1.-.04*earZone*(1.-wrap);
        shade+=vec3(.033,.011,.009)*earZone*(.48+.52*wrap)*castLight;
        // Approximate warm diffuse return under grazing light and hair occlusion.
        float lateral=smoothstep(26.,56.,abs(rest.x))*smoothstep(-72.,-29.,rest.y);
        float faceZone=smoothstep(712.,743.,rest.z)*(1.-smoothstep(790.,824.,rest.z));
        float bounce=max(0.,old-wrap)*.06;
        shade+=base*castLight*faceZone*(vec3(1.,.62,.52)*bounce+.021*(1.-smoothstep(748.,778.,rest.z))*(1.-smoothstep(.05,.37,length(key-key0))));
        shade*=1.-vec3(.17,.22,.23)*lateral*faceZone*(1.-earZone);
        float rough=data[pc.hair.w+id/4u][id%4u];
        float nh=clamp(dot(N,halfDir),0.,1.);
        float lip=(1.-smoothstep(13.,22.,abs(rest.x)))*(1.-smoothstep(5.,10.,abs(rest.z-747.)))*(1.-smoothstep(-85.,-75.,rest.y));
        float spec=distribution(nh,rough)*(.009+.016*lip)*max(0.,nd)*vis;
        shade+=castLight*spec;
        shade+=vec3(.105,.018,.009)*max(0.,-nd)*castLight*smoothstep(56.,77.,abs(rest.x));
    }
    if(region==1||region==10){
        // Shared submandibular shadow across the head and collar meshes.
        float seam=smoothstep(-61.,-33.,rest.y)*(1.-smoothstep(0.,22.,rest.y))*(1.-smoothstep(730.,752.,rest.z))
                   *(1.-smoothstep(42.,57.,abs(rest.x)))*smoothstep(681.,707.,rest.z);
        float under=smoothstep(689.,740.,p.z);
        vec3 neckLight=vec3(.52,.32,.28)*(.69+.31*castLight)*(.98-.47*under+.16*smoothstep(18.,48.,abs(rest.x)));
        shade=mix(shade,neckLight,seam*.76);
    }
    if(region==6){
        mask=4.;
        shade=base*vec3(.955,.90,.90)*(.72+.35*castLight*wrap*(.6+.4*vis));
    }
    if(region==8){
        mask=1.125;
        vec3 n=pc.draw.w==0u?N:shellNormal;
        vec3 localView=view;
        vec3 ray=refract(-localView,n,1./1.343);
        vec2 shift=thickness*ray.xz/max(.32,ray.y);
        // Remap back to the neutral iris patch. Preserve the moving pupil in object space.
        uint off=pc.geo.w+pc.geo.z;
        vec2 origin=data[off+uint(rest.x<0.)].xy;
        vec2 glance=mix(gazeAt(int(pc.pose.x),off,uint(rest.x<0.)),gazeAt(int(pc.pose.y),off,uint(rest.x<0.)),pc.pose.z);
        float radius=length(rest.xz-origin+shift-glance);
        float u=clamp(4.*radius-.5,0.,71.);
        uint slot=off+6u+72u*uint(rest.x<0.)+uint(u);
        vec3 profile=mix(data[slot].rgb,data[slot+uint(u<71.)].rgb,fract(u));
        float travel=smoothstep(0.,1.6,length(glance));
        profile=mix(profile,vec3(.365,.299,.26),travel*smoothstep(7.1,8.7,radius));
        float F=.02143+.97857*pow(1.-clamp(dot(n,view),0.,1.),5.);
        vec3 pigment=mix(min(base,profile*1.6),profile,.52*(1.-smoothstep(5.,8.,radius)));
        pigment=mix(pigment,profile,travel);
        vec3 halfV=halfDir;
        float glint=pow(clamp(dot(n,halfV),0.,1.),650.);
        // Offset the paired studio reflections by the reflected view and rotating key.
        vec2 window=rest.xz-data[off+uint(rest.x<0.)].zw;
        window-=glance*.25;
        window-=vec2(6.1*view.x+3.4*(key.x-key0.x),6.1*view.z+3.4*(key.z-key0.z));
        vec2 card=abs(window)/vec2(.76,.58);
        float softbox=1.-smoothstep(.43,1.46,length(card));
        float fill=1.-smoothstep(.2,.62,length(window-vec2(2.5,.24)));
        pigment=mix(pigment,profile,.38)*vec3(.94,.95,.97);
        pigment*=mix(.43,1.03,smoothstep(-1.2,1.,origin.y+glance.y-rest.z));
        pigment*=1.-.69*(1.-smoothstep(2.6,3.6,radius));
        vec2 band=(window-vec2(2.,-.1))/vec2(2.48,1.04);
        F=min(F,.035);
        float lid=mix(float(pc.pose.x==3.),float(pc.pose.y==3.),pc.pose.z);
        F*=1.-.79*lid;
        shade=(1.-F)*pigment*(.70+.30*castLight)+F*(vec3(.14)+castLight*(glint*4.*vis+softbox*48.+fill*12.+2.45*exp(-dot(band,band))));
    }
 }
 color=vec4(shade*pc.light.w,mask);
}

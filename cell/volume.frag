#version 450
#extension GL_GOOGLE_include_directive : require
#include "distribution.glsl"

// R01 scene. Each uint holds eight 4-bit channel sets. bank.z addresses the
// shared RGBA32F attachment copy from the preceding graphics pass, in vec4s.
layout(std430,set=0,binding=0) readonly buffer Scene { uvec4 words[]; };
layout(push_constant) uniform Control {
    vec4 pose, sun;
    uvec4 grid, viewport, geo, spare, bank, draw;
} pc;
layout(location=0) out vec4 pixel;

// sun.yzw = voxel pitch in units of the shortest edge. viewport.w points
// to the selected time step, aligned to a 16-byte word in the resident scene.
vec3 spacing(){return pc.sun.yzw;}
uint sampleMask(ivec3 p){
    if(any(lessThan(p,ivec3(0)))||any(greaterThanEqual(p,ivec3(pc.grid.xy,pc.grid.w))))return 0u;
    uint i=(uint(p.z)*pc.grid.y+uint(p.y))*pc.grid.x+uint(p.x);
    return (words[pc.viewport.w+(i>>5)][(i>>3)&3u]>>(4u*(i&7u))) & pc.viewport.z;
}
float density(ivec3 p,uint bit){
    return (sampleMask(p)&bit)!=0u?1.:0.;
}
vec3 normalAt(ivec3 p,uint bit,vec3 fallback){
    vec3 n=vec3(0);
    for(int i=0;i<3;i++){
        ivec3 e=ivec3(0);e[i]=1;
        n[i]=density(p-e,bit)-density(p+e,bit)
            +.58*(density(p-2*e,bit)-density(p+2*e,bit));
    }
    return normalize(n/spacing()+fallback*.65);
}
vec4 previous(ivec2 p){
    p=clamp(p,ivec2(0),ivec2(pc.viewport.xy)-1);
    return uintBitsToFloat(words[pc.bank.z+uint(p.x)+uint(p.y)*pc.viewport.x]);
}
float shadeDepth(vec3 q){
    float shadow=0.;
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
        float z=previous(ivec2(q.xy)+ivec2(i,j)).x;
        shadow+=smoothstep(1.,5.,z-q.z);
    }
    return shadow/9.;
}
vec3 tone(vec3 c){
    return pow(1.-exp(-max(c,vec3(0))*1.35),vec3(1./2.2));
}
void main(){
    vec2 area=vec2(pc.viewport.xy);
    vec2 screen=gl_FragCoord.xy-area*.5;
    float aperture=min(area.x,area.y);
    if(pc.pose.w==3.){
        // R01 short-range edge filter on the resolved material frame.
        ivec2 p=ivec2(gl_FragCoord.xy);
        vec4 c=previous(p);
        vec4 avg=(previous(p+ivec2(1,0))+previous(p-ivec2(1,0))+
                  previous(p+ivec2(0,1))+previous(p-ivec2(0,1)))*.25;
        vec4 smoothC=mix(c,avg,.6*smoothstep(.003,.075,length(c.rgb-avg.rgb)));
        vec3 bg=mix(vec3(.025,.064,.110),vec3(.065,.16,.205),exp(-4.*dot(screen,screen)/(aperture*aperture)));
        pixel=vec4(tone(smoothC.rgb)+bg*(1.-smoothC.a),1.);
        return;
    }

    bool depth=pc.pose.w==1.;
    vec3 dimensions=vec3(pc.grid.xyz);
    vec3 center=dimensions*.5;
    vec3 extent=dimensions*spacing();
    vec3 top=vec3(pc.grid.xy,pc.grid.w);
    // Key orientation follows R01's directional convention. The shadow
    // viewport encloses the whole mask regardless of orbit, zoom and crop.
    vec2 rot=vec2(cos(pc.sun.x),sin(pc.sun.x));
    vec3 key=normalize(vec3(mat2(rot.x,rot.y,-rot.y,rot.x)*vec2(-.424168,-.734138),.65));
    vec3 sx=normalize(cross(vec3(0,0,1),key)),sy=cross(key,sx);
    float shadowScale=aperture/length(extent);
    vec3 right=vec3(cos(pc.pose.x),sin(pc.pose.x),0.);
    vec3 up=vec3(-right.y*cos(pc.pose.y),right.x*cos(pc.pose.y),-sin(pc.pose.y));
    vec3 eye=cross(right,up);
    float scale=aperture*pc.pose.z/(1.08*max(extent.x,max(extent.y,extent.z)));
    if(depth){right=sx;up=sy;eye=key;scale=shadowScale;}
    // Trace in voxel coordinates. The ray parameter, camera and lights
    // use physical distance so non-cubic voxels do not flatten a nucleus.
    vec3 origin=center+((right*screen.x-up*screen.y)/scale)/spacing();
    vec3 ray=-eye/spacing();
    vec3 stepSign=mix(vec3(-1),vec3(1),greaterThanEqual(ray,vec3(0)));
    vec3 reciprocal=stepSign/max(abs(ray),vec3(1.e-12));
    vec3 t0=-origin*reciprocal,t1=(top-origin)*reciprocal;
    vec3 nearT=min(t0,t1),farT=max(t0,t1);
    float t=max(nearT.x,max(nearT.y,nearT.z)),stop=min(farT.x,min(farT.y,farT.z));
    pixel=depth?vec4(-1.e8,0,0,1):vec4(0);
    if(stop<=t)return;

    // Traverse each crossed voxel, with simultaneous steps at edge/corner ties.
    ivec3 p=clamp(ivec3(floor(origin+t*ray)),ivec3(0),ivec3(top)-1);
    vec3 nextT=(vec3(p)+max(stepSign,vec3(0))-origin)*reciprocal;
    uint todo=pc.viewport.z;
    vec4 acc=vec4(0.);
    for(uint steps=0;steps<pc.grid.x+pc.grid.y+pc.grid.w && t<stop;steps++){
        uint hits=sampleMask(p)&todo;
        if(hits!=0u){
            vec3 surface=(origin+t*ray-center)*spacing();
            if(depth){pixel.x=dot(surface,key);return;}
            vec2 uv=vec2(dot(surface,sx),-dot(surface,sy))*shadowScale+area*.5;
            float visibility=1.-.54*shadeDepth(vec3(uv,dot(surface,key)));
            // Preserve small tagged regions at co-located label boundaries.
            for(uint bit=4u;bit!=0u;bit>>=1u){
                if((hits&bit)==0u)continue;
                vec3 n=normalAt(p,bit,eye);
                float diffuse=max(0.,dot(n,key));
                float edge=1.-clamp(dot(n,eye),0.,1.);
                vec3 halfVec=normalize(key+eye+vec3(1.e-6));
                float spec=distribution(clamp(dot(n,halfVec),0.,1.),.56);
                vec3 base=bit==4u?vec3(1.35,.48,.035):bit==2u?vec3(.15,.38,1.15):vec3(.02,.74,.58);
                float a=bit==4u?.94:bit==2u?.76:.16+.27*edge;
                if(pc.viewport.z==bit)a=.98;
                vec3 col=base*(.38+.78*visibility*diffuse+.38*edge)+.082*visibility*spec;
                acc+=(1.-acc.a)*a*vec4(col,1.);
            }
            todo&=~hits;
            if(todo==0u||acc.a>.99)break;
        }
        t=min(nextT.x,min(nextT.y,nextT.z));
        vec3 crossed=vec3(lessThanEqual(nextT,vec3(t)));
        p+=ivec3(crossed*stepSign);
        nextT+=crossed*abs(reciprocal);
    }
    if(!depth)pixel=acc;
}

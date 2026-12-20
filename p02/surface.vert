#version 450
layout(std430,set=0,binding=0) readonly buffer Surface { vec4 a[]; };
layout(push_constant) uniform Control { vec4 frame, geom, rotation, ref, low, high; } pc;
layout(location=0) out vec4 pixel;

float irradiance(vec3 n, vec2 cs) {
    vec3 nr=vec3(dot(n.xy,cs),dot(n.xy,vec2(-cs.y,cs.x)),n.z);
    return .85 + 1.93*max(0.,dot(nr,vec3(-.424168,-.734138,.530210)))
               + .68*max(0.,dot(nr,vec3(.696816,-.687001,.206100)))
               + 1.05*max(0.,dot(nr,vec3(.364770,.607950,.705223)));
}

vec3 getnormal(int i,int stride) {
    if(stride==2) return a[i+1].xyz;
    vec2 u=unpackSnorm2x16(floatBitsToUint(a[i].w));
    vec3 n=vec3(u,1.-abs(u.x)-abs(u.y));
    n.xy-=clamp(-n.z,0.,1.)*mix(vec2(-1),vec2(1),greaterThanEqual(n.xy,vec2(0)));
    return normalize(n);
}

void main(){
    vec4 g=pc.geom,rot=pc.rotation,r=pc.ref,lo,hi;
    if(pc.frame.x<0.) {
        lo=pc.low;hi=pc.high;
    }else{
        // Real-time lookup and linear interpolation of the resident AOEM material response.
        int l=int(pc.frame.x)+2*(int(floor(r.w))%256), h=l+514;
        float t=fract(r.w);
        lo=mix(mix(a[l],a[l+2],t),mix(a[h],a[h+2],t),r.x);
        hi=mix(mix(a[l+1],a[l+3],t),mix(a[h+1],a[h+3],t),r.x);
    }
    int stride=int(pc.frame.z), id=gl_VertexIndex, i=int(g.x)+id*stride, j=int(g.y)+id*stride, base=int(g.z)+11*id;
    vec3 p=mix(a[i].xyz,a[j].xyz,g.w)-vec3(.5,-87,746);
    if(pc.frame.w>=0.) {
        int mid=int(pc.frame.w)+id;
        p+=4.*g.w*(1.-g.w)*(a[mid].xyz-.5*(a[i].xyz+a[j].xyz));
    }
    vec3 n=normalize(mix(getnormal(i,stride),getnormal(j,stride),g.w));
    float z=dot(p.xy,vec2(-rot.y,rot.x));
    gl_Position=vec4(dot(p.xy,rot.xy)/40.,-p.z/30.,(z+120.)/240.,1.);
    vec3 rgb;
    if(r.z>=1. && (pc.frame.y<.5 || pc.frame.y>1.5)) {
        int pair=int(r.z)-1, start=pair/6, end=pair%6;
        float t=2.*fract(r.z);
        int count=int(r.y), offset=int(g.z)+11*count+id;
        vec3 baseColor=mix(a[offset+start*count].rgb,a[offset+end*count].rgb,t);
        if(pc.frame.y<.5) {
            // Anchor absolute radiance at the reference sun angle. AOEM supplies the angular change.
            int l=int(abs(pc.frame.x)),h=l+514;
            lo-=mix(a[l],a[h],r.x);
            hi-=mix(a[l+1],a[h+1],r.x);
            vec3 delta=vec3(0);
            for(int b=0;b<4;b++) delta+=lo[b]*a[base+1+b].xyz+hi[b]*a[base+5+b].xyz;
            rgb=baseColor*exp(delta);
        } else {
            vec3 n0=getnormal(start*count+id,1),n1=getnormal(end*count+id,1);
            float norm=mix(irradiance(n0,vec2(1,0)),irradiance(n1,vec2(1,0)),t);
            rgb=baseColor*irradiance(n,rot.zw)/norm;
        }
    } else if(pc.frame.y<.5) {
        vec3 logC=a[base].xyz;
        for(int b=0;b<4;b++) logC+=lo[b]*a[base+1+b].xyz+hi[b]*a[base+5+b].xyz;
        rgb=exp(logC);
    } else if(pc.frame.y<1.5) {
        rgb=a[base+9].xyz;
    } else {
        // Matched simple control, direct shading relative to the corresponding rest normal.
        vec3 m=getnormal(id*stride,stride), m2=getnormal(int(r.y)+id*stride,stride);
        float direct=irradiance(n,rot.zw);
        float norm=mix(irradiance(m,vec2(1,0)),irradiance(m2,vec2(1,0)),r.x);
        rgb=mix(a[base+9].xyz,a[base+10].xyz,r.x)*direct/norm;
    }
    pixel=vec4(rgb,z+120.);
}

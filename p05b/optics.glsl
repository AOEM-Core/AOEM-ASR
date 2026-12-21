// Opaque iris/sclera viewed through a thin, non-absorbing dielectric.
// Fitted glint coordinates describe the main reflected studio card.
vec3 profile(int offset,int slot,float radius){
    float u=clamp(4.*radius-.5,0.,71.);
    int q=offset+6+72*slot+int(u);
    return mix(data[q].rgb,data[q+int(u<71.)].rgb,fract(u));
}
vec3 eye(vec3 p,vec3 n,vec3 v,float look,float gain,vec2 rot,int off){
    int side=p.x>0.?0:1;
    vec4 c=mix(data[off+side],data[off+side+(look<0.?2:4)],abs(look));
    vec2 r=p.xz-c.xy;
    vec3 outward=normalize(vec3(r.x,-14.,r.y));
    float nv=clamp(dot(outward,v),0.,1.);
    vec3 transmitted=refract(-v,outward,1./1.343);
    vec2 uv=r+.58*transmitted.xz;
    float radius=length(uv);
    vec3 underlying=mix(profile(off,side,radius),profile(off,side+(look<0.?2:4),radius),abs(look));
    vec2 card=p.xz-c.zw-vec2(6.3*v.x,0.);
    vec2 d=abs(card)/vec2(.94,.52);
    float spec=1.-smoothstep(.65,1.36,max(d.x,d.y));
    vec3 L=vec3(mat2(rot.x,rot.y,-rot.y,rot.x)*lights[0].xy,lights[0].z);
    float sun=pow(max(dot(outward,normalize(v+L)),0.),240.);
    float F=.02143+.97857*pow(1.-nv,5.);
    return (1.-F)*underlying*(.65+.35*gain)+F*(44.*spec+3.*gain*sun+.12);
}
float zone(vec3 p,vec2 center,vec2 radius){
    return (1.-smoothstep(.66,1.,length((p.xz-center)/radius)))*(1.-smoothstep(-50.,-28.,p.y));
}
vec3 optics(int mode,vec3 base,vec3 N,vec3 v,vec3 alb,vec2 rot,float gain,vec3 slope,vec3 angular,
            vec3 transfer,float weight,vec3 p,vec3 indirect){
    if(mode==0)return shade(N,v,alb,rot,gain,0);
    if(mode==4)return base+(gain-1.)*slope+angular;
    if(mode==6)return base;
    vec3 ref=vec3(0,-1,0);
    bool fit=mode==3||mode==5;
    vec3 delta=shade(N,v,alb,rot,fit?1.:gain,mode)-shade(N,ref,alb,vec2(1,0),1.,mode);
    if(mode==7){
        // Soft diffuse wrap and motion of the nasal shadow on a local receiver plane.
        vec3 key=vec3(mat2(rot.x,rot.y,-rot.y,rot.x)*lights[0].xy,lights[0].z);
        float wrap=clamp((dot(N,key)+.28)/1.28,0.,1.);
        float shadow=zone(p,vec2(.5,771.)-12.*key.xz,vec2(13.,9.));
        float rest=zone(p,vec2(.5,771.)-12.*lights[0].xz,vec2(13.,9.));
        return base+delta*mix(.67,1.,wrap)+.35*(gain-1.)*indirect-.11*alb*(gain*shadow-rest);
    }
    vec3 color=base+delta+(fit?(gain-1.)*slope:vec3(0));
    return mode==5?mix(color,transfer,weight):color;
}

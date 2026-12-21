vec3 anchor(int state,int id,int off,int n){
    if(state<2)return data[1028+4*id+4*n*state].rgb;
    return data[off+(state-2)*n+id].rgb;
}
void main(){
    int n=int(pc.state.x),id=gl_VertexIndex,mode=int(pc.state.w);
    float t=pc.state.y,gain=pc.state.z;
    int off=int(pc.extra.x),s=int(pc.extra.y),e=int(pc.extra.z);
    int idx=1028+8*n+id;
    vec4 a=data[idx+s*n],b=data[idx+e*n];
    if(s==0 && t>0. && all(equal(a.xyz,vec3(0))))a=b;
    vec3 p=mix(a.xyz,b.xyz,t),N=normalize(mix(normal(a),normal(b),t));
    vec3 v=vec3(pc.view.y,-pc.view.x,0);
    gl_Position=vec4(dot(p.xy-vec2(.5,-55.),pc.view.xy)/208.,(806.-p.z)/117.,.5-dot(v,p)*.002,1.);
    int q=int(pc.sun.x)*2;
    vec2 rot=mix(data[q],data[q+2],fract(pc.sun.x)).yz;
    vec4 ind=data[off+4*n+id];
    if(ind.w==8. && (mode==8||(mode==9 && pc.more.w>0.))){
        pixel=vec4(eye(p,N,v,pc.extra.w,gain,rot,off+5*n),1.);
        return;
    }
    int i=1028+4*id,j=i+n*4;
    float jaw=mix(float(s==1),float(e==1),t);
    vec3 base=mix(anchor(s,id,off,n),anchor(e,id,off,n),t);
    vec3 albedo=mix(data[i+1],data[j+1],jaw).rgb;
    vec3 slope=mix(data[i+2],data[j+2],jaw).rgb;
    vec3 angle=mix(data[i+3],data[j+3],jaw).rgb*abs(pc.sun.y/28.)*(pc.sun.y>0.?mix(data[i],data[j],jaw).w:1.);
    float w=data[i+2].w;
    vec3 full=vec3(0.);
    if((mode==5||mode==9)&&w>0.)
        full=surface(1028+17*n,int(data[i+1].w)-1,N,v,pc.view,gain,jaw);
    vec3 rgb;
    if(mode<9){
        rgb=optics(mode==8?1:mode,base,N,v,albedo,rot,gain,slope,angle,full,w,p,ind.rgb);
    }else{
        vec3 rest=data[idx].xyz;
        rest.x=abs(rest.x-.5);
        float weights[6]=float[6](zone(rest,vec2(0,863),vec2(65,42)),zone(rest,vec2(0,773),vec2(19,19)),
            zone(rest,vec2(34,758),vec2(25,21)),zone(rest,vec2(0,714),vec2(29,21)),
            zone(rest,vec2(0,746),vec2(28,19)),zone(rest,vec2(26,800),vec2(20,17)));
        rgb=optics(int(pc.rules.x),base,N,v,albedo,rot,gain,slope,angle,full,w,p,ind.rgb);
        for(int r=0;r<6;r++)if(weights[r]>0.){
            int program=int(r<3?pc.rules[r+1]:pc.more[r-3]);
            vec3 nextColor=optics(program,base,N,v,albedo,rot,gain,slope,angle,full,w,p,ind.rgb);
            rgb=mix(rgb,nextColor,weights[r]);
        }
    }
    pixel=vec4(max(rgb,vec3(0)),1.);
}

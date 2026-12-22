vec4 fetchAt(uvec4 info,ivec2 p,int mode){
 ivec2 size=ivec2(info.yz);
 if(mode==2&&(any(lessThan(p,ivec2(0)))||any(greaterThanEqual(p,size))))return vec4(0);
 if(mode==0)p=((p%size)+size)%size;
 else if(mode==3){ivec2 span=2*size;p=((p%span)+span)%span;p=min(p,span-1-p);}
 else p=clamp(p,ivec2(0),size-1);
 return buf[info.x+uint(p.y)*info.y+uint(p.x)];
}
vec4 textureAt(uint slot,vec2 uv,int mode,bool linear){
 uint table=floatBitsToUint(buf[pc.bank.x-1u-uint(findLSB(pc.mat.w))].w);
 uvec4 info=floatBitsToUint(buf[table+slot]);
 vec2 p=uv*vec2(info.yz);
 if(!linear)return fetchAt(info,ivec2(floor(p)),mode);
 p-=.5;ivec2 a=ivec2(floor(p));vec2 f=fract(p);
 return mix(mix(fetchAt(info,a,mode),fetchAt(info,a+ivec2(1,0),mode),f.x),
            mix(fetchAt(info,a+ivec2(0,1),mode),fetchAt(info,a+ivec2(1),mode),f.x),f.y);
}
vec3 evaluateColor(uint code,vec2 uv,vec3 fallback){
 switch(code){COLOR_FUNCTIONS default:return fallback;}
}

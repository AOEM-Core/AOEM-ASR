#version 450
layout(std430,set=0,binding=0) readonly buffer Scene {vec4 data[];};
layout(push_constant) uniform Control {vec4 pose,camera,light,tint;uvec4 geo,hair,bank,draw;}pc;
layout(location=0) in vec4 color;
layout(location=0) out vec4 pixel;
layout(location=1) in vec2 fabric;
vec4 fetch(ivec2 p){
 p=clamp(p,ivec2(0),ivec2(1919,1079));
 return data[pc.bank.z+p.y*1920+p.x];
}
vec3 sampleCloth(ivec2 p){
 int i=(p.x&2047)+2048*(p.y&2047);
 return unpackUnorm4x8(floatBitsToUint(data[pc.draw.z+i/4][i%4])).rgb;
}
void main(){
 if(pc.pose.w==3.){
   ivec2 p=ivec2(gl_FragCoord.xy);
   vec4 c=fetch(p);
   vec4 avg=(fetch(p+ivec2(1,0))+fetch(p-ivec2(1,0))+fetch(p+ivec2(0,1))+fetch(p-ivec2(0,1)))*.25;
   pixel=mix(c,avg,.6*smoothstep(.003,.075,length(c.rgb-avg.rgb)));
   if(c.a>2.99){
      // Short screen-space diffusion with stronger red transport. Reject material boundaries.
      vec3 accum=c.rgb*2.;
      float weights=2.;
      for(int j=0;j<8;j++){
         ivec2 d=ivec2((j%3)-1,(j/3)-1);
         if(j>=4)d=ivec2(((j+1)%3)-1,((j+1)/3)-1);
         vec4 tap=fetch(p+d*int(clamp(3.*pc.camera.z,1.,9.)));
         float w=step(2.99,tap.a)*(1.-smoothstep(.08,.34,length(c.rgb-tap.rgb)));
         accum+=tap.rgb*w;
         weights+=w;
      }
      pixel.rgb=mix(pixel.rgb,accum/weights,vec3(.41,.22,.13));
   }else if(abs(c.a-2.)<.025||c.a<1.){
      vec4 diag=fetch(p+ivec2(1,1))+fetch(p+ivec2(-1,1))+fetch(p+ivec2(1,-1))+fetch(p-ivec2(1,1));
      pixel=mix(pixel,(diag+8.*avg+4.*c)/16.,.86);
   }
   pixel.a=step(.5,c.a);
   return;
 }
 if(fabric.x>=0.){
   vec2 uv=fabric*2048.-.5;
   ivec2 p=ivec2(floor(uv));
   vec2 a=fract(uv);
   vec3 al=mix(mix(sampleCloth(p),sampleCloth(p+ivec2(1,0)),a.x),mix(sampleCloth(p+ivec2(0,1)),sampleCloth(p+1),a.x),a.y);
   pixel=vec4(color.rgb*(.19+.81*pow(al/.88,vec3(1.3))),1.);
   return;
 }
 if(pc.pose.w==2.){
   int k=int(gl_FragCoord.x)+1920*int(gl_FragCoord.y);
   vec3 s=unpackUnorm4x8(floatBitsToUint(data[pc.bank.w+k/4][k%4])).rgb;
   pixel=vec4(mix(s/12.92,pow((s+.055)/1.055,vec3(2.4)),greaterThan(s,vec3(.04045))),1.);
 }else pixel=color;
}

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
vec3 lut(int n){return data[pc.bank.y+n].xyz;}
vec3 displayRGB(vec3 c){
 vec3 p=48.*pow(clamp(c*.125,0.,1.),vec3(1./3.));
 ivec3 k=min(ivec3(p),ivec3(47));
 vec3 w=p-vec3(k);
 int a=k.z+49*k.y+2401*k.x;
 return mix(mix(mix(lut(a),lut(a+1),w.z),mix(lut(a+49),lut(a+50),w.z),w.y),
 mix(mix(lut(a+2401),lut(a+2402),w.z),mix(lut(a+2450),lut(a+2451),w.z),w.y),w.x);
}
void main(){
 if(pc.pose.w==3.){
   ivec2 p=ivec2(gl_FragCoord.xy);
   vec4 c=fetch(p);
   vec4 avg=(fetch(p+ivec2(1,0))+fetch(p-ivec2(1,0))+fetch(p+ivec2(0,1))+fetch(p-ivec2(0,1)))*.25;
   pixel=mix(c,avg,.6*smoothstep(.003,.075,length(c.rgb-avg.rgb)));
   if(c.a==1.125){
      // The visible lid boundary follows blink, gaze and expression.
      float cover=0.;
      for(int j=1;j<=6;j++){
         int dy=max(1,int(round(float(j)*pc.camera.z)));
         cover+=step(2.9,fetch(p-ivec2(0,dy)).a)*float(7-j)/21.;
      }
      pixel.rgb=mix(c.rgb,min(avg.rgb,c.rgb+.04),.34)*(1.-cover*vec3(.42,.48,.50));
   }else if(c.a>2.99){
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
      // A second, wider red lobe. Reject non-skin taps and large color jumps.
      if(c.a==3.&&avg.a==3.){
         vec3 wide=c.rgb;
         float total=1.;
         for(int j=0;j<12;j++){
            float angle=float(j)*2.39996;
            vec2 offset=vec2(cos(angle),sin(angle))*sqrt(float(j)+1.);
            vec4 s=fetch(p+ivec2(round(offset*clamp(2.3*pc.camera.z,1.,6.))));
            float w=step(2.99,s.a)*(1.-smoothstep(.045,.25,length(s.rgb-c.rgb)));
            wide+=w*s.rgb;
            total+=w;
         }
         pixel.rgb=mix(pixel.rgb,accum/weights,vec3(.37,.22,.13));
         pixel.rgb+=vec3(.16,.054,.024)*(wide/total-c.rgb);
      }else pixel.rgb=mix(pixel.rgb,accum/weights,vec3(.41,.22,.13));
      if(c.a>3.01||avg.a>3.01){
         // Integrate the lid over the surrounding skin, excluding the cornea.
         vec3 sum=c.rgb;
         float weight=1.;
         for(int i=0;i<16;i++){
             vec2 offset=vec2(cos(2.4*i),sin(2.4*i))*sqrt(i+.5);
             vec4 s=fetch(p+ivec2(round(offset*clamp(1.8*pc.camera.z,1.,4.))));
             float w=step(2.98,s.a)*(1.-smoothstep(.12,.45,length(c.rgb-s.rgb)));
             sum+=s.rgb*w;
             weight+=w;
         }
         pixel.rgb=mix(pixel.rgb,sum/weight,.84);
         // Short contact falloff next to the exposed cornea.
         float contact=0.;
         for(int j=1;j<=5;j++){
             int dy=int(round(float(j)*pc.camera.z));
             contact+=(1.-smoothstep(1.,2.,fetch(p+ivec2(0,dy)).a))*.11;
             contact+=(1.-smoothstep(1.,2.,fetch(p-ivec2(0,dy)).a))*.068;
         }
         pixel.rgb*=1.-vec3(.68,.95,1.)*contact;
      }
   }else if(abs(c.a-2.)<.9999||c.a<1.||abs(avg.a-1.)>.005){
      vec4 diag=fetch(p+ivec2(1,1))+fetch(p+ivec2(-1,1))+fetch(p+ivec2(1,-1))+fetch(p-ivec2(1,1));
      vec4 near=(diag+8.*avg+4.*c)/16.;
      vec4 far=vec4(0.);
      for(int i=-2;i<=2;i++){
         far+=fetch(p+ivec2(i,-2))+fetch(p+ivec2(i,2));
         if(abs(i)<2)far+=fetch(p+ivec2(-2,i))+fetch(p+ivec2(2,i));
      }
      float hair=1.-smoothstep(2.5,3.,c.a);
      float a=mix(.32,.45,hair);
      pixel=mix(pixel,mix(near,far/16.,a),mix(.42,1.,hair));
   }
   if(pc.tint.w==0.)pixel.rgb=displayRGB(pixel.rgb);
   pixel.a=step(.5,c.a);
   return;
 }
 if(fabric.x<-1.5){
   pixel=vec4(color.rgb,(-2.-fabric.x)*(1.-smoothstep(.12,1.,abs(fabric.y))));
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

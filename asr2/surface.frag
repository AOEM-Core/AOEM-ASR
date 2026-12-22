#version 450
layout(std430,set=0,binding=0) readonly buffer Scene{vec4 buf[];};
layout(push_constant) uniform Control{vec4 pose,camera,light,tint;uvec4 geo,mat,bank,draw;}pc;
layout(location=0) in vec3 rgb;
layout(location=0) out vec4 pixel;
void main(){
 pixel=vec4(rgb,1.);
 if(pc.pose.w==3.){
    uint i=uint(gl_FragCoord.y)*1920u+uint(gl_FragCoord.x);
    vec3 c=max(buf[pc.bank.z+i].rgb,vec3(0));
    pixel=vec4(mix(12.92*c,1.055*pow(c,vec3(1./2.4))-.055,greaterThan(c,vec3(.0031308))),1.);
 }
}

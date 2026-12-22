#version 450
void main(){
 int id=gl_VertexIndex;
 gl_Position=vec4(id==1?3.:-1.,id==2?3.:-1.,.1,1.);
}

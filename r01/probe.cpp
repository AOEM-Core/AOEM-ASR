// Diagnostic executable only. Reuse the viewer's render and input paths.
#define wWinMain unusedViewer
#include "viewer.cpp"
#undef wWinMain
#include <iostream>
void require(bool ok,const char* name){if(!ok)throw runtime_error(name);}
void key(WPARAM k){events(nullptr,WM_KEYDOWN,k,0);}
int main(){
 try{
 auto src=readFile("YA.asr"),v=readFile("vert.spv"),f=readFile("frag.spv");
 require(src.size()>64,"missing header");
 memcpy(h,src.data(),256);
 require(h[0]==0x31525341&&h[62]==src.size()*4,"bad asset");
 uint64_t stats[5]{};
 if(start_vk(1920,1080,(unsigned char*)(h+10),src.data()+64,h[62]-256,16ull*h[61],v.data(),v.size()*4,f.data(),f.size()*4,stats))throw runtime_error(error_text());
 vector<float> frame(1920*1080*4),base;
 auto read=[&](double time=0.){
    change=secs()-1;render(time,frame.data());
    size_t covered=0;
    for(size_t p=0;p<frame.size();p+=4){
        for(int i=0;i<4;i++)require(isfinite(frame[p+i]),"nonfinite");
        covered+=frame[p+3]>.5f;
    }
    require(covered>100000,"lost foreground");
 };
 int worst=0;
 for(int k=0;k<5;k++){
    key(VK_F1+k);key('R');require(reference&&plate==k,"reference switch");
    read();
    auto rgb=reinterpret_cast<const unsigned char*>(src.data()+64+4*h[55+k]);
    for(size_t p=0;p<frame.size();p++)if(p%4!=3){
        float c=frame[p];int val=int(round(255*(c<=.0031308f?12.92f*c:1.055f*powf(c,1.f/2.4f)-.055f)));
        worst=max(worst,abs(val-rgb[p]));
    }
    key('R');require(!reference,"return to live");read();
 }
 cout<<"plate_max_code_error "<<worst<<endl;
 require(worst<=1,"plate mismatch");
 key('0');read();base=frame;
 auto compare=[&](const char* name,double t=0.){
    read(t);int pixels=0;
    for(size_t p=0;p<frame.size();p+=4)pixels+=abs(frame[p+1]-base[p+1])>.01f;
    cout<<name<<" "<<look<<" "<<pixels<<endl;
    require(pixels>100,"no visible change");
 };
 for(int i=0;i<24;i++){
    key(VK_TAB);require(look==(13+i)%24,"pose order");read();
 }
 cout<<"poses 24"<<endl;
 for(int i=1;i<=5;i++){key('1'+i);compare("speech");}
 key('B');compare("blink",1.6);compare("half",1.505);
 key('G');compare("gaze",1.);compare("gaze",3.);
 key('0');key('C');compare("color");
 key('0');key(VK_UP);compare("gain");
 key('0');key(VK_RIGHT);compare("azimuth");
 key('0');events(nullptr,WM_MOUSEWHEEL,MAKEWPARAM(0,120),0);compare("zoom");
 key('0');events(nullptr,WM_MOUSEMOVE,MK_LBUTTON,MAKELPARAM(100,50));compare("orbit");
 key('0');events(nullptr,WM_MOUSEMOVE,MK_RBUTTON,MAKELPARAM(200,100));compare("lamp");
 shutdown_vk();return 0;
 }catch(exception& e){cerr<<e.what()<<endl;shutdown_vk();return 1;}
}

#include "bridge.inc"
#include <fstream>
#include <filesystem>
#include <algorithm>
#include <cmath>
#include <array>
#include <windowsx.h>
using namespace std;
using Clock=chrono::steady_clock;
double secs(){return chrono::duration<double>(Clock::now().time_since_epoch()).count();}
struct Frame{
 float pose[4],cam[4],sun[4],tint[4];
 uint32_t geo[4],hair[4],bank[4],draw[4];
};
static_assert(sizeof(Frame)==128);
uint32_t h[64];
const wchar_t* names[]={L"平视",L"闭眼",L"微笑",L"大笑",L"惊讶",L"蹙眉",L"左视",L"平视",L"右视",L"上视",L"下视",L"闭眼",L"闭唇 M",L"张口 A",L"横展 I",L"圆唇 O",L"收唇 U",L"唇齿 F",L"倾听",L"疑惑",L"专注",L"害羞",L"困倦",L"回眸"};
int look=12,previousKey=12,plate=0,palette=0;
bool benchmark=false;
bool reference=false,spin=false,blink=false,gaze=false,stop=false,linearMode=false;
float yaw=0,pitch=0,zoom=1,pan=0,light=0,intensity=1,elev=.53021f;
double change=0;
void choose(int i){reference=false;previousKey=look;look=i;change=secs();blink=gaze=false;}
void preset(int k){
 plate=k;
 int expr[]={12,12,3,13,12};
 float angles[]={0,40,-22,0,180},lamps[]={0,0,-26,30,0};
 choose(expr[k]);previousKey=look;yaw=angles[k];light=lamps[k];zoom=intensity=1;pitch=pan=0;palette=0;spin=false;elev=.53021f;
}
LRESULT CALLBACK events(HWND w,UINT msg,WPARAM key,LPARAM l){
 static int x,y;
 // Keep the automated workload independent from interactive controls.
 if(benchmark){
    if(msg==WM_KEYDOWN&&key==VK_ESCAPE){stop=true;return 0;}
    if(msg==WM_KEYDOWN||msg==WM_MOUSEWHEEL||msg==WM_MOUSEMOVE||
        msg==WM_LBUTTONDOWN||msg==WM_MBUTTONDOWN||msg==WM_RBUTTONDOWN)return 0;
    if(msg==WM_SYSCOMMAND&&((key&0xfff0)==SC_MOVE||(key&0xfff0)==SC_KEYMENU))return 0;
 }
 switch(msg){
 case WM_CLOSE:stop=true;return 0;
 case WM_LBUTTONDOWN:case WM_RBUTTONDOWN:case WM_MBUTTONDOWN:
 x=GET_X_LPARAM(l);y=GET_Y_LPARAM(l);SetCapture(w);return 0;
 case WM_LBUTTONUP:case WM_RBUTTONUP:case WM_MBUTTONUP:ReleaseCapture();return 0;
 case WM_MOUSEMOVE:{
 int a=GET_X_LPARAM(l),b=GET_Y_LPARAM(l);
 if(GetCapture()==w){
 reference=false;
 if(key&MK_LBUTTON){yaw+=.28f*(a-x);pitch=clamp(pitch+.24f*(b-y),-88.f,88.f);spin=false;}
 if(key&MK_RBUTTON){light+=.5f*(a-x);elev=clamp(elev+.006f*(y-b),-.4f,2.f);}
 if(key&MK_MBUTTON)pan=clamp(pan+.33f*(b-y)/zoom,-160.f,140.f);}
 x=a;y=b;return 0;}
 case WM_MOUSEWHEEL:zoom=clamp(zoom*powf(1.12f,GET_WHEEL_DELTA_WPARAM(key)/120.f),.55f,5.f);reference=false;return 0;
 case WM_KEYDOWN:
 if(key==VK_ESCAPE){stop=true;break;}
 if(key=='R'){bool on=!reference;preset(plate);reference=on;return 0;}
 reference=false;
 if(key>=VK_F1&&key<=VK_F5)preset(int(key-VK_F1));
 if(key>=VK_F6&&key<=VK_F11)choose(int(key-VK_F6)+18);
 if(key>='1'&&key<='6')choose(int(key-'1')+12);
 if(key=='0')preset(0);
 if(key=='S')choose(2);
 if(key=='H')choose(3);
 if(key=='A')choose(4);
 if(key=='F')choose(5);
 if(key=='B'){bool b=!blink;choose(12);blink=b;}
 if(key=='G'){bool b=!gaze;choose(12);gaze=b;}
 if(key==VK_SPACE)spin=!spin;
 if(key==VK_LEFT)light-=8;
 if(key==VK_RIGHT)light+=8;
 if(key==VK_UP)intensity=min(4.f,intensity+.1f);
 if(key==VK_DOWN)intensity=max(.05f,intensity-.1f);
 if(key=='C')palette=(palette+1)%4;
 if(key==VK_TAB)choose((look+1)%24);
 if(key==VK_F12)MessageBoxW(w,L"左拖旋转 · 滚轮缩放 · 中拖上下移动 · 空格自动转动\n右拖主灯 · ← → 转灯 · ↑ ↓ 强度 · C 色温\n1–6 口型 · S 微笑 · H 大笑 · A 惊讶 · F 蹙眉\nB 连续眨眼 · G 转动眼球 · Tab 全部表情\nF1–F5 对照机位 · R 实时 / Cycles · F6–F11 生活神态\n0 复位 · Esc 退出",L"ASR   /   操作",MB_OK);
 return 0;
 }
 return DefWindowProcW(w,msg,key,l);
}
double animMs;
void render(double time,void* pixels=nullptr){
 double start=secs();
 int i=previousKey,j=look;
 float t=clamp(float((start-change)*4),0.f,1.f);
 if(t==1)i=j;
 if(blink){
  float u=4*max(0.f,1.f-abs(float(fmod(time,3.2))-1.6f)/.19f);
  int states[]={12,24,25,26,11};int k=min(3,int(u));
  i=states[k];j=states[k+1];t=u-k;
 }
 if(gaze){float u=sin(time*1.45);i=12;j=u>0?6:8;t=abs(u);}
 if((i==20||i==22||j==20||j==22)&&i!=j){i=j;t=1;}
 const float rgb[][3]={{1,1,1},{1.35f,.88f,.64f},{.64f,.93f,1.42f},{1.4f,.7f,.95f}};
 auto hair=[](int k){return h[k>=18&&k<24?k+30:47];};
 int index=(j==20?2:j==22?3:((h[14]>>i|h[14]>>j)&1));
 uint32_t first=0,strands=0;
 for(int k=0;k<4;k++){if(k<index)first+=h[4+k];strands+=h[4+k];}
 Frame f={{float(i),float(j),t,reference?2.f:0.f},{yaw*.017453293f,pitch*.017453293f,zoom,pan},
 {fmodf(fmodf(light,360)+360,360)*(256.f/360),intensity,elev,1},
 {rgb[palette][0],rgb[palette][1],rgb[palette][2],float(linearMode)},
 {h[20+i],h[20+j],h[1],h[17]},{hair(i),hair(j),h[1]+2*h[2],h[19]},
 {h[32],h[54],h[60],reference?h[55+plate]:h[8]},{strands,h[8]+h[9],h[15],h[63]}};
 animMs=(secs()-start)*1000;
 if(frame_vk(&f,128,first,h[4+index],pixels))throw runtime_error(error_text());
}
vector<uint32_t> readFile(const char* name){
 ifstream f(name,ios::binary|ios::ate);if(!f)throw runtime_error(name);
 auto n=size_t(f.tellg());if(!n||n%4||n>2000000000u)throw runtime_error("file length");
 vector<uint32_t> v(n/4);f.seekg(0);if(!f.read((char*)v.data(),n))throw runtime_error("read");return v;
}
int WINAPI wWinMain(HINSTANCE inst,HINSTANCE,LPWSTR args,int){
 SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
 wchar_t path[4096];GetModuleFileNameW(nullptr,path,4096);
 filesystem::current_path(filesystem::path(path).parent_path());
 bool test=wcsstr(args,L"--check"),soak=wcsstr(args,L"--soak");
 benchmark=soak;
 try{
 double start=secs();
 if(!test){
 WNDCLASSW wc{};wc.lpfnWndProc=events;wc.hInstance=inst;wc.hCursor=LoadCursor(nullptr,IDC_ARROW);wc.lpszClassName=L"ASR01";
 RegisterClassW(&wc);
 RECT work;SystemParametersInfoW(SPI_GETWORKAREA,0,&work,0);
 int w=min(1920L,min(work.right-60,(work.bottom-110)*16/9));
 RECT r{0,0,w,w*9/16};DWORD style=WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX;
 AdjustWindowRect(&r,style,FALSE);
 windowHandle=CreateWindowW(wc.lpszClassName,L"ASR   /   芽     ·     正在加载",style,(work.right-r.right)/2,20,r.right-r.left,r.bottom-r.top,nullptr,nullptr,inst,nullptr);
 if(!windowHandle)throw runtime_error("CreateWindow");
 ShowWindow(windowHandle,SW_SHOW);
 }
 auto src=readFile("YA.asr"),v=readFile("vert.spv"),f=readFile("frag.spv");
 if(src.size()<64)throw runtime_error("header");
 memcpy(h,src.data(),256);
 if(h[0]!=0x31525341||h[62]!=src.size()*4||h[61]*16ull>=h[62])throw runtime_error("Invalid ASR asset");
 uint64_t stats[5]{};
 if(start_vk(1920,1080,(unsigned char*)(h+10),src.data()+64,h[62]-256,16ull*h[61],v.data(),v.size()*4,f.data(),f.size()*4,stats))throw runtime_error(error_text());
 src.clear();src.shrink_to_fit();
 if(test){
 vector<float> frame(1920*1080*4);
 for(int k=0;k<5;k++){
 preset(k);
 if(wcsstr(args,L"--validation")){
    int expr[]={6,16,22,2,12};
    float angle[]={-32,22,13,-54,145},phi[]={37,-42,51,-19,77};
    choose(expr[k]);previousKey=look;yaw=angle[k];light=phi[k];
 }
 if(wcsstr(args,L"--confirm")){
    int expr[]={8,20,22,14,12};
    float angle[]={29,-10,-28,32,-123},phi[]={-33,35,-32,48,-65};
    choose(expr[k]);previousKey=look;yaw=angle[k];light=phi[k];
 }
 for(int a=0;a<2;a++){
 linearMode=a;render(0,frame.data());
 ofstream(to_string(k)+(a?".linear":".rgba"),ios::binary).write((char*)frame.data(),frame.size()*4);
 }}
 shutdown_vk();return 0;
 }
 ofstream log(soak?"soak.csv":"run.csv");
 RECT clientRect{};GetClientRect(windowHandle,&clientRect);
 ofstream visibility;
 if(soak){
    visibility.open("window.csv");visibility<<"elapsed_s,visible,minimized,client_w,client_h,reference,action\n";
 }
 log.precision(12);
 log<<"# screen_width,"<<GetSystemMetrics(SM_CXSCREEN)<<",init_ms,"<<(secs()-start)*1000<<",asset,"<<h[62]<<",scene,"<<stats[0]<<",color,"<<stats[1]<<",depth,"<<stats[2]<<"\n";
 log<<"elapsed,frame_ms,anim_ms,submit_ms,shadow_ms,face_ms,hair_ms,post_ms,blit_ms,present_ms,expression\n";
 double begin=secs(),last=begin,caption=0;int frames=0,action=-1;
 while(!stop){
 MSG msg;while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessageW(&msg);}
 if(IsIconic(windowHandle)){if(soak)throw runtime_error("Soak interrupted");Sleep(60);last=secs();continue;}
 double now=secs(),t=now-begin;
 if(soak){
  if(t>=1801)break;
  int a=int(t/3)%26;
  if(a!=action){choose(a%24);blink=a==24;gaze=a==25;action=a;}
  yaw=float(t*17);light=float(t*35);intensity=float(1+.42*sin(t));
 }else if(spin)yaw+=float(now-last)*20;
 last=now;
 render(t);
 double ms=(secs()-now)*1000;
 log<<t<<","<<ms<<","<<animMs<<","<<last_us*.001<<","<<gpu[0]<<","<<gpu[1]<<","<<gpu[2]<<","<<gpu[3]<<","<<gpu[4]<<","<<presentMs<<","<<look<<"\n";
 frames++;
 if(t-caption>.55){
 if(soak){GetClientRect(windowHandle,&clientRect); visibility<<t<<","<<IsWindowVisible(windowHandle)<<","<<IsIconic(windowHandle)<<","<<clientRect.right<<","<<clientRect.bottom<<","<<reference<<","<<action<<endl;}
 wchar_t title[512];swprintf_s(title,L"ASR   /   芽     %s   ·   %s    |    %.1f FPS     %.2f ms    GPU %.2f ms    %.0f MiB    |    %s",soak?L"Vulkan 自动长测":reference?L"Cycles":L"Vulkan",names[look],frames/(t-caption),ms,gpu[0]+gpu[1]+gpu[2]+gpu[3]+gpu[4],double(stats[0]+stats[1]+stats[2])/1048576.,soak?L"Esc 停止测试":L"F12 帮助   R 对照");
 SetWindowTextW(windowHandle,title);frames=0;caption=t;log.flush();
 }
 }
 shutdown_vk();if(windowHandle)DestroyWindow(windowHandle);
 if(soak&&stop){ofstream("interrupted.log")<<"Window closed before completion";return 2;}
 return 0;
 }catch(exception& e){
 ofstream("failure.log")<<e.what();shutdown_vk();
 if(!test)MessageBoxA(nullptr,e.what(),"ASR Viewer",MB_OK|MB_ICONERROR);return 1;
 }
}

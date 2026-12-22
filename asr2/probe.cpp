#define wWinMain ViewerEntry
#include "viewer.cpp"
#undef wWinMain
#include <iostream>
int main(int argc,char** argv){
 try{
 if(argc!=2)return 2;
 loadScene(argv[1]);
 for(int i=0;i<64;i++){
    render(secs());
    std::cout<<gpu[0]+gpu[1]+gpu[2]+gpu[3]+gpu[4]<<std::endl;
 }
 shutdown_vk();return 0;
 }catch(exception& e){std::cerr<<e.what();return 1;}
}

"""Separate diagnostic bridge. No query result transfer in the measured loop."""
from common import *
import subprocess
def build(out,file,name):
    s=file.read_text(encoding='utf8')
    for before,after in [
      ('VkInstance instance{};', 'VkInstance instance{}; VkQueryPool clock{}; uint32_t tick{}; double ns{};'),
      ('physical=a;', 'physical=a;ns=info.properties.limits.timestampPeriod;'),
      ('float priority=1;', 'if(q>=count||queues[q].timestampValidBits!=64) throw std::runtime_error("64-bit timestamps required");float priority=1;'),
      ('vkGetDeviceQueue(d,q,0,&queue);', '''vkGetDeviceQueue(d,q,0,&queue);
       VkQueryPoolCreateInfo ciq{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
       ciq.queryType=VK_QUERY_TYPE_TIMESTAMP;ciq.queryCount=8192;
       VK(vkCreateQueryPool(d,&ciq,nullptr,&clock));'''),
      ('transition(rgb,VK_IMAGE_LAYOUT_UNDEFINED','''if(tick>=8192) throw std::runtime_error("sample capacity");
        if(!tick)vkCmdResetQueryPool(cmd,clock,0,8192);
        vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,clock,tick++);
        transition(rgb,VK_IMAGE_LAYOUT_UNDEFINED'''),
      ('vkCmdEndRendering(cmd);','vkCmdEndRendering(cmd);vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,clock,tick++);'),
      ('vkDeviceWaitIdle(d);','vkDeviceWaitIdle(d);vkDestroyQueryPool(d,clock,nullptr);')]:
        if s.count(before)!=1:raise ValueError(before)
        s=s.replace(before,after)
    s+="""
API int batch_ns(double* out,uint32_t n) {
    if(!live||n*2!=live->tick||!out)return -1;
    std::vector<uint64_t> ticks(n*2);
    auto result=vkGetQueryPoolResults(live->d,live->clock,0,n*2,n*16,ticks.data(),8,VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT);
    if(result!=VK_SUCCESS)return -2;
    for(unsigned i=0;i<n;++i) out[i]=live->ns*(ticks[i*2+1]-ticks[i*2]);
    return 0;
}
"""
    sdk=Path(os.environ['VULKAN_SDK'])
    (out/(name+'.cpp')).write_text(s,encoding='utf8')
    subprocess.run(['cl.exe','/O2','/std:c++17','/EHsc','/LD','/nologo','/I',str(sdk/'Include'),name+'.cpp',
                    '/link','/LIBPATH:'+str(sdk/'Lib'),'vulkan-1.lib','/OUT:'+name+'.dll'],cwd=out,check=True)
if __name__=='__main__':
    out=checked_dir(x/sys.argv[1])
    build(out,repo/'p02/draw.cpp','single')
    build(out,x/'AA01/aa.cpp','multi')

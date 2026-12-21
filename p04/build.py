"""Generate an ASR-only experimental variant of the existing graphics consumer."""
import sys,os,json,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p03c'))
from stamp import build
from common import x,checked_dir,np,read


def compile_at(out):
    offset=16*read(x/'K01/Player_exp/controls.json')['lut']
    spv=out/'expand.spv'
    subprocess.run(['glslc','--target-env=vulkan1.3',f'-DLUT_WORD={offset//4}u',str(HERE/'expand.comp'),'-o',str(spv)],check=True)
    subprocess.run(['spirv-val','--target-env','vulkan1.3',str(spv)],check=True)
    words=','.join(map(str,np.fromfile(spv,'<u4')))
    base=x/'AA01/aa.cpp'
    build(out,base,'plain')
    s=base.read_text('utf8')
    for old,new in [
        ('struct Renderer {',f'constexpr uint64_t OFFSET={offset}; constexpr uint32_t words[]={{{words}}};\nstruct Renderer {{\nVkShaderModule cs{{}};VkPipeline compute{{}};VkQueryPool diag{{}};'),
        ('float priority=1;', 'if(!(queues[q].queueFlags&VK_QUEUE_COMPUTE_BIT))throw std::runtime_error("compute queue required");float priority=1;'),
        ('buffer(scene,n,','buffer(scene,n,VK_BUFFER_USAGE_TRANSFER_SRC_BIT|'),
        ('1,VK_SHADER_STAGE_VERTEX_BIT,nullptr','1,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_COMPUTE_BIT,nullptr'),
        ('VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&pipe));',
         'VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&pipe));\n'+(HERE/'init.inc').read_text('utf8')),
        ('vkDestroyPipeline(d,pipe,nullptr);','vkDestroyQueryPool(d,diag,nullptr);vkDestroyPipeline(d,compute,nullptr);vkDestroyShaderModule(d,cs,nullptr);vkDestroyPipeline(d,pipe,nullptr);')]:
        assert s.count(old)==1,old
        s=s.replace(old,new)
    s+="""
API int inspect_table(void* out,double* us){
    try{
        if(!live||!out||!us)return -1;
        auto& r=*live;
        uint64_t t[3];
        VK(vkGetQueryPoolResults(r.d,r.diag,0,3,sizeof(t),t,8,VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT));
        for(int i=0;i<2;i++)us[i]=(t[i+1]-t[i])*r.ns/1000.;
        if(!r.host.obj)r.buffer(r.host,r.pixBytes,VK_BUFFER_USAGE_TRANSFER_DST_BIT,false);
        r.begin();
        VkBufferCopy c{OFFSET,0,32896};
        vkCmdCopyBuffer(r.cmd,r.scene.obj,r.host.obj,1,&c);
        r.submit();
        void* src=nullptr;VK(vkMapMemory(r.d,r.host.mem,0,32896,0,&src));
        std::memcpy(out,src,32896);vkUnmapMemory(r.d,r.host.mem);
        return 0;
    }catch(const std::exception& e){message=e.what();return 1;}
}
"""
    gen=out/'variant.cpp'
    gen.write_text(s,'utf8')
    build(out,gen,'shared')


if __name__=='__main__':
    compile_at(checked_dir(x/sys.argv[1]))

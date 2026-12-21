"""Extend the P05B bridge in the build directory. No source asset changes."""
from pathlib import Path
import os,sys,subprocess,json
here=Path(__file__).resolve().parent
root=here.parent
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True)
import tempfile
with tempfile.TemporaryDirectory(dir=out) as tmp:
    aa=Path(tmp)/'aa'
    subprocess.run([sys.executable,str(root/'p03c/msaa.py'),str(aa)],check=True)
    s=(aa/'aa.cpp').read_text(encoding='utf8')
s='#include <chrono>\nstatic double last_us;\n'+s.replace('VK(vkQueueSubmit','auto tic=std::chrono::steady_clock::now();VK(vkQueueSubmit').replace(
    'VK(vkQueueWaitIdle','last_us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-tic).count();VK(vkQueueWaitIdle')
s+='\nAPI double submit_time(){return last_us;}\n'
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
# Fine fibers composite over opaque geometry without destroying the diffusion tag.
patch('VkPipeline pipe{};', 'VkPipeline pipe{},finePipe{};')
create='VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&pipe));'
patch(create,create+"""
        zs.depthWriteEnable=VK_FALSE;
        att.colorWriteMask=7;
        att.blendEnable=VK_TRUE;
        att.srcColorBlendFactor=VK_BLEND_FACTOR_SRC_ALPHA;
        att.dstColorBlendFactor=VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA;
        VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&finePipe));""")
patch('vkDestroyPipeline(d,pipe,nullptr);','vkDestroyPipeline(d,finePipe,nullptr);vkDestroyPipeline(d,pipe,nullptr);')
pres=(root/'p05b/present.inc').read_text()
pres=pres.replace('    if(!ok||caps.currentExtent.width!=size.width||caps.currentExtent.height!=size.height||','    client=caps.currentExtent;\n    if(!ok||').replace('ci.imageExtent=size','ci.imageExtent=client').replace('blit.srcOffsets[1]=blit.dstOffsets[1]={1920,1080,1};','blit.srcOffsets[1]={1920,1080,1};blit.dstOffsets[1]={int(client.width),int(client.height),1};').replace('VK_FILTER_NEAREST','VK_FILTER_LINEAR')
s='#define NOMINMAX\n#define VK_USE_PLATFORM_WIN32_KHR\n'+s
patch('struct Renderer {','static HWND windowHandle;static double gpu[5],presentMs;\nstruct Renderer {\nVkExtent2D client{};VkQueryPool timer{};float tick=1;\n'+pres)
patch('VK(vkCreateInstance','const char* ext[]={"VK_KHR_surface","VK_KHR_win32_surface"};ici.enabledExtensionCount=2;ici.ppEnabledExtensionNames=ext;VK(vkCreateInstance')
patch('VK(vkCreateDevice','const char* sw="VK_KHR_swapchain";di.enabledExtensionCount=1;di.ppEnabledExtensionNames=&sw;VK(vkCreateDevice')
patch('physical=a;','physical=a;tick=info.properties.limits.timestampPeriod;')
patch('vkGetDeviceQueue(d,q,0,&queue);','''vkGetDeviceQueue(d,q,0,&queue);
        if(windowHandle)attachWindow(q);
        VkQueryPoolCreateInfo query{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
        query.queryType=VK_QUERY_TYPE_TIMESTAMP;query.queryCount=6;
        VK(vkCreateQueryPool(d,&query,nullptr,&timer));''')
patch('vkDeviceWaitIdle(d);','vkDeviceWaitIdle(d);vkDestroyQueryPool(d,timer,nullptr);vkDestroyFence(d,acquired,nullptr);vkDestroySwapchainKHR(d,swap,nullptr);')
patch('vkDestroyInstance(instance,nullptr);','if(surf)vkDestroySurfaceKHR(instance,surf,nullptr);vkDestroyInstance(instance,nullptr);')
patch('VK_SHADER_STAGE_VERTEX_BIT,nullptr','VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,nullptr')
patch('VK_SHADER_STAGE_VERTEX_BIT,0,96','VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,128')
patch('(sizePush!=64 && sizePush!=96)','sizePush!=128')
patch('VK_PIPELINE_STAGE_VERTEX_INPUT_BIT|VK_PIPELINE_STAGE_VERTEX_SHADER_BIT,','VK_PIPELINE_STAGE_VERTEX_INPUT_BIT|VK_PIPELINE_STAGE_VERTEX_SHADER_BIT|VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,')
a=s.index('        transition(rgb,')
b=s.index('        vkCmdPushConstants',a)
c=s.index('        if(pixels)',b)
before=s[a:b]
before=before.replace('ca.loadOp=', 'if(!shadow){ca.clearValue.color={{.8829268f,.76249206f,1.4144852f,0.f}};}ca.loadOp=')
s=s[:a]+(here/'passes.inc').read_text().replace('// setup attachments',before)+s[c:]
patch('        submit();\n        if(pixels)', '''        if(windowHandle)copyToWindow();
        stamp(5);submit();
        uint64_t times[6];
        VK(vkGetQueryPoolResults(d,timer,0,6,sizeof(times),times,8,VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT));
        for(int j=0;j<5;j++)gpu[j]=double(times[j+1]-times[j])*tick/1e6;
        if(windowHandle){auto begin=std::chrono::steady_clock::now();showFrame();presentMs=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();}
        if(pixels)''')
(out/'bridge.inc').write_text(s)
model=json.loads((root/'reports/P06E-formula.json').read_text())['numeric']
parts=[]
for (i,j),value in zip(model['terms'],model['coeff']):
    term='('+str(value)+')'
    for name,p in [('r',i),('u',j)]:
        if p:term+=('*' if p>0 else '/')+'('+'*'.join([name]*abs(p))+')'
    parts.append(term)
assert model['power']==-.5
fn='float distribution(float u,float r){if(r<.3||r>.95){float a=r*r*r*r;float b=1.-u*u+a*u*u;return a/(3.14159265*b*b);}float z='+'+'.join(parts)+';return 1./(z*z);}\n'
for stage in ('vert','frag'):
    text=(here/('scene.'+stage)).read_text().replace('void main()',fn+'void main()')
    (out/('scene.'+stage)).write_text(text)
    subprocess.run(['glslc','--target-env=vulkan1.3','-O','scene.'+stage,'-o',stage+'.spv'],cwd=out,check=True)
    subprocess.run(['spirv-val','--target-env','vulkan1.3',stage+'.spv'],cwd=out,check=True)
sdk=Path(os.environ['VULKAN_SDK'])
subprocess.run(['cl.exe','/nologo','/std:c++17','/utf-8','/MT','/O2','/EHsc','/I'+str(sdk/'Include'),'/I'+str(out),str(here/('probe.cpp' if '--probe' in sys.argv else 'viewer.cpp')),'/Fe:'+('probe.exe' if '--probe' in sys.argv else 'ASR-Viewer.exe'),'/link',('/SUBSYSTEM:CONSOLE' if '--probe' in sys.argv else '/SUBSYSTEM:WINDOWS'),str(sdk/'Lib/vulkan-1.lib'),'user32.lib','gdi32.lib'],cwd=out,check=True)

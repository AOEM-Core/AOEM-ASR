"""Optional Win32 FIFO validation; the reference viewer uses the actual Blender display transform."""
from run import *
from ctypes import wintypes as W
from compile_b import x,checked_dir,build,here,store,np

def compile_display(dest):
    cpp=(x/'EyeBuild02/clock.cpp').read_text()
    cpp='#define NOMINMAX\n#define VK_USE_PLATFORM_WIN32_KHR\n'+cpp
    for old,new in [
        ('struct Renderer {','static HWND windowHandle; API void set_window(HWND h){windowHandle=h;}\nstruct Renderer {\n'+(here/'present.inc').read_text()),
        ('VK(vkCreateInstance','const char* ext[]={"VK_KHR_surface","VK_KHR_win32_surface"};ici.enabledExtensionCount=2;ici.ppEnabledExtensionNames=ext;VK(vkCreateInstance'),
        ('VK(vkCreateDevice','const char* sw="VK_KHR_swapchain";di.enabledExtensionCount=1;di.ppEnabledExtensionNames=&sw;VK(vkCreateDevice'),
        ('vkGetDeviceQueue(d,q,0,&queue);','vkGetDeviceQueue(d,q,0,&queue);attachWindow(q);'),
        ('        submit();\n        if(pixels)', '        copyToWindow();submit();showFrame();\n        if(pixels)'),
        ('vkDeviceWaitIdle(d);','vkDeviceWaitIdle(d);vkDestroyFence(d,acquired,nullptr);vkDestroySwapchainKHR(d,swap,nullptr);'),
        ('vkDestroyInstance(instance,nullptr);','if(surf)vkDestroySurfaceKHR(instance,surf,nullptr);vkDestroyInstance(instance,nullptr);'),
        ('ca.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;', 'ca.clearValue.color={{.50f,.51f,.61f,1.f}};ca.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;')]:
        assert cpp.count(old)==1,old
        cpp=cpp.replace(old,new)
    file=dest/'display.cpp'
    file.write_text(cpp)
    build(dest,file,'face')
    for file in ['vert.spv','frag.spv']:
        (dest/file).write_bytes((x/'EyeSeal02'/file).read_bytes())

def present(dest,output):
    user=C.windll.user32
    user.SetThreadDpiAwarenessContext(C.c_void_p(-4))
    user.CreateWindowExW.restype=W.HWND
    window=user.CreateWindowExW(0x08000080,'STATIC','ASR P05B',0x80000000,0,0,1920,1080,0,0,0,0)
    if not window:raise C.WinError()
    window=W.HWND(window)
    try:
        lib=C.CDLL(str(dest/'face.dll'))
        lib.set_window(window)
        user.ShowWindow(window,4)
        msg=W.MSG()
        package=x/'EyeSeal02'
        start=time.perf_counter()
        with Face(package,dest) as player:
            init=(time.perf_counter()-start)*1000
            player.rules=read(package/'program.json')['rules']
            times=[]
            for i in range(330):
                start=time.perf_counter()
                while user.PeekMessageW(C.byref(msg),0,0,0,1):
                    user.TranslateMessage(C.byref(msg));user.DispatchMessageW(C.byref(msg))
                player.draw(player.controls(motion(13-13*math.cos(i*math.pi/150)),9))
                times.append((time.perf_counter()-start)*1000)
            assert player.copies==0
            result=dict(init_ms=init,frames=300,wall_ms=np.percentile(times[30:],[50,95,99]).tolist(),
                        mean_ms=float(np.mean(times[30:])))
            print(result)
            store(output/'fifo.json',result)
    finally:user.DestroyWindow(window)

if __name__=='__main__':
    if sys.argv[1]=='build':compile_display(checked_dir(x/sys.argv[2]))
    else:present(x/sys.argv[1],checked_dir(x/sys.argv[2]))

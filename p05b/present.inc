// Win32 display experiment. Reuses the existing device, queue and resolved color.
VkSurfaceKHR surf{};
VkSwapchainKHR swap{};
VkFence acquired{};
std::vector<VkImage> frames;
uint32_t imageID=0;
void attachWindow(uint32_t q){
    VkWin32SurfaceCreateInfoKHR wi{VK_STRUCTURE_TYPE_WIN32_SURFACE_CREATE_INFO_KHR};
    wi.hinstance=GetModuleHandleW(nullptr);
    wi.hwnd=windowHandle;
    VK(vkCreateWin32SurfaceKHR(instance,&wi,nullptr,&surf));
    VkBool32 ok=0;
    VK(vkGetPhysicalDeviceSurfaceSupportKHR(physical,q,surf,&ok));
    VkSurfaceCapabilitiesKHR caps{};
    VK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(physical,surf,&caps));
    if(!ok||caps.currentExtent.width!=size.width||caps.currentExtent.height!=size.height||
       !(caps.supportedUsageFlags&VK_IMAGE_USAGE_TRANSFER_DST_BIT))
        throw std::runtime_error("native swapchain not supported");
    uint32_t total=0;
    VK(vkGetPhysicalDeviceSurfaceFormatsKHR(physical,surf,&total,nullptr));
    std::vector<VkSurfaceFormatKHR> formats(total);
    VK(vkGetPhysicalDeviceSurfaceFormatsKHR(physical,surf,&total,formats.data()));
    bool found=false;
    for(auto f:formats)if(f.format==VK_FORMAT_B8G8R8A8_SRGB&&f.colorSpace==VK_COLOR_SPACE_SRGB_NONLINEAR_KHR) found=true;
    if(!found)throw std::runtime_error("missing sRGB surface");
    VkSwapchainCreateInfoKHR ci{VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR};
    ci.surface=surf;ci.minImageCount=caps.minImageCount;
    ci.imageFormat=VK_FORMAT_B8G8R8A8_SRGB;ci.imageColorSpace=VK_COLOR_SPACE_SRGB_NONLINEAR_KHR;
    ci.imageExtent=size;ci.imageArrayLayers=1;ci.imageUsage=VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    ci.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE;ci.preTransform=caps.currentTransform;
    ci.compositeAlpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;ci.presentMode=VK_PRESENT_MODE_FIFO_KHR;ci.clipped=VK_TRUE;
    VK(vkCreateSwapchainKHR(d,&ci,nullptr,&swap));
    VK(vkGetSwapchainImagesKHR(d,swap,&total,nullptr));
    frames.resize(total);
    VK(vkGetSwapchainImagesKHR(d,swap,&total,frames.data()));
    VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VK(vkCreateFence(d,&fi,nullptr,&acquired));
}
void copyToWindow(){
    VK(vkResetFences(d,1,&acquired));
    VK(vkAcquireNextImageKHR(d,swap,3000000000ull,VK_NULL_HANDLE,acquired,&imageID));
    VK(vkWaitForFences(d,1,&acquired,VK_TRUE,3000000000ull));
    transition(rgb,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_TRANSFER_READ_BIT);
    Image dst{};dst.obj=frames[imageID];
    transition(dst,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_TRANSFER_WRITE_BIT);
    VkImageBlit blit{};
    blit.srcSubresource=blit.dstSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
    blit.srcOffsets[1]=blit.dstOffsets[1]={1920,1080,1};
    vkCmdBlitImage(cmd,rgb.obj,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,dst.obj,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&blit,VK_FILTER_NEAREST);
    VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
    b.image=dst.obj;b.oldLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;b.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
    b.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};b.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,nullptr,0,nullptr,1,&b);
}
void showFrame(){
    VkPresentInfoKHR pi{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR};
    pi.swapchainCount=1;pi.pSwapchains=&swap;pi.pImageIndices=&imageID;
    VK(vkQueuePresentKHR(queue,&pi));
}

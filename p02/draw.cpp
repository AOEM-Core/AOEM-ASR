// Offscreen Vulkan graphics only. No compute queue, no backend policy.
// One immutable buffer contains the indexed geometry, vertex responses and material coefficients.
#include <vulkan/vulkan.h>
#include <vector>
#include <stdexcept>
#include <string>
#include <cstring>
#include <cstdio>
#include <cstdint>
#include <memory>
#define API extern "C" __declspec(dllexport)
#define VK(x) do {VkResult result=(x); if(result!=VK_SUCCESS) throw std::runtime_error(std::string(#x)+" returned "+std::to_string(result));}while(0)
struct Alloc {VkDeviceMemory mem{}; VkDeviceSize bytes{};};
struct Buffer:Alloc { VkBuffer obj{}; };
struct Image:Alloc { VkImage obj{}; VkImageView view{}; };
struct Renderer {
    VkInstance instance{};
    VkPhysicalDevice physical{};
    VkPhysicalDeviceMemoryProperties types{};
    VkDevice d{};
    VkQueue queue{};
    VkCommandPool pool{};
    VkCommandBuffer cmd{};
    VkDescriptorPool db{};
    VkDescriptorSetLayout dl{};
    VkDescriptorSet ds{};
    VkPipelineLayout pl{};
    VkPipeline pipe{};
    VkShaderModule vs{},fs{};
    VkExtent2D size{};
    Buffer scene,host;
    Image rgb,depth;
    uint64_t indexOffset{}, sceneBytes{}, pixBytes{};
    VkDeviceSize memory(Alloc &a, VkMemoryRequirements r,VkMemoryPropertyFlags flag){
        for(uint32_t i=0;i<types.memoryTypeCount;i++){
            if(!(r.memoryTypeBits&(1u<<i)) || (types.memoryTypes[i].propertyFlags&flag)!=flag) continue;
            VkMemoryAllocateInfo info{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
            info.allocationSize=r.size;info.memoryTypeIndex=i;
            VK(vkAllocateMemory(d,&info,nullptr,&a.mem));
            return a.bytes=r.size;
        }
        throw std::runtime_error("memory type unavailable");
    }
    void buffer(Buffer &b,uint64_t n,VkBufferUsageFlags usage,bool local){
        VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        info.size=n;info.usage=usage;
        VK(vkCreateBuffer(d,&info,nullptr,&b.obj));
        VkMemoryRequirements r; vkGetBufferMemoryRequirements(d,b.obj,&r);
        memory(b,r,local?VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT:VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
        VK(vkBindBufferMemory(d,b.obj,b.mem,0));
    }
    void image(Image &a,VkFormat fmt,VkImageUsageFlags use,VkImageAspectFlags aspect){
        VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ci.imageType=VK_IMAGE_TYPE_2D; ci.extent={size.width,size.height,1};
        ci.format=fmt;ci.mipLevels=ci.arrayLayers=1;ci.samples=VK_SAMPLE_COUNT_1_BIT;ci.usage=use;
        VK(vkCreateImage(d,&ci,nullptr,&a.obj));
        VkMemoryRequirements r;vkGetImageMemoryRequirements(d,a.obj,&r);
        memory(a,r,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        VK(vkBindImageMemory(d,a.obj,a.mem,0));
        VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
        vi.image=a.obj;vi.viewType=VK_IMAGE_VIEW_TYPE_2D;vi.format=fmt;vi.subresourceRange={aspect,0,1,0,1};
        VK(vkCreateImageView(d,&vi,nullptr,&a.view));
    }
    void begin(){
        VK(vkResetCommandPool(d,pool,0));
        VkCommandBufferBeginInfo b{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        b.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT; VK(vkBeginCommandBuffer(cmd,&b));
    }
    void submit(){
        VK(vkEndCommandBuffer(cmd));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount=1;si.pCommandBuffers=&cmd;
        VK(vkQueueSubmit(queue,1,&si,VK_NULL_HANDLE));
        VK(vkQueueWaitIdle(queue));
    }
    void drop(Buffer &b){
        vkDestroyBuffer(d,b.obj,nullptr);vkFreeMemory(d,b.mem,nullptr);b={};
    }
    void init(uint32_t w,uint32_t h,const unsigned char* uuid,const void* src,uint64_t n,uint64_t io,
              const uint32_t* v,size_t nv,const uint32_t* f,size_t nf,uint64_t* stats){
        size={w,h};indexOffset=io;sceneBytes=n;pixBytes=uint64_t(w)*h*16;
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO}; app.apiVersion=VK_API_VERSION_1_3;
        VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ici.pApplicationInfo=&app;
        VK(vkCreateInstance(&ici,nullptr,&instance));
        uint32_t count=0;VK(vkEnumeratePhysicalDevices(instance,&count,nullptr));
        std::vector<VkPhysicalDevice> devices(count);VK(vkEnumeratePhysicalDevices(instance,&count,devices.data()));
        for(auto a:devices){
            VkPhysicalDeviceIDProperties id{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
            VkPhysicalDeviceProperties2 info{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};info.pNext=&id;
            vkGetPhysicalDeviceProperties2(a,&info);
            if(std::memcmp(id.deviceUUID,uuid,16)==0){
                physical=a;
                if(io>info.properties.limits.maxStorageBufferRange) throw std::runtime_error("storage buffer too large");
                stats[4]=info.properties.driverVersion;
                break;
            }
        }
        if(!physical) throw std::runtime_error("no physical device matching AOEM UUID");
        vkGetPhysicalDeviceMemoryProperties(physical,&types);
        vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,nullptr);
        std::vector<VkQueueFamilyProperties> queues(count);vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,queues.data());
        uint32_t q=0;while(q<count&&!(queues[q].queueFlags&VK_QUEUE_GRAPHICS_BIT)) q++;
        if(q==count) throw std::runtime_error("no graphics queue");
        float priority=1;
        VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        qi.queueFamilyIndex=q;qi.queueCount=1;qi.pQueuePriorities=&priority;
        VkPhysicalDeviceDynamicRenderingFeatures dyn{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DYNAMIC_RENDERING_FEATURES}; dyn.dynamicRendering=VK_TRUE;
        VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};di.pNext=&dyn;di.queueCreateInfoCount=1;di.pQueueCreateInfos=&qi;
        VK(vkCreateDevice(physical,&di,nullptr,&d));
        vkGetDeviceQueue(d,q,0,&queue);
        VkCommandPoolCreateInfo pci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};pci.queueFamilyIndex=q;
        VK(vkCreateCommandPool(d,&pci,nullptr,&pool));
        VkCommandBufferAllocateInfo cai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        cai.commandPool=pool;cai.commandBufferCount=1;
        VK(vkAllocateCommandBuffers(d,&cai,&cmd));
        buffer(scene,n,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT|VK_BUFFER_USAGE_INDEX_BUFFER_BIT,true);
        buffer(host,n,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,false);
        void* dst=nullptr; VK(vkMapMemory(d,host.mem,0,n,0,&dst));std::memcpy(dst,src,n);vkUnmapMemory(d,host.mem);
        begin();VkBufferCopy copy{0,0,n};vkCmdCopyBuffer(cmd,host.obj,scene.obj,1,&copy);
        VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        mb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;mb.dstAccessMask=VK_ACCESS_INDEX_READ_BIT|VK_ACCESS_SHADER_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_VERTEX_INPUT_BIT|VK_PIPELINE_STAGE_VERTEX_SHADER_BIT,
                             0,1,&mb,0,nullptr,0,nullptr);
        submit();stats[3]=host.bytes;drop(host);
        VkFormat color=VK_FORMAT_R32G32B32A32_SFLOAT, z=VK_FORMAT_D32_SFLOAT;
        image(rgb,color,VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,VK_IMAGE_ASPECT_COLOR_BIT);
        image(depth,z,VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT,VK_IMAGE_ASPECT_DEPTH_BIT);
        stats[0]=scene.bytes;stats[1]=rgb.bytes;stats[2]=depth.bytes;
        VkDescriptorSetLayoutBinding binding{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_VERTEX_BIT,nullptr};
        VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};lc.bindingCount=1;lc.pBindings=&binding;
        VK(vkCreateDescriptorSetLayout(d,&lc,nullptr,&dl));
        VkDescriptorPoolSize slots{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};
        VkDescriptorPoolCreateInfo pc{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};pc.maxSets=pc.poolSizeCount=1;pc.pPoolSizes=&slots;
        VK(vkCreateDescriptorPool(d,&pc,nullptr,&db));
        VkDescriptorSetAllocateInfo sai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};sai.descriptorPool=db;sai.descriptorSetCount=1;sai.pSetLayouts=&dl;
        VK(vkAllocateDescriptorSets(d,&sai,&ds));
        VkDescriptorBufferInfo bi{scene.obj,0,io};
        VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};wr.dstSet=ds;wr.descriptorCount=1;wr.descriptorType=binding.descriptorType;wr.pBufferInfo=&bi;
        vkUpdateDescriptorSets(d,1,&wr,0,nullptr);
        VkPushConstantRange push{VK_SHADER_STAGE_VERTEX_BIT,0,96};
        VkPipelineLayoutCreateInfo li{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};li.setLayoutCount=1;li.pSetLayouts=&dl;
        li.pushConstantRangeCount=1;li.pPushConstantRanges=&push;
        VK(vkCreatePipelineLayout(d,&li,nullptr,&pl));
        VkPipelineShaderStageCreateInfo stages[2]{};
        auto stage=[&](int i,VkShaderModule& shader,const uint32_t* code,size_t len,VkShaderStageFlagBits type){
            VkShaderModuleCreateInfo ci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};ci.codeSize=len;ci.pCode=code;
            VK(vkCreateShaderModule(d,&ci,nullptr,&shader));
            stages[i].sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;stages[i].stage=type;stages[i].module=shader;stages[i].pName="main";
        };
        stage(0,vs,v,nv,VK_SHADER_STAGE_VERTEX_BIT);stage(1,fs,f,nf,VK_SHADER_STAGE_FRAGMENT_BIT);
        VkPipelineVertexInputStateCreateInfo vertex{VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
        VkPipelineInputAssemblyStateCreateInfo input{VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO}; input.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
        VkViewport vp{0,0,(float)w,(float)h,0,1}; VkRect2D sc{{0,0},size};
        VkPipelineViewportStateCreateInfo view{VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO};view.viewportCount=view.scissorCount=1;view.pViewports=&vp;view.pScissors=&sc;
        VkPipelineRasterizationStateCreateInfo rs{VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO};rs.lineWidth=1;rs.frontFace=VK_FRONT_FACE_CLOCKWISE;
        VkPipelineMultisampleStateCreateInfo ms{VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO};ms.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT;
        VkPipelineDepthStencilStateCreateInfo zs{VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
        zs.depthTestEnable=zs.depthWriteEnable=1;zs.depthCompareOp=VK_COMPARE_OP_LESS;
        VkPipelineColorBlendAttachmentState att{};att.colorWriteMask=15;
        VkPipelineColorBlendStateCreateInfo blend{VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};blend.attachmentCount=1;blend.pAttachments=&att;
        VkPipelineRenderingCreateInfo ri{VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO};ri.colorAttachmentCount=1;ri.pColorAttachmentFormats=&color;ri.depthAttachmentFormat=z;
        VkGraphicsPipelineCreateInfo pi{VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO};pi.pNext=&ri;pi.stageCount=2;pi.pStages=stages;
        pi.pVertexInputState=&vertex;pi.pInputAssemblyState=&input;pi.pViewportState=&view;pi.pRasterizationState=&rs;
        pi.pMultisampleState=&ms;pi.pDepthStencilState=&zs;pi.pColorBlendState=&blend;pi.layout=pl;
        VK(vkCreateGraphicsPipelines(d,VK_NULL_HANDLE,1,&pi,nullptr,&pipe));
    }
    void transition(Image& im,VkImageLayout old,VkImageLayout dest,VkImageAspectFlags aspect,VkAccessFlags access){
        VkImageMemoryBarrier bar{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        bar.srcAccessMask=old==VK_IMAGE_LAYOUT_UNDEFINED?0:VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        bar.dstAccessMask=access;bar.oldLayout=old;bar.newLayout=dest;bar.image=im.obj;
        bar.subresourceRange={aspect,0,1,0,1};bar.srcQueueFamilyIndex=bar.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,nullptr,0,nullptr,1,&bar);
    }
    void draw(const void* push,uint32_t sizePush,uint32_t first,uint32_t count,void* pixels){
        if((sizePush!=64 && sizePush!=96)||indexOffset+4ull*(first+uint64_t(count))>sceneBytes) throw std::runtime_error("draw bounds");
        begin();
        transition(rgb,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT);
        transition(depth,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL,VK_IMAGE_ASPECT_DEPTH_BIT,VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT|VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_READ_BIT);
        VkRenderingAttachmentInfo ca{VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};ca.imageView=rgb.view;ca.imageLayout=VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
        ca.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;ca.storeOp=VK_ATTACHMENT_STORE_OP_STORE;
        VkRenderingAttachmentInfo za{VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};za.imageView=depth.view;za.imageLayout=VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
        za.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR;za.storeOp=VK_ATTACHMENT_STORE_OP_DONT_CARE;za.clearValue.depthStencil.depth=1;
        VkRenderingInfo info{VK_STRUCTURE_TYPE_RENDERING_INFO};info.renderArea={{0,0},size};info.layerCount=1;info.colorAttachmentCount=1;info.pColorAttachments=&ca;info.pDepthAttachment=&za;
        vkCmdBeginRendering(cmd,&info);
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pipe);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pl,0,1,&ds,0,nullptr);
        vkCmdBindIndexBuffer(cmd,scene.obj,indexOffset,VK_INDEX_TYPE_UINT32);
        vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_VERTEX_BIT,0,sizePush,push);
        vkCmdDrawIndexed(cmd,count,1,first,0,0);vkCmdEndRendering(cmd);
        if(pixels){
            if(!host.obj)buffer(host,pixBytes,VK_BUFFER_USAGE_TRANSFER_DST_BIT,false);
            transition(rgb,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_TRANSFER_READ_BIT);
            VkBufferImageCopy c{};c.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};c.imageExtent={size.width,size.height,1};
            vkCmdCopyImageToBuffer(cmd,rgb.obj,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,host.obj,1,&c);
            VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            barrier.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;barrier.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&barrier,0,nullptr,0,nullptr);
        }
        submit();
        if(pixels){
            void* src=nullptr;VK(vkMapMemory(d,host.mem,0,pixBytes,0,&src));std::memcpy(pixels,src,pixBytes);vkUnmapMemory(d,host.mem);
        }
    }
    ~Renderer(){
        if(d){
            vkDeviceWaitIdle(d);
            vkDestroyPipeline(d,pipe,nullptr);vkDestroyShaderModule(d,vs,nullptr);vkDestroyShaderModule(d,fs,nullptr);
            vkDestroyPipelineLayout(d,pl,nullptr);vkDestroyDescriptorPool(d,db,nullptr);vkDestroyDescriptorSetLayout(d,dl,nullptr);
            for(Image* a:{&rgb,&depth}){vkDestroyImageView(d,a->view,nullptr);vkDestroyImage(d,a->obj,nullptr);vkFreeMemory(d,a->mem,nullptr);}
            drop(host);drop(scene);vkDestroyCommandPool(d,pool,nullptr);vkDestroyDevice(d,nullptr);
        }
        vkDestroyInstance(instance,nullptr);
    }
};
static std::unique_ptr<Renderer> live;
static std::string message;
API const char* error_text(){return message.c_str();}
API void shutdown_vk(){live.reset();}
API int start_vk(uint32_t w,uint32_t h,const unsigned char* uuid,const void* src,uint64_t n,uint64_t io,const uint32_t* v,size_t nv,const uint32_t* f,size_t nf,uint64_t* stats){
    try{live=std::make_unique<Renderer>();live->init(w,h,uuid,src,n,io,v,nv,f,nf,stats);return 0;}
    catch(const std::exception& e){message=e.what();live.reset();return 1;}
}
API int frame_vk(const void* pc,uint32_t n,uint32_t first,uint32_t count,void* pixels){
    try{if(!live)throw std::runtime_error("no renderer");live->draw(pc,n,first,count,pixels);return 0;}
    catch(const std::exception& e){message=e.what();return 1;}
}

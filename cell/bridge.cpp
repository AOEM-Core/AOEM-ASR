#include "bridge.inc"

// Select a physical GPU by UUID. Never accept an ICD software fallback.
API int cell_device_limits(uint8_t* uuid, char* name, int pinned, uint32_t* range) {
    VkInstance instance{};
    try {
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.apiVersion=VK_API_VERSION_1_3;
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ci.pApplicationInfo=&app;
        VK(vkCreateInstance(&ci,nullptr,&instance));
        uint32_t count=0;
        VK(vkEnumeratePhysicalDevices(instance,&count,nullptr));
        std::vector<VkPhysicalDevice> devices(count);
        VK(vkEnumeratePhysicalDevices(instance,&count,devices.data()));
        unsigned found=0;
        for(auto dev:devices){
            VkPhysicalDeviceIDProperties id{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
            VkPhysicalDeviceProperties2 info{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};
            info.pNext=&id;
            vkGetPhysicalDeviceProperties2(dev,&info);
            auto &p=info.properties;
            if(p.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU || p.apiVersion<VK_API_VERSION_1_3 ||
               (!pinned && p.vendorID!=0x10de) || (pinned && std::memcmp(id.deviceUUID,uuid,16))) continue;
            std::memcpy(uuid,id.deviceUUID,16);
            std::memcpy(name,p.deviceName,VK_MAX_PHYSICAL_DEVICE_NAME_SIZE);
            if(range)*range=p.limits.maxStorageBufferRange;
            found++;
        }
        if(found!=1)throw std::runtime_error("Expected one native Vulkan GPU. Set ASR_DEVICE_UUID.");
        vkDestroyInstance(instance,nullptr);
        return 0;
    } catch(const std::exception& e) {
        if(instance)vkDestroyInstance(instance,nullptr);
        message=e.what();
        return 1;
    }
}
API int cell_device(uint8_t* uuid, char* name, int pinned) {
    return cell_device_limits(uuid,name,pinned,nullptr);
}
API void cell_times(double* out){std::memcpy(out,gpu,sizeof(gpu));}

auto stamp=[&](int i){vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,timer,i);};
        vkCmdResetQueryPool(cmd,timer,0,6);
        stamp(0);
        uint32_t args[32];std::memcpy(args,push,128);
        bool ref=args[3]!=0;
        for(int pass=0;pass<3;pass++){
            bool shadow=pass==0;
            bool post=pass==2;
            if(post&&ref){stamp(4);continue;}
            if(shadow&&ref){stamp(1);continue;}
            if(!ref)args[3]=shadow?0x3f800000u:post?0x40400000u:0;
            // setup attachments
            vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizePush,args);
            if(ref||post)vkCmdDraw(cmd,3,1,0,0);
            else vkCmdDrawIndexed(cmd,count,1,first,0,0);
            if(!shadow&&!post)stamp(2);
            if(!ref&&!post){
                uint32_t fine=shadow?0:args[27];
                vkCmdDrawIndexed(cmd,args[29]-fine,1,args[28]+fine,0,0);
                if(fine){
                    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,finePipe);
                    vkCmdDrawIndexed(cmd,fine,1,args[28],0,0);
                }
            }
            vkCmdEndRendering(cmd);
            if(!shadow&&!post)stamp(3);
            if(!post&&!ref){
                transition(rgb,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_TRANSFER_READ_BIT);
                VkBufferImageCopy map{};map.bufferOffset=16ull*args[26];map.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};map.imageExtent=shadow?VkExtent3D{1024,1024,1}:VkExtent3D{1920,1080,1};
                vkCmdCopyImageToBuffer(cmd,rgb.obj,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,scene.obj,1,&map);
                VkMemoryBarrier sync{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
                sync.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT|VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT|VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;
                sync.dstAccessMask=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT|VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;
                vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&sync,0,nullptr,0,nullptr);
                if(shadow)stamp(1);
            }else if(post)stamp(4);
        }

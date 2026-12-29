"""One resident R01 scene per process. Device setup only on explicit construction."""
import ctypes as ct
import hashlib
import json
import math
import operator
import os
from pathlib import Path
import sys
import threading

import numpy as np


def _library(root):
    manifest=json.loads((root/'asr-build.json').read_text())
    for name in ('vert.spv','frag.spv','libasr_cell.so'):
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=manifest['products'][name]:
            raise ValueError('Changed ASR build artifact '+name)
    api=ct.CDLL(str(root/'libasr_cell.so'))
    ptr,u32,u64,size=ct.c_void_p,ct.c_uint32,ct.c_uint64,ct.c_size_t
    for name,args,result in [
        ('error_text',[],ct.c_char_p),('shutdown_vk',[],None),
        ('cell_device',[ptr,ptr,ct.c_int],ct.c_int),('cell_times',[ptr],None),
        ('start_vk',[u32,u32,ptr,ptr,u64,u64,ptr,size,ptr,size,ptr],ct.c_int),
        ('frame_vk',[ptr,u32,u32,u32,ptr],ct.c_int)]:
        f=getattr(api,name)
        f.argtypes=args
        f.restype=result
    series=manifest.get('volume_layout')=='asr.mask.tzyx.1'
    if series:
        api.cell_device_limits.argtypes=[ptr,ptr,ct.c_int,ct.POINTER(u32)]
        api.cell_device_limits.restype=ct.c_int
    return api,series


class Renderer:
    """Call load once per selection and frame on camera, light or measurement changes."""
    _exclusive=threading.Lock()

    def __init__(self,build_dir:Path,width:int,height:int):
        self._mutex=threading.RLock()
        self._active=False
        self._ready=False
        self.width,self.height=operator.index(width),operator.index(height)
        if min(self.width,self.height)<1 or self.width*self.height >= (1<<28) or sys.byteorder!='little':
            raise ValueError('Invalid framebuffer or byte order')
        root=Path(build_dir).resolve()
        self._api,self._series=_library(root)
        self._shaders=[(root/p).read_bytes() for p in ('vert.spv','frag.spv')]
        if not self._exclusive.acquire(blocking=False):
            raise RuntimeError('ASR bridge already active')
        self._active=True
        try:
            pin=os.environ.get('ASR_DEVICE_UUID','').removeprefix('GPU-').replace('-','')
            if pin and len(pin)!=32:
                raise ValueError('Invalid UUID')
            self._id=ct.create_string_buffer(bytes.fromhex(pin),16)
            label=ct.create_string_buffer(256)
            self._storage=None
            if self._series:
                limit=ct.c_uint32()
                self._check(self._api.cell_device_limits(self._id,label,int(bool(pin)),ct.byref(limit)))
                self._storage=limit.value
            else:
                self._check(self._api.cell_device(self._id,label,int(bool(pin))))
            self.uuid=self._id.raw.hex()
            self.device=label.value.decode('utf8','replace')
            self.stats=dict(device=self.device,uuid=self.uuid,backend='ASR-R01 Vulkan 1.3',
                            samples=4,uploads=0,frames=0,push_bytes=128)
        except BaseException:
            self.close()
            raise

    def _check(self,status):
        if status:
            raise RuntimeError(self._api.error_text().decode('utf8','replace'))

    @staticmethod
    def _layout(nx,ny,nz):
        dims=tuple(map(operator.index,(nx,ny,nz)))
        size=math.prod(dims)
        # Signed neighbour offsets in the gradient and uint addressing
        # apply to a single physical frame, never to the whole trajectory.
        if min(dims)<1 or max(dims)>0x7ffffffd or size>0xffffffff:
            raise ValueError('Invalid XYZ extent')
        return dims,size,(size+31)//32

    def max_series_frames(self,nx,ny,nz):
        """Address limit for this scene and scratch, not a free-memory estimate."""
        if not self._series:
            raise RuntimeError('Build lacks the resident time-stack shader')
        _,_,stride=self._layout(nx,ny,nz)
        return max(0,(self._storage//16-self.width*self.height)//stride)

    def load(self,data:bytes,nx:int,ny:int,nz:int):
        self._upload(data,nx,ny,nz,1,(1.,1.,1.))

    def load_series(self,data:bytes,nx:int,ny:int,nz:int,frames:int,pitch):
        """Upload TZYX masks registered on a shared grid, pitch in XYZ order."""
        if not self._series:
            raise RuntimeError('Build lacks the resident time-stack shader')
        self._upload(data,nx,ny,nz,operator.index(frames),pitch)

    def _upload(self,data,nx,ny,nz,frames,pitch):
        with self._mutex:
            if not self._active:
                raise RuntimeError('Closed renderer')
            dims,size,stride=self._layout(nx,ny,nz)
            if frames<1:
                raise ValueError('Empty series')
            if self._series:
                limit=self.max_series_frames(*dims)
                if frames>limit:
                    raise OverflowError(f'ASR storage range allows {limit} frames at {dims}, got {frames}')
            if not isinstance(data,bytes) or len(data)!=size*frames:
                raise ValueError('Expected one TZYX uint8 mask per voxel, x fastest')
            pitch=tuple(map(float,pitch))
            if len(pitch)!=3 or not all(math.isfinite(x) and x>0 for x in pitch):
                raise ValueError('Invalid XYZ voxel pitch')
            spacing=tuple(x/min(pitch) for x in pitch)
            if math.hypot(*(s*n for s,n in zip(spacing,dims)))>math.sqrt(np.finfo(np.float32).max):
                raise ValueError('Unrepresentable physical extent')
            labels=np.frombuffer(data,np.uint8).reshape(frames,size)
            if labels.max()>7:
                raise ValueError('Invalid channel flags')
            # Pad EACH mask to 16 bytes. The last odd voxel never shares
            # a nibble with the next frame or with the RGBA32F scratch.
            slots=stride*frames
            offset=16*(slots+self.width*self.height)
            scene=np.zeros(offset+12,dtype=np.uint8)
            packed=scene[:16*slots].reshape(frames,16*stride)
            np.left_shift(labels[:,1::2],4,out=packed[:,:size//2])
            packed[:,:(size+1)//2]|=labels[:,::2]
            scene[offset:].view('<u4')[:]=[0,1,2]
            v,f=self._shaders
            stats=(ct.c_uint64*5)()
            self._ready=False
            self._api.shutdown_vk()
            self._check(self._api.start_vk(self.width,self.height,self._id,scene.ctypes.data,
                                          scene.nbytes,offset,v,len(v),f,len(f),stats))
            self._stride=stride
            self._slot=slots
            self.shape=dims
            self._count=frames
            self._spacing=spacing
            self.stats.update(uploads=self.stats['uploads']+1,scene_bytes=stats[0],
                              color_bytes=stats[1],depth_bytes=stats[2],staging_bytes=stats[3],
                              driver=stats[4],shape=dims,series_frames=frames,voxel_pitch=pitch)
            self._pixels=np.empty((self.height,self.width,4),dtype=np.float32)
            self._ready=True

    def frame(self,yaw,pitch,zoom=1.48,cut=None,channels=7,light=0.,frame_index=0):
        with self._mutex:
            if not self._ready:
                raise RuntimeError('Load a scene first')
            index=operator.index(frame_index)
            if not 0<=index<self._count:
                raise ValueError('Frame outside resident series')
            cut=self.shape[2] if cut is None else operator.index(cut)
            channels=operator.index(channels)
            if not (1<=cut<=self.shape[2] and 1<=channels<=7):
                raise ValueError('Cut or channels outside the loaded mask')
            if not all(math.isfinite(x) for x in (yaw,pitch,zoom,light)) or not (1e-4<=zoom<=1e4):
                raise ValueError('Invalid camera')
            pc=np.zeros(32,dtype='<u4')
            pc.view('<f4')[:5]=[yaw%math.tau,pitch%math.tau,zoom,0.,light%math.tau]
            pc.view('<f4')[5:8]=self._spacing
            pc[15]=index*self._stride
            pc[8:12]=[*self.shape,cut]
            pc[12:15]=[self.width,self.height,channels]
            pc[26]=self._slot
            self._check(self._api.frame_vk(pc.ctypes.data,pc.nbytes,0,3,self._pixels.ctypes.data))
            times=(ct.c_double*5)()
            self._api.cell_times(times)
            self.stats.update(frames=self.stats['frames']+1,frame_index=index,pass_ms={
                'shadow':times[0],'materials_with_copy':sum(times[1:4]),'post':times[4]})
            if not np.isfinite(self._pixels).all():
                raise FloatingPointError('Nonfinite ASR output')
            return np.ascontiguousarray(np.rint(np.clip(self._pixels[:,:,:3],0,1)*255).astype(np.uint8))

    def close(self):
        with self._mutex:
            if self._active:
                self._api.shutdown_vk()
                self._ready=self._active=False
                self._exclusive.release()

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.close()

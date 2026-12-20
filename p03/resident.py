"""Graphics consumer of two immutable AOEM projections, one 64-byte control per draw."""
import sys,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p02'))
from runtime import Surface,Draw,material,digest,read

def pack_rig(states):
    packed=np.empty((*states.shape[:2],4),'<f4')
    packed[:,:,:3]=states[:,:,:3]
    for idx,n in enumerate(states[:,:,3:]):
        v=n/np.maximum(np.abs(n).sum(1,keepdims=True),1.e-10)
        u=np.where(v[:,2:3]>=0,v[:,:2],(1-abs(v[:,[1,0]]))*np.where(v[:,:2]<0,-1,1))
        s=np.ascontiguousarray(np.rint(u*32767),dtype='<i2')
        packed[idx,:,3].view('<u4')[:]=s.view('<u4').ravel()
    return packed

class Mouth(Surface):
    def __init__(self,prev,oral,fit):
        super().__init__(prev/'Surface01',prev/'Rig02',prev/'Anchor01')
        meta=read(fit/'fit.json')
        assert meta['source']==self.asset['source_sha256']
        assert meta['oral']==digest(oral/'export.json')
        for folder,files in [(oral,read(oral/'export.json')['hashes']),(fit,meta['assets'])]:
            for name,key in files.items():
                assert digest(folder/name)==key
        self.extra={k:np.load(fit/(k+'.npy')) for k in ('mix','key','wet','coeff','interior','views')}
        self.mouth=pack_rig(np.load(oral/'states.npy',mmap_mode='r'))
        self.count=self.mouth.shape[1]
        assert len(self.mouth)==len(self.verts) and self.extra['coeff'].shape==(11,4)
        assert self.extra['key'].shape==(self.vertices,9,4)
        assert self.extra['wet'].shape==(6,self.vertices,4)
        assert self.extra['interior'].shape==(26,self.count,4)
        assert self.extra['views'].shape==(6,self.vertices,4)
        # Blender can change quad diagonals during deformation. Keep the varying subset resident.
        dynamic=np.load(oral/'dynamic.npy').reshape(len(self.mouth),-1)
        self.pitch=(dynamic.shape[1]+3)//4
        self.diag=np.zeros((len(dynamic),self.pitch*4),'<f4')
        self.diag[:,:dynamic.shape[1]]=dynamic
        tri=np.load(oral/'faces.npy')
        changed=np.load(oral/'changed.npy')
        ids=np.load(oral/'ids.npy')
        assert read(oral/'export.json')['hidden_liner_states']==[0]
        assert np.array_equal(dynamic[0],tri[changed].ravel()) and dynamic.max()<self.count
        closed=tri[(ids[tri]!=7).all(1)].ravel().astype('<u4')+self.vertices
        oral_idx=np.r_[tri[~changed].ravel().astype('<u4'),self.count+np.arange(dynamic.shape[1],dtype='<u4')]+self.vertices
        self.face_ranges=list(self.ranges)
        self.oral_range=(len(self.tri),len(oral_idx))
        self.tri=np.r_[self.tri,oral_idx]
        # At full closure draw everything except the liner hidden by the master rig.
        first,n=self.ranges[0]
        self.ranges[0]=(len(self.tri),n+len(closed))
        self.tri=np.r_[self.tri,self.tri[:n],closed]
        self.ranges[1]=(self.ranges[1][0],self.ranges[1][1]+len(oral_idx))
        assert self.tri.dtype==np.uint32

    def pack(self,lut):
        assert lut.shape==(2,2,257,8)
        header=np.array([self.count,len(self.mouth),self.pitch,0],'<f4')
        chunks=[self.verts,self.attr,self.anchors,lut,header,self.extra['coeff'],
                self.extra['key'],self.extra['wet'],self.mouth,self.extra['interior'],self.diag,self.extra['views'],self.tri]
        assert all(a.dtype=='<f4' for a in chunks[:-1])
        return b''.join(c.tobytes() for c in chunks)

    def params(self,i,j,t,yaw,phi,gain):
        assert 0<=gain<=2 and np.isfinite([yaw,phi]).all()
        pc,span,tag=super().control(i,j,t,yaw,phi)
        pc[2]=gain # P03 uses a fixed vertex stride of 1, leaving the third lane free.
        return pc,span,self.face_ranges[self.ranges.index(span)]

def startup(studio,aoem,oral,fit,build,report):
    t0=time.perf_counter()
    prev=studio/'Scratch/YA-001/v009/ASR/P02'
    m=Mouth(prev,oral,fit)
    report.update(fit=digest(fit/'fit.json'),load_ms=(time.perf_counter()-t0)*1000)
    t1=time.perf_counter()
    luts=[];uuids=[]
    for label,w in [('base',m.w),('key',m.extra['mix'])]:
        job=report[label]={}
        luts.append(material(studio,aoem,w,job))
        uuids.append(job['prepare']['device_uuid'])
    assert uuids[0]==uuids[1]
    report.update(project_ms=(time.perf_counter()-t1)*1000,graphics={},oral_vertices=m.count)
    t2=time.perf_counter()
    draw=Draw(build,uuids[0],m,np.stack(luts),report['graphics'])
    report['init_vk_ms']=(time.perf_counter()-t2)*1000
    return m,draw

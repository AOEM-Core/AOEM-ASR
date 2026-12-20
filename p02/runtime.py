"""AOEM auto-dispatch is the only compute entry. Vulkan consumes material data and rasterizes."""
import sys,ctypes as C,time,contextlib
from pathlib import Path
import numpy as np
from factor import control,read,digest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p00'))
from aoem_wire import checked_client

def bf(x):
    u=np.ascontiguousarray(x,dtype='<f4').view('<u4')
    return ((u+0x7fff+((u>>16)&1))>>16).astype('<u2').tobytes()

@contextlib.contextmanager
def projection(studio,root,W,m,log):
    path=studio/'Scratch/YA-001/v009/AOEM170c38b0'
    # The packed2 base is zero (code 01). Actual dense map uses the public BF16 low rank branch.
    u,s,vt=np.linalg.svd(W,full_matrices=False)
    down,up=bf(np.sqrt(s[:,None])*vt),bf(u*np.sqrt(s))
    raw=bytes([0x55])*32+down+up
    log['coefficient_payload']=len(raw)
    with checked_client(root,path) as c:
        original=c.buf
        def measure(data):
            if data.startswith(b'AOV2'): log['request_bytes'].append(len(data))
            return original(data)
        log['request_bytes']=[]
        c.buf=measure
        prep,_=c.call('prepare',raw,m=m,k=16,n=8,rank=8,gain=1.,scale=1.,backend='auto')
        assert 'error' not in prep,prep
        log['prepare']=prep
        def execute(x):
            assert x.shape==(m,16)
            buf=bf(x)
            meta,y=c.call('execute',buf)
            assert 'error' not in meta,meta
            assert meta['plan_reused'] and meta['plan_id']==prep['plan_id'] and meta['device_uuid']==prep['device_uuid']
            assert meta['intermediate_host_transfer_bytes']==0 and meta['final_readback_bytes']==len(y)==m*32
            Y=np.frombuffer(y,'<f4').reshape(m,8)
            return Y,meta
        try:
            yield execute
        finally:
            rel,_=c.call('release')
            log['release']=rel
            assert rel.get('released') and rel['plan_id']==prep['plan_id']

def material(studio,root,W,report):
    # Periodic angular table (256 independent bins per anchor with identical endpoint sentinel).
    x=np.stack([control(i*360/256,b) for b in (0,1) for i in range(256)])
    with projection(studio,root,W,len(x),report) as run:
        y,report['execute']=run(x)
        repeat,report['repeat']=run(x)
        assert np.array_equal(y,repeat) and np.isfinite(y).all()
        assert report['execute']['input_payload_bytes']==x.size*2
        report['max_vs_fp64']=float(np.max(abs(y-x@W.T)))
        assert report['max_vs_fp64']<.035,report['max_vs_fp64']
        t=y.reshape(2,256,8)
        return np.concatenate([t,t[:,:1]],axis=1)

class Surface:
    def __init__(self,folder,rig=None,anchors=None):
        m=self.asset=read(folder/'asset.json')
        self.vertices=m['vertices']
        self.ranges=[(0,m['closed_count']),(m['closed_count'],m['opened_count'])]
        for k in ['verts','beta','attr','tri','ids','w']:
            setattr(self,k,np.load(folder/(k+'.npy')))
        self.routes=None
        self.stride=2
        if rig:
            meta=read(rig/'rig.json')
            assert meta['source_sha256']==m['source_sha256'] and meta['unchanged']
            assert digest(folder/'ids.npy')==meta['indices_sha256'] and digest(rig/'rig.npy')==meta['rig_sha256']
            self.routes=meta['routes']
            self.curves=meta['curves']
            # XYZ remains float32. The fourth lane stores the normal in octahedral SNORM16x2.
            states=np.load(rig/'rig.npy',mmap_mode='r')
            packed=np.empty((*states.shape[:2],1,4),dtype='<f4')
            packed[:,:,0,:3]=states[:,:,:3]
            for idx,n in enumerate(states[:,:,3:]):
                v=n/np.maximum(np.abs(n).sum(1,keepdims=True),1e-10)
                u=np.where(v[:,2:3]>=0,v[:,:2],(1-abs(v[:,[1,0]]))*np.where(v[:,:2]<0,-1,1))
                s=np.ascontiguousarray(np.rint(u*32767),dtype='<i2')
                packed[idx,:,0,3].view('<u4')[:]=s.view('<u4').ravel()
            self.verts=packed
            self.stride=1
            p=states[:,:,:3]
            roi=(abs(p[0,:,0]-.5)<18)&(p[0,:,1]<-78)&(abs(p[0,:,2]-746)<11)
            delta=p[:,roi,2]-p[0,roi,2]
            self.beta=np.clip(delta@delta[1]/(delta[1]@delta[1]),0,1)
            self.beta[0],self.beta[1]=0,1
        self.anchors=np.empty(0,dtype='<f4')
        if anchors:
            manifest=read(anchors/'anchors.json')
            assert self.routes and manifest['ids']==digest(folder/'ids.npy') and manifest['rig']==digest(rig/'rig.json')
            assert digest(anchors/'anchors.npy')==manifest['sha256']
            self.anchors=np.load(anchors/'anchors.npy')
            assert self.anchors.shape==(6,self.vertices,4)
        self.base=self.verts.size//4
        self.lutoff=self.base+(self.attr.size+self.anchors.size)//4
        assert self.lutoff+1028<2**24 and self.tri.max()<self.vertices
    def pack(self,lut):
        assert lut.shape==(2,257,8) and lut.dtype=='<f4'
        return b''.join(t.tobytes() for t in (self.verts,self.attr,self.anchors,lut,self.tri))
    def control(self,i,j,t,yaw,phi):
        assert 12<=i<=17 and 12<=j<=17 and 0<=t<=1
        mid=-1
        if self.routes is not None:
            if i==j:
                a=b=i-12;mix=0.
            else:
                if j<i:i,j,t=j,i,1-t
                route=self.routes[f'{i}_{j}']
                hi=next(n for n in range(1,len(route)) if route[n][0]>=t)
                left,a=route[hi-1];right,b=route[hi]
                mix=(t-left)/(right-left)
                mid=self.curves[f'{i}_{j}'][hi-1]
        elif (j-i)%6==1:
            q=((i-12)+t)*8
            a=int(q)%48;b=(a+1)%48;mix=q-int(q)
        else:
            a=(i-12)*8;b=(j-12)*8;mix=t
        beta=float((1-mix)*self.beta[a]+mix*self.beta[b])
        if mid>=0:
            beta=float(np.clip(beta+4*mix*(1-mix)*(self.beta[mid]-.5*(self.beta[a]+self.beta[b])),0.,1.))
        co,si=np.cos(np.deg2rad([yaw,phi])),np.sin(np.deg2rad([yaw,phi]))
        stride=self.vertices*self.stride
        # Store endpoint pair in the integer part and phase in the fraction.
        pair=(1+6*(i-12)+j-12+t*.5) if self.anchors.size else 0
        pc=np.array([self.lutoff,0,self.stride,mid*stride,a*stride,b*stride,self.base,mix,
                     co[0],si[0],co[1],si[1],beta,(1 if self.routes else 8)*stride,pair,(phi%360)*256/360],'<f4')
        closed=(a==0 and mix==0) or (b==0 and mix==1)
        return pc,self.ranges[int(not closed)],(a,b,mix,mid)
    def predict(self,tag):
        a,b,t,mid=tag
        p=(1-t)*self.verts[a,:,0,:3]+t*self.verts[b,:,0,:3]
        if mid>=0:
            p+=4*t*(1-t)*(self.verts[mid,:,0,:3]-.5*(self.verts[a,:,0,:3]+self.verts[b,:,0,:3]))
        return p

class Draw:
    def __init__(self,folder,uuid,mesh,lut,report):
        lib=self.lib=C.CDLL(str((folder/'draw.dll').resolve()))
        P,I,Z=C.c_void_p,C.c_uint32,C.c_uint64
        lib.start_vk.argtypes=[I,I,P,P,Z,Z,P,Z,P,Z,P]
        lib.frame_vk.argtypes=[P,I,I,I,P]
        lib.shutdown_vk.restype=None
        lib.error_text.restype=C.c_char_p
        data=mesh.pack(lut)
        off=len(data)-mesh.tri.nbytes
        v,f=[(folder/n).read_bytes() for n in ('vert.spv','frag.spv')]
        sizes=(Z*5)()
        if lib.start_vk(640,480,bytes.fromhex(uuid),data,len(data),off,v,len(v),f,len(f),sizes):
            raise RuntimeError(lib.error_text())
        report.update(scene_upload=len(data),geometry=mesh.verts.nbytes,vertex_response=mesh.attr.nbytes,
                      anchors=mesh.anchors.nbytes,material_lut=lut.nbytes,indices=mesh.tri.nbytes,device_uuid=uuid,
                      device_scene=sizes[0],device_color=sizes[1],device_depth=sizes[2],
                      initial_staging=sizes[3],driver=sizes[4],resolution=[640,480],
                      build_sha256={n:digest(folder/n) for n in ('draw.dll','vert.spv','frag.spv')})
    def frame(self,pc,span,readback=False,mode=0,coeff=None):
        pc[1]=mode
        if coeff is not None:
            pc=np.concatenate([pc,coeff.ravel()])
            pc[0]=-pc[0]
        p=np.empty((480,640,4),'<f4') if readback else None
        assert pc.dtype=='<f4' and pc.flags.c_contiguous and pc.nbytes==(96 if coeff is not None else 64)
        if self.lib.frame_vk(pc.ctypes.data,pc.nbytes,*span,p.ctypes.data if readback else None):
            raise RuntimeError(self.lib.error_text())
        return p
    def __enter__(self):return self
    def __exit__(self,*exc):self.lib.shutdown_vk()

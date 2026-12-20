"""Independent consumer of sealed AOEM outputs. Python standard library plus the local Vulkan bridge."""
import argparse,ctypes as C,math,json,time,hashlib,sys
from pathlib import Path

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def params(m,i,j,t,yaw,phi,gain):
    if not (12<=i<=17 and 12<=j<=17 and 0<=t<=1 and 0<=gain<=2 and math.isfinite(yaw+phi)):
        raise ValueError('invalid control')
    mid=-1
    if i==j:a=b=i-12;u=0.
    else:
        if j<i:i,j,t=j,i,1-t
        key=f'{i}_{j}'
        path=m['routes'][key]
        h=next(k for k in range(1,len(path)) if path[k][0]>=t)
        lo,a=path[h-1];hi,b=path[h]
        u=(t-lo)/(hi-lo)
        mid=m['curves'][key][h-1]
    beta=m['betas']
    B=(1-u)*beta[a]+u*beta[b]
    if mid>=0:B=max(0,min(1,B+4*u*(1-u)*(beta[mid]-.5*(beta[a]+beta[b]))))
    N=m['N']
    v,l=map(math.radians,(yaw,phi))
    packed=(C.c_float*16)(m['lut'],0,gain,mid*N,a*N,b*N,m['base'],u,math.cos(v),math.sin(v),
                          math.cos(l),math.sin(l),B,N,1+6*(i-12)+j-12+t*.5,(phi%360)*256/360)
    closed=(a==0 and u==0) or (b==0 and u==1)
    return packed,m['ranges'][int(not closed)]

class Player:
    def __init__(self,metadata,scene,library,vs,fs):
        if len(scene)!=metadata['upload'] or len(scene)-metadata['index_size']<=0:
            raise ValueError('scene size')
        self.meta=metadata
        lib=self.lib=C.CDLL(str(library.resolve()))
        Z,I,P=C.c_uint64,C.c_uint32,C.c_void_p
        lib.start_vk.argtypes=[I,I,P,P,Z,Z,P,Z,P,Z,P]
        lib.frame_vk.argtypes=[P,I,I,I,P]
        lib.error_text.restype=C.c_char_p
        lib.shutdown_vk.restype=None
        sizes=(Z*5)()
        if lib.start_vk(640,480,bytes.fromhex(metadata['uuid']),scene,len(scene),len(scene)-metadata['index_size'],
                        vs,len(vs),fs,len(fs),sizes):
            raise RuntimeError(lib.error_text())
        self.sizes=list(sizes)
        self.count=self.copies=0
    def render(self,pose,mode=0,dst=None):
        pc,span=params(self.meta,*pose)
        pc[1]=mode
        if self.lib.frame_vk(pc,64,*span,dst):
            raise RuntimeError(self.lib.error_text())
        self.count+=1
        if dst is not None:self.copies+=1
    def __enter__(self):return self
    def __exit__(self,*e):self.lib.shutdown_vk()
def load(root,aa=False):
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf8'))
    if manifest['format']!='ASR-03C-v1':raise ValueError('format')
    def verified(name):
        buf=(root/name).read_bytes()
        if sha256(buf)!=manifest['files'][name]:raise ValueError('asset integrity '+name)
        return buf
    m=json.loads(verified('controls.json'))
    lib='msaa.dll' if aa else 'draw.dll'
    verified(lib)
    return Player(m,verified('scene.bin'),root/lib,verified('vert.spv'),verified('frag.spv'))
def track(k):
    i=(k//37)%6
    return 12+i,12+(i+1)%6,(k%37)/37,28*math.sin(k*.055),145*math.cos(k*.031),1+.95*math.sin(k*.074)
def timing(p,cycles=222,warm=48):
    times=[];cmd=[];start=p.copies
    for k in range(-warm,cycles):
        t=time.perf_counter_ns()
        p.render(track(k))
        dt=(time.perf_counter_ns()-t)*1.e-6
        if k>=0:times.append(dt)
    if p.copies!=start:raise RuntimeError('unexpected readback')
    ordered=sorted(times)
    return dict(p50=ordered[len(times)//2],p95=ordered[math.ceil(.95*len(times))-1],
                p99=ordered[math.ceil(.99*len(times))-1],worst=max(times),
                samples=cycles,warm=warm,control_B=64,readbacks=0,raw=times)
def fingerprint(p):
    buf=(C.c_float*(640*480*4))()
    out=[]
    for k in [0,19,37,83,118,155,204]:
        p.render(track(k),dst=buf)
        out.append(sha256(buf))
    return out
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--aa',action='store_true')
    a.add_argument('--check',action='store_true')
    a.add_argument('--frames',type=int,default=666)
    args=a.parse_args()
    root=Path(__file__).resolve().parent
    tic=time.perf_counter()
    with load(root,args.aa) as p:
        ready=(time.perf_counter()-tic)*1000
        row=timing(p,args.frames)
        row.pop('raw')
        row.update(upload=p.meta['upload'],device_alloc=p.sizes[:3],ready_ms=ready)
        if args.check:
            row['diagnostic']=fingerprint(p)
            expected=json.loads((root/'manifest.json').read_text())['checks'][str(int(args.aa))]
            if row['diagnostic']!=expected:raise ValueError('fingerprint mismatch')
        print(json.dumps(row))
if __name__=='__main__':main()

"""Standalone player, standard Python only. Pose solving and frame transport."""
import ctypes as C,math,sys,time,json,hashlib
from pathlib import Path
from motion import KEYS,motion

MODES=['physical','exp','diffuse','local','scratch','full','anchor','wrap','eye','auto']

def read(p):return json.loads(p.read_text('utf8'))

class Face:
    def __init__(self,path,bin):
        self.meta=m=read(path/'meta.json')
        scene=(path/'face.bin').read_bytes()
        import hashlib
        assert hashlib.sha256(scene).hexdigest()==m['hash']
        vs,fs=[(bin/(key+'.spv')).read_bytes() for key in ('vert','frag')]
        lib=self.lib=C.CDLL(str(bin/'face.dll'))
        Z,I,P=C.c_uint64,C.c_uint32,C.c_void_p
        lib.start_vk.argtypes=[I,I,P,P,Z,Z,P,Z,P,Z,P]
        lib.frame_vk.argtypes=[P,I,I,I,P]
        lib.batch_ns.argtypes=[P,I]
        lib.error_text.restype=C.c_char_p
        lib.shutdown_vk.restype=None
        sizes=(Z*5)()
        if lib.start_vk(1920,1080,bytes.fromhex(m['uuid']),scene,len(scene),len(scene)-m['index_size'],
                        vs,len(vs),fs,len(fs),sizes):
            raise RuntimeError(lib.error_text())
        self.sizes=list(sizes)
        self.count=self.copies=0


        lib.submit_time.restype=C.c_double
        self.rules=[0]*7

    def __enter__(self):return self
    def __exit__(self,*err):self.lib.shutdown_vk()

    def controls(self,pose,mode):
        j,k,t,yaw,phi,gain=pose
        s,e=KEYS.index(j),KEYS.index(k)
        assert 0<=t<=1
        u=math.radians(yaw)
        l=math.radians(phi)
        jaw=(1-t)*(s==1)+t*(e==1)
        look=(1-t)*((s==4)-(s==3))+t*((e==4)-(e==3))
        m=self.meta
        # P05A packed interpolation of the old optical beta, independent of mesh key IDs.
        b=m['transfer']
        beta=b['betas']
        path=b['routes']['12_13']
        h=next(i for i in range(1,len(path)) if path[i][0]>=jaw)
        lo,a=path[h-1];hi,c=path[h];w=(jaw-lo)/(hi-lo)
        B=(1-w)*beta[a]+w*beta[c]
        mid=b['curves']['12_13'][h-1]
        if mid>=0:B=max(0,min(1,B+4*w*(1-w)*(beta[mid]-.5*(beta[a]+beta[c]))))
        pc=(C.c_float*24)(m['N'],t,gain,mode,math.cos(u),math.sin(u),math.cos(l),math.sin(l),
            (phi%360)*256/360,phi,B,b['N'],m['offset'],s,e,look,*self.rules)
        opened=(s in (1,2) and t<1) or (e in (1,2) and t>0)
        first=m['closed'] if opened else 0
        return pc,first,m['index_size']//4-first if opened else m['closed']

    def draw(self,controls,pixels=None):
        pc,first,count=controls
        if self.lib.frame_vk(pc,96,first,count,None if pixels is None else pixels.ctypes.data):
            raise RuntimeError(self.lib.error_text())
        self.count+=1
        self.copies+=pixels is not None

def load(folder):
    manifest=read(folder/'program.json')
    for file,sha in manifest['files'].items():
        with (folder/file).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError(file)
    face=Face(folder,folder)
    face.rules=manifest['rules']
    return face

if __name__=='__main__':
    with load(Path(sys.argv[1])) as p:
        for j in range(3600):
            p.draw(p.controls(motion(13-13*math.cos(j*math.pi/180)),9))
            if '--memory' in sys.argv:time.sleep(.003)
        print(p.count,p.copies)

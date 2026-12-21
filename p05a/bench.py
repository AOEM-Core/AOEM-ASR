"""Resident 1080p offscreen timing. Validation images are exported after timing."""
import sys,time,ctypes as C,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit import *
from player import Player,params
from evaluate import write_exr

MODES=['physical','exp','diffuse','local','scratch','full']


class Face(Player):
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

    def render(self,t,mode,pixels=None):
        yaw=math.radians(10-19*t)
        angle=-19*math.cos(4.5*t)
        gain=.94+.19*math.cos(5*t)
        m=self.meta['transfer']
        old,_=params(m,12,13,t,math.degrees(yaw),angle,gain)
        push=(C.c_float*16)(self.meta['N'],8*t,gain,mode,
                            math.cos(yaw),math.sin(yaw),old[10],old[11],old[15],angle,old[12],m["N"])
        first=self.meta['closed'] if t>0 else 0
        count=self.meta['index_size']//4-first if t>0 else self.meta['closed']
        if self.lib.frame_vk(push,64,first,count,None if pixels is None else pixels.ctypes.data):
            raise RuntimeError(self.lib.error_text())
        self.count+=1
        self.copies+=pixels is not None


def stats(a):
    return [float(q) for q in np.percentile(a,[50,95])]


def timed(player):
    N=240
    wall=[]
    modes=[*range(len(MODES)),*reversed(range(len(MODES)))]
    for mode in modes:
        batch=[]
        for j in range(-24,N):
            start=time.perf_counter_ns()
            player.render((1-math.cos(j*math.tau/N))*.5,mode)
            batch.append((time.perf_counter_ns()-start)*1.e-6)
        wall.append(batch[24:])
    gpu=np.zeros(player.count)
    assert player.lib.batch_ns(gpu.ctypes.data,len(gpu))==0 and player.copies==0
    gpu=gpu.reshape(len(modes),-1)[:,24:]*1.e-6
    assert (gpu>0).all()
    out={}
    for i,k in enumerate(MODES):
        mask=np.array(modes)==i
        out[k]=dict(cpu=stats(np.array(wall)[mask]),gpu=stats(gpu[mask]))
        print(k,out[k],flush=True)
    return out


def inspect(player,src,out):
    pixels=np.empty((1080,1920,4),'f')
    prev={}
    rows=[]
    for i in range(9):
        tag=f'b{i}'
        ref,_=layers(src/(tag+'.exr'))
        target=ref['Combined'][:,:,:3]
        index=ref['Object Index.X']
        mask=(index>0)
        inside=mask.copy()
        inside[1:-1,1:-1]=np.logical_and.reduce([mask[y:y+1078,x:x+1918] for x in range(3) for y in range(3)])
        skin=index==1
        z=ref['Position.Z']*1000
        x=abs(ref['Position.X']*1000-.5)
        regions=dict(face=mask,skin=skin,forehead=skin&(z>853)&(x<48),nose=skin&(z>756)&(z<785)&(x<14),
                     upper=skin&(z>=776)&(z<800)&(x>20)&(x<48),lower=skin&(z>745)&(z<776)&(x>20)&(x<48),
                     chin=skin&(z<726)&(z>705)&(x<22),mouth=mask&(x<22)&(z>726)&(z<756))
        entry={}
        for mode,k in enumerate(MODES):
            player.render(i/8,mode,pixels)
            assert np.isfinite(pixels).all()
            hit=pixels[:,:,3]>.5
            rgb=pixels[:,:,:3]
            # Background for display only. Uncovered face pixels are scored as black.
            e=rgb-target
            pixel=np.abs(e).mean(2)
            entry[k]={label:float(pixel[m].mean()) for label,m in regions.items()}
            entry[k]['interior_missing']=int((inside&~hit).sum())
            entry[k]['missing']=int((mask&~hit).sum())
            entry[k]['iou']=float((mask&hit).sum()/(mask|hit).sum())
            if i:
                old,seen=prev[k]
                entry[k]['td']=float(abs((e-old)[mask&seen]).mean())
            prev[k]=(e,mask)
            write_exr(out/(k+'_'+tag+'.exr'),np.where(hit[:,:,None],rgb,[.50,.51,.61]))
        print(tag,mask.sum(),entry['local'],flush=True)
        rows.append(entry)
    return rows


def main(src,path,bin,out):
    tic=time.perf_counter()
    with Face(path,bin) as player:
        elapsed=(time.perf_counter()-tic)*1000
        print('init',elapsed,player.sizes,flush=True)
        perf=timed(player)
        rows=inspect(player,src,out)
        store(out/'scores.json',dict(init_ms=elapsed,allocations=player.sizes,timing=perf,frames=rows))


if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    if sys.argv[1]=='memory':
        with Face(x/sys.argv[2],x/sys.argv[3]) as player:
            for j in range(3600):
                player.render((1-math.cos(j*math.tau/240))*.5,5)
                time.sleep(.003)
    else:
        main(p3/sys.argv[1],x/sys.argv[2],x/sys.argv[3],checked_dir(p3/sys.argv[4]))

"""ASR2 trusted offline bundle writer. All offsets in bytes unless marked."""
import json, struct, shutil, sys, math
from pathlib import Path
def write(desc,scene,skip,vertex,fragment,out):
    poses=desc['poses']; routes=desc['routes']; refs=desc['views']; clips=desc['clips']
    n=len(poses)
    assert 0<n<=4096 and len(routes)==n*n and 0<=desc['initial']<n
    size=scene.stat().st_size-skip
    idx=desc['indexBytes']
    assert idx%16==0 and 0<idx<size and (size-idx)%4==0
    v,f=vertex.read_bytes(),fragment.read_bytes()
    assert all(s[:4]==b'\x03\x02#\x07' and len(s)%4==0 for s in [v,f])
    with out.open('xb') as dest:
        def put(fmt,*args):dest.write(struct.pack('<'+fmt,*args))
        put('4sI16sQQ7I4f',b'ASR2',desc.get('version',1),bytes.fromhex(desc['device']),size,idx,len(v),len(f),n,desc['initial'],len(refs),len(clips),desc['transitionMs'],*desc['clear'])
        for p in poses:
            label=p['name'].encode('utf-16le')
            assert 0<len(label)<=1024
            put('III',len(label)//2,p['key'],int(p['cycle']))
            dest.write(label)
        for r in routes:
            args=r['bindings']
            assert len(args)==16 and r['first']+r['count']<=(size-idx)//4
            assert args[12]+args[13]<=(size-idx)//4 and args[11]<=args[13]
            assert args[10]*16+1920*1080*16<=idx
            put('19I',r['first'],r['count'],int(r['snap']),*args)
        for r in refs:
            assert 0<=r['pose']<n and r['offset']*16+1920*1080*4<=idx
            put('II3f',r['pose'],r['offset'],r['yaw'],r['light'],r['elevation'])
        for c in clips:
            frames=c['frames']
            assert len(frames)>1 and frames[0][0]==0 and frames[-1][1]==frames[0][1]
            assert all(0<=i<n and math.isfinite(t) for t,i in frames)
            assert all(x[0]<y[0] for x,y in zip(frames,frames[1:]))
            put('III',c['key'],len(frames),int(c.get('wave',False)))
            for t,i in frames:put('dI',t,i)
        dest.write(v);dest.write(f)
        with scene.open('rb') as stream:
            stream.seek(skip);shutil.copyfileobj(stream,dest)
if __name__=='__main__':
    p=Path(sys.argv[1])
    write(json.loads(p.read_text(encoding='utf-8-sig')),p.parent/'scene.bin',0,p.parent/'vert.spv',p.parent/'frag.spv',Path(sys.argv[2]))

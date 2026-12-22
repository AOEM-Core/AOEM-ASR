"""Build pose-dependent spatial queries from a mesh stream and a topology selector.
The legacy header reader is isolated below. All bounds are in object space.
"""
import numpy as np
from pathlib import Path
import json,re

def tree(stream,poses,triangles,selector):
    faces,inv=np.unique(np.concatenate(triangles),axis=0,return_inverse=True)
    if not len(faces) or len(triangles)>32:raise ValueError('empty domain or >32 topology streams')
    bits=np.zeros(len(faces),'u4')
    np.bitwise_or.at(bits,inv.ravel(),np.repeat(np.left_shift(np.uint32(1),np.arange(len(triangles),dtype='u4')),list(map(len,triangles))))
    if faces.max()>=len(poses[0]):raise ValueError('triangle index')
    idx=np.arange(len(faces))
    pts=poses[0][faces].mean(1)
    lookup=np.left_shift(np.uint32(1),np.asarray(selector,dtype='u4')).ravel()
    if selector.shape!=(len(poses),len(poses)) or selector.max()>=len(triangles):raise ValueError('selector')
    base=stream.tell()//16
    stream.put(np.pad(lookup,(0,(-lookup.size)%4)).astype('<u4'))
    start=stream.tell()//16
    depth=max(0,int(np.ceil(np.log2(len(idx)/15))))
    groups=[(0,len(idx))]
    for _ in range(depth):
        for l,r in groups:
            block=idx[l:r]
            points=pts[block]
            axis=np.ptp(points,axis=0).argmax()
            block[:]=block[np.argpartition(points[:,axis],(len(block)+1)//2)]
        groups=[p for l,r in groups for p in ((l,(l+r+1)//2),((l+r+1)//2,r))]
    num=len(groups)
    leaf=np.array(groups)
    order=[]
    def preorder(i):
        j=len(order);order.append(None)
        if i<num-1:
            preorder(2*i+1);preorder(2*i+2)
            l=r=0
        else:l,r=groups[i-num+1]
        order[j]=[i,len(order),l,r]
    preorder(0)
    order=np.array(order,'u4')
    faces=faces[idx]
    stream.put(np.column_stack([faces,bits[idx]]).astype('<u4'))
    if len(faces)>=2**28:raise ValueError('leaf index overflow')
    for vertices in poses:
        if not np.isfinite(vertices).all():raise ValueError('nonfinite mesh')
        bounds=np.empty((len(order),2,4),'<f4')
        for k,op in enumerate((np.minimum,np.maximum)):
            out=bounds[:,k,:3]
            out[num-1:]=op.reduceat(op.reduce(vertices[faces],1),leaf[:,0],axis=0)
            for level in reversed(range(depth)):
                l=2**level-1
                out[l:2*l+1]=op(out[2*l+1:4*l+3:2],out[2*l+2:4*l+3:2])
        pad=np.max(np.abs(vertices))*np.finfo('f').eps*4
        bounds[:,0,:3]-=pad;bounds[:,1,:3]+=pad
        b=bounds[order[:,0]]
        b.view('<u4')[:,0,3]=order[:,1]
        b.view('<u4')[:,1,3]=order[:,2]*16+(order[:,3]-order[:,2])
        stream.put(b)
    return dict(lookup=base,table=start,nodes=len(order),faces=len(faces),poses=len(poses),topologies=len(triangles))

def bind(s,symbol,t):
    a=s.index('float '+symbol+'(')
    b=s.index('\n}',a)
    body=s[a:b]
    i=body.index('uint activeBit=')
    j=body.index('vec3 inv=',i)
    n=t['poses'];tab=t['table'];nodes=t['nodes'];fs=t['faces']
    body=body[:i]+f'''uint pairIndex=a*{n}u+b;
 uint activeBit=floatBitsToUint(data[{t["lookup"]}u+pairIndex/4u][pairIndex%4u]);
 uint rootA={tab+fs}u+{2*nodes}u*a;
 uint rootB={tab+fs}u+{2*nodes}u*b;
 '''+body[j:]
    body=re.sub(r'i<\d+u;',f'i<{nodes}u;',body)
    body=re.sub(r'data\[\d+u\+\(enc',f'data[{tab}u+(enc',body)
    return s[:a]+body.replace('uint(lo.w)','floatBitsToUint(lo.w)').replace('uint(hi.w)','floatBitsToUint(hi.w)')+s[b:]

def compile_domains(stream, poses, selector, domains, shader, report):
    """Geometry ABI. Inputs are object-space positions, topology IDs and index triples."""
    if stream.tell()%16:raise ValueError('storage must be aligned to vec4')
    if not len(poses) or not len(poses[0]):raise ValueError('empty poses')
    for p in poses:
        if p.shape!=(len(poses[0]),3) or p.dtype!=np.dtype('<f4'):raise ValueError('positions must be float32[V,3]')
    if selector.dtype.kind not in 'iu' or selector.min()<0 or selector.shape!=(len(poses),len(poses)):
        raise ValueError('invalid transition matrix')
    for symbol,indices in domains.items():
        if not re.fullmatch(r'[A-Za-z_]\w*',symbol):raise ValueError('query name')
        for f in indices:
            if f.dtype!=np.dtype('<u4') or f.ndim!=2 or f.shape[1]!=3:raise ValueError('expected uint32[T,3] triangles')
        t=tree(stream,poses,indices,selector)
        report[symbol]=t
        if shader is not None:shader=bind(shader,symbol,t)
    return shader

class OffsetStream:
    # ASR1 has a file header outside the GPU address range.
    def __init__(self,stream,origin):
        self.file=stream;self.origin=origin
    def tell(self):return self.file.tell()-self.origin
    def put(self,values):self.file.write(memoryview(np.ascontiguousarray(values)).cast('B'))

def portable(desc,dest):
    """Standalone geometry compiler. Never deserialize Python objects."""
    spec=json.loads(desc.read_text(encoding='utf-8-sig'))
    root=desc.resolve().parent
    def array(name):
        path=(root/name).resolve()
        if not path.is_relative_to(root):raise ValueError('resource outside asset folder')
        return np.load(path,mmap_mode='r',allow_pickle=False)
    poses=array(spec['positions'])
    selector=array(spec['selector'])
    domains={k:[array(n) for n in v] for k,v in spec['domains'].items()}
    if not domains:raise ValueError('missing queries')
    dest.mkdir()
    report={}
    with (dest/'geometry.bin').open('xb') as file:
        stream=OffsetStream(file,0)
        # Homogeneous position records use the existing pointAt stride.
        for p in poses:stream.put(np.pad(p,((0,0),(0,1))))
        compile_domains(stream,poses,selector,domains,None,report)
        if stream.tell()//16>=2**32:raise ValueError('32-bit GPU address overflow')
    (dest/'geometry.json').write_text(json.dumps(dict(version=1,positionStride=len(poses[0]),domains=report),indent=2))

def legacy(root,dest,layout,shader,report):
    path=root/layout['asset']
    buf=np.memmap(path,'<u4','r')
    h=list(map(int,buf[:64]))
    if h[62]!=path.stat().st_size or h[0]!=0x31525341:raise ValueError('legacy header')
    n=h[1]; count=layout['poseCount']
    def block(slot):
        ptr=64+4*h[slot]
        return buf[ptr:ptr+4*n].view('<f4').reshape(n,4)
    poses=[block(20+i)[:,:3] for i in range(count)]
    regions=block(17)[:,3].astype(int)
    if 'traceIris' in layout['queries']:
        iris=np.flatnonzero(np.isin(regions,layout['queries']['traceIris']))
        if not len(iris) or iris[-1]-iris[0]+1!=len(iris):raise ValueError('legacy iris mask ordering')
        shell=64+4*h[63]
        first,size=buf[shell:shell+2].view('<f4')
        if first!=iris[0] or size!=len(iris):raise ValueError('legacy shell layout')
        shader=re.sub(r'const int W=.*?;\s*const ivec4 lids=.*?;',f'const int startEye={iris[0]};',shader)
        begin=shader.index('float traceLid(')
        query=shader[begin:shader.index('\n}',begin)+2].replace('traceLid','traceIris')
        shader=shader[:shader.index('float quad(')]+query+"""
vec2 irisHit(int id,vec3 p,vec3 d,vec2 fallback){
 vec3 n;
 float limit=uintBitsToFloat(0x7f7fffffu);
 float t=traceIris(p,d,limit,0xffffffffu,n);
 return t<limit?(p+t*d-pos(id)).xz:fallback;
}
"""+shader[begin:]
    i=64+4*h[61];tri=[]
    for size in h[4:8]:
        tri.append(buf[i:i+size].reshape(-1,3));i+=size
    flags=(h[14]>>np.arange(count))&1
    selector=flags[:,None]|flags[None,:]
    for pose,index in layout['overrides'].items():selector[:,int(pose)]=index
    with (dest/path.name).open('xb') as stream:
        # Replace the previous acceleration section, preserve all other buffers.
        prefix=layout['accelerationStart']
        if not 0<prefix<=h[61]:raise ValueError('acceleration boundary')
        stream.write(buf[:64+4*prefix])
        domains={}
        for symbol,domain in layout['queries'].items():
            mask=np.isin(regions,domain)
            domains[symbol]=[f[mask[f].all(1)] for f in tri]
        shader=compile_domains(OffsetStream(stream,256),poses,selector,domains,shader,report)
        tail=64+4*h[61]
        h[61]=stream.tell()//16-16
        stream.write(buf[tail:])
        h[62]=stream.tell()
        stream.seek(0);stream.write(np.array(h,'<u4').tobytes())
    return shader

if __name__=='__main__':
    import sys
    portable(Path(sys.argv[1]),Path(sys.argv[2]))

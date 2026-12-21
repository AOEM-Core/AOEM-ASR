"""Pack sealed AOEM lighting, editable-source evaluations and optional comparison plates."""
import numpy as np,os,json,hashlib,sys,struct
from pathlib import Path
from PIL import Image
cache=Path(os.environ['ASR_CACHE'])
root=Path(sys.argv[1])
dest=Path(sys.argv[2])
mesh=root/'mesh1'
life=root/'life1'
refs=root/'ref1'
src=cache/'EyeSeal03'
m=json.loads((src/'meta.json').read_text())
for folder in (mesh,life,refs):assert (folder/'done').read_text()==m['source']
objects=json.loads((cache.parent/'EyeTrain01/objects.json').read_text(encoding='utf8'))
buf=(src/'face.bin').read_bytes()
assert hashlib.sha256(buf).hexdigest()==m['hash']
n=m['N']
data=np.frombuffer(buf[:-m['index_size']],'<f4').reshape(-1,4)
tri=np.frombuffer(buf[-m['index_size']:],'<u4').reshape(-1,3)
base=np.load(mesh/'12.npz')
life20=np.load(life/'20.npz')
wardrobe=[k for k in base if k.startswith(('V006','V008'))]
curves=[k for k in base if not k.startswith('#') and base[k].shape[1]==4]
lashes=[k for k in curves if '眉' in k or '睫' in k]
hair=[k for k in curves if k not in lashes]
ids=np.zeros(n,'f')
special=[]
for start,num,k,group in objects:
    ids[start:start+num]=group
    if k in life20 and len(life20[k])>num:special.append((start,num,k))
assert len(special)==2
garments=[]
more=n
for k in wardrobe:
    faces=base['#'+k]
    index=np.arange(faces.size).reshape(-1,3) if k.startswith('V006') else faces
    garments.append(index+more)
    more+=index.max().item()+1
assert more>n
M=more+sum(len(life20[k]) for _,_,k in special)
ids=np.r_[ids,np.full(more-n,9),np.full(M-more,6)]
colors=np.empty((M,4),'f')
colors[:n,:3]=data[1028:1028+4*n:4,:3]
colors[n:more,:3]=[.51,.54,.61]
colors[more:,:3]=[.505,.302,.26]
colors[:,3]=ids
def lid_color(start,num,k):
    # First strip follows the wet margin. Other loops meet the surrounding face.
    if '上睑' in k or '下睑' in k:
        v=np.minimum(1.,(np.arange(num)//113)/36.)
        upper='上睑' in k
        x=np.abs((np.arange(num)%113)/56.-1.)
        margin=(np.exp(-v*(8 if upper else 12))*(.94 if upper else .56))[:,None]
        outer=np.array([.604,.363,.307]) if '上睑' in k else np.array([.637,.349,.292])
        skin=outer*(1.+.07*np.exp(-((v-.42)/.29)**2)-.145*x**3)[:,None]
        colors[start:start+num,:3]=skin*(1-margin)+np.array([.188,.065,.046])*margin
    else:
        colors[start:start+num,:3]=[.42,.192,.148]
for start,num,k,group in objects:
    if group==6:lid_color(start,num,k)
idx=more
for _,_,k in special:
    lid_color(idx,len(life20[k]),k)
    idx+=len(life20[k])
alb=np.load(root/'cloth2/pigment.npy')
face=base[next(k for k in base if k.startswith('V005'))]
assert len(face)==len(alb)
ear=np.clip((np.abs(face[:,0])-54)/12,0,1)*np.clip((face[:,1]+48)/22,0,1)
pigment=np.clip(alb,[.39,.21,.17],[.93,.75,.68])**2.25
colors[:len(face),:3]+=ear[:,None]*(pigment-colors[:len(face),:3])
start=n
assert (root/'cloth2/done').read_text()==m['source']
for name in wardrobe:
    uv=np.load(root/'cloth2'/(name[:4]+'.npy'))
    if name.startswith('V006'):uv=np.load(root/'cloth2/corner.npy')
    end=start+len(uv)
    colors[start:end,:3]=uv
    if name.startswith('V008'):colors[start:end,3]=10
    start=end
cloth=np.load(root/'cloth2/cloth.npy')
assert cloth.shape==(2048,2048,4)
def hair_cover():
    # Root-space strand density in millimetres. Only the vertex samples survive packing.
    origin=np.array([-144.,-144.,624.])
    scale=3.
    grid=np.zeros((100,100,116),'f')
    for name in hair:
        p=base[name]
        cell=np.rint((p[:,:3]-origin)/scale).astype(int)
        np.add.at(grid,tuple(cell.T),p[:,3])
    for axis in range(3):
        grid=np.apply_along_axis(lambda a:np.convolve(a,np.exp(-.5*(np.arange(-14,15)/4.)**2),'same'),axis,grid)
    p=np.clip((face[:,:3]-origin)/scale,0,np.array(grid.shape)-2.)
    i=p.astype(int)
    frac=p-i
    value=np.zeros(len(p))
    for shift in np.ndindex(2,2,2):
        value+=grid[tuple((i+shift).T)]*np.prod(np.where(shift,frac,1.-frac),axis=1)
    print('density quantiles',np.percentile(value,[0,10,25,50,90,100]))
    return value
density=hair_cover()
colors[:len(face),3]+=.8*density/(density+250.)
def packed(arr):
    p=arr[:,:3]
    v=np.rint((np.clip(arr[:,3:],-1,1)+1)*511).astype('I')
    return np.column_stack([p,(v[:,0]|v[:,1]<<10|v[:,2]<<20).view('f')])
def ribbon(keys,stride,first):
    optical=[];allidx=[];sign=[];links=[];at=0
    for k in keys:
        sizes=base['#'+k]
        end=sizes.cumsum()-1
        start=end-sizes+1
        pick=np.arange(len(base[k]))
        keep=((pick-np.repeat(start,sizes))%stride)==0
        keep[end]=True
        chosen=pick[keep]
        if keys is hair:
            # Store root-relative arc phase and coherent lock variation once across all poses.
            u=(chosen-np.repeat(start,sizes)[keep])/np.maximum(1,np.repeat(sizes,sizes)[keep]-1)
            root=base[k][start,:3]
            phase=root@np.array([.43,.29,-.18])
            bundle=.54+.27*np.sin(phase)+.18*np.sin(2.39*phase)
            optical.append(np.column_stack([u,np.repeat(bundle,sizes)[keep],
                np.full(len(u),hair.index(k)/255),np.repeat((np.arange(len(sizes))*.618034)%1,sizes)[keep]]))
        allidx.append((k,chosen))
        left=chosen!=np.repeat(start,sizes)[keep]
        right=chosen!=np.repeat(end,sizes)[keep]
        flags=(left.astype(int)+2*right.astype(int))
        sign.append(flags+4*(2 if '眉' in k else 1 if '睫' in k else 0))
        links.append(at+np.where(right)[0])
        at+=len(chosen)
    edges=np.concatenate(links)*2+first
    indices=(edges[:,None]+np.array([0,1,2,2,1,3])).astype('<u4').ravel()
    def points(db):
        a=np.concatenate([db[k][idx] for k,idx in allidx])
        a[:,3]=np.concatenate(sign)+np.clip(a[:,3],.0003,.4)
        return a
    if optical:points.meta=np.rint(255*np.vstack(optical)).astype("uint8")
    return at,indices,points
L,lidx,lp=ribbon(lashes,1,M)
H,hidx,hp=ribbon(hair,2,M+2*L)
tris=[]
for openM in [False,True]:
    f=tri[m['closed']//3:] if openM else tri[:m['closed']//3]
    tris.append(np.concatenate([f,*garments]).astype('<u4').ravel())
for i in (20,22):
    db=np.load(life/f'{i}.npz')
    f=tris[int(i==22)].reshape(-1,3)
    idx=more
    for start,num,k in special:
        f=f[~((f[:,0]>=start)&(f[:,0]<start+num))]
        f=np.vstack([f,db['#'+k]+idx])
        idx+=len(db[k])
    tris.append(f.astype('<u4').ravel())
print('layout',M,L,H,[len(t) for t in tris],flush=True)
header=np.zeros(64,'<u4')
header[:4]=[0x31525341,M,L,H]
header[4:8]=[len(t) for t in tris]
header[8:10]=[len(lidx),len(hidx)]
header[10:14]=np.frombuffer(bytes.fromhex(m['uuid']),'<u4')
header[14]=sum(1<<i for i in range(24) if any('内唇' in name for name in np.load((mesh if i<18 else life)/f'{i}.npz').files))
with dest.open('xb') as file:
    file.write(header.tobytes())
    def write(index,a):
        assert file.tell()%16==0
        header[index]=(file.tell()-256)//16
        file.write(a.tobytes())
    write(16,data[:1028])
    write(17,colors)
    write(18,data[m['offset']+5*n:])
    write(19,np.pad(np.load(root.parent/'rough.npy')[:,None],((0,1),(0,0))).reshape(-1,4))
    iris=[(a,b,k) for a,b,k,group in objects if group==8]
    first=iris[0][0]
    count=sum(b for a,b,k in iris)
    assert len(iris)==2 and iris[1][0]==first+iris[0][1]
    for a,b,k in iris:
        assert np.array_equal(base['#'+k],base['#'+k.replace('虹膜','角膜')])
    shells=[]
    for i in range(27):
        db=np.load((mesh if i<18 else life)/(str(i)+'.npz')) if i<24 else np.load(mesh/f'blink{i-23}.npz')
        shell=np.vstack([db[k.replace('虹膜','角膜')] for _,_,k in iris])
        assert shell.shape==(count,6) and np.isfinite(shell).all()
        shells.append(packed(shell))
        shape=np.zeros((M,6),'f')
        j=more
        for a,b,k,group in objects:
            if k not in db:
                assert group==7
                continue
            v=db[k]
            shape[a:a+b]=v[:b]
            if len(v)>b:
                shape[j:j+len(v)]=v
                j+=len(v)
        shape[n:more]=np.vstack([db[k][base['#'+k].ravel()] if k.startswith('V006') else db[k] for k in wardrobe])
        write(20+i,np.vstack((packed(shape),lp(db))))
    for j,i in enumerate([12,18,19,20,21,22,23]):
        write(47+j,hp(base if i==12 else np.load(life/f'{i}.npz')))
    lut=np.array(Image.open(refs/'lut.png').convert('RGB'))[::-1].reshape(-1,3)/255
    write(54,np.column_stack([np.where(lut<=.04045,lut/12.92,((lut+.055)/1.055)**2.4),np.ones(len(lut))]).astype('f'))
    for i in range(5):
        write(55+i,np.asarray(Image.open(refs/f'{i}.png').convert('RGBA')))
    write(15,np.rint(np.clip(cloth,0,1)*255).astype('uint8'))
    write(63,np.array([first,count,27,H],dtype='<f4'))
    file.write(np.vstack(shells).tobytes())
    file.write(np.pad(hp.meta,((0,(-H)%4),(0,0))).tobytes())
    write(60,np.zeros((1080,1920,4),'f'))
    write(61,np.concatenate([*tris,lidx,hidx]))
    header[62]=file.tell()
    file.seek(0)
    file.write(header.tobytes())
print('bytes',header[62])

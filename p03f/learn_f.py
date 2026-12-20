from common_f import *
from structure import basis,path
def samples(pl,ts,motion):
    pix=np.empty((480,640,4),'<f4')
    rows=[];seq=[];last=None
    for pose,y,ok,u,v,d in ts:
        pl.render(pose,mode=2,dst=pix.ctypes.data)
        face=pix[:,:,0]==1
        pl.render(pose,mode=3,dst=pix.ctypes.data)
        w=np.zeros(len(d));pred=np.zeros_like(y)
        for i,j in [(0,0),(1,0),(0,1),(1,1)]:
            a=(np.floor(u).astype(int)+i).clip(0,639)
            b=(np.floor(v).astype(int)+j).clip(0,479)
            z=(1-abs(a-u)).clip(0)*(1-abs(b-v)).clip(0)*face[b,a]*(abs(120-pix[b,a,3]-d)<.55)
            pred+=z[:,None]*pix[b,a,:3];w+=z
        pred/=np.maximum(1.e-9,w[:,None])
        mask=ok&(w>.15)
        assert mask.sum()>50 and np.isfinite(pred).all()

        yield pred.mean(1),y.mean(1),mask,pose

def build():
    ts=frames(p3/'Light03',[f'flow{k:02}' for k in range(12)])
    with player('exp') as pl:
        rows=list(samples(pl,ts,False))
    feat={'height':'clamp(p.z/12.,-1.,1.)','width':'min(1.,abs(p.x)/20.)',
          'yaw':'V.x','gain':'(gain-1.)','sun':'rot.z','cross':'rot.w',
          'stretch':'clamp((p.y+5.)/10.,-1.,1.)','intensity':'min(2.,dot(curr,vec3(20.833333)))'}
    X=[];Y=[];weight=[]
    for (pred,y,m,pose),(_,_,_,u,v,d) in zip(rows,ts):
        ray=camera(pose[3])
        px,py=(u-319.5)/8,(239.5-v)/8
        angle=np.deg2rad(pose[4])
        values=[np.clip(py/12,-1,1),np.minimum(1,abs(-ray[1]*px+ray[0]*d)/20),
          ray[0],pose[5]-1,np.cos(angle),np.sin(angle),np.clip((ray[0]*px+ray[1]*d+5)/10,-1,1),np.minimum(2,pred/.016)]
        terms=basis({k:np.broadcast_to(q,pred.shape)[m] for k,q in zip(feat,values)})
        X.append(np.stack(list(terms.values()),1)*pred[m,None])
        Y.append((y-pred)[m])
        weight.append(1+4*np.exp(-((y[m]-.016)/.004)**2))
    matrix=np.vstack(X)
    for count,coef in enumerate(path(matrix,np.concatenate(Y),np.concatenate(weight),8),1):
        if count not in [1,4,8]:continue
        program=[(list(terms)[i],v) for i,v in coef.items()]
        expr=' + '.join('('+str(v)+')'+''.join('*('+feat[k]+')' for k in keys) for keys,v in program)
        dest=F/('field'+str(count))
        dest.mkdir()
        for k in ['wet','views']:shutil.copyfile(F/'exp'/k,dest/k)
        src=(F/'exp/vert.vert').read_text()
        tag='    vec3 baseLight='
        assert src.count(tag)==1
        code=src.replace(tag,'    curr*=clamp(1. + '+expr+',.45,1.55);\n'+tag)
        h=compile_shader(code,dest/'vert.vert')
        params=read(F/'exp/params.json')
        params.update(spv=h,modulation=program,features=feat)
        store(dest/'params.json',params)
        print(count,program)
if __name__=='__main__':build()

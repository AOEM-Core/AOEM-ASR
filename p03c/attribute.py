"""Ordered ablation on the original 36 frames. Identical ROI for each comparison."""
from common import *
def run():
    old=read(p3/'Test02/scores.json')
    evidence={}
    m=mesh()
    lut=np.load(x/'Base01/table.npy')
    rows=[]
    with Draw(p3/'VK02',old['graphics']['device_uuid'],m,lut,evidence) as gpu:
        assert evidence['build_sha256']==old['graphics']['build_sha256']
        for row in old['rows']:
            pc,span,skin=m.params(*(row[k] for k in ('i','j','t','yaw','phi','gain')))
            def draw(mode,c=pc,area=span):
                return gpu.frame(c,area,True,mode)
            ref=pc.copy();ref[2]=1
            oldpix=draw(1,pc,skin);new=draw(0);diag=draw(2)
            # Mode 5 zeros oral pixels by design. Combine the same z-tested interior from beauty.
            A,_=layers(p3/'Unseen03'/(row['name']+'.exr'))
            true=A['Object Index.X'].astype(int)
            X,Y,Z=[A['Position.'+k]*1000 for k in 'XYZ']
            patch=(abs(X-.5)<26)&(abs(Z-746)<19)&(Y<-65)
            liner=(true==7)|((true==6)&(abs(X-.5)<26)&(abs(Z-746)<20)&(Y<-52))
            inner=diag[:,:,0]>1.5
            mask=((true==1)&patch)|((true>=2)&(true<=5))|liner|inner
            values=[]
            # bit 0 oral, bit 1 key strength, bit 2 view change
            for flags in range(8):
                p=pc if flags&2 else ref
                use=span if flags&1 else skin
                pix=draw(0 if flags&4 else 5,p,use)
                if flags&1 and not flags&4:pix[inner]=draw(0,p,use)[inner]
                values.append(float(abs(pix[mask,:3]-A['Combined'][mask,:3]).mean()))
            assert abs(values[0]-row['p02_roi'])<1e-6 and abs(values[7]-row['p03_roi'])<1e-6
            rows.append(values)
    means=np.mean(rows,axis=0)
    import itertools
    gain=np.zeros(3)
    for order in itertools.permutations(range(3)):
        bits=0
        for i in order:
            gain[i]+=(means[bits]-means[bits|1<<i])/6
            bits|=1<<i
    print(means,gain,gain/means[0])
    store(x/'factorial.json',dict(bits=['oral','gain','view'],mean=means.tolist(),shapley=gain.tolist(),rows=rows))
if __name__=='__main__':run()

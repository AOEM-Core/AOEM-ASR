"""Separate validation run. Never feeds a reference frame or mask to a drawing call."""
from bench import *
from factor import layers
import OpenEXR

def dilation(m,n):
    # Square neighbourhood evaluated by two separable passes, no wrap into measurement ROI.
    for axis in [0,1]:
        m=np.logical_or.reduce([np.roll(m,k,axis) for k in range(-n,n+1)])
    return m

def criteria(A,pixel,yaw):
    x,y,z=[A['Position.'+k]*1000 for k in 'XYZ']
    xy=np.deg2rad(yaw)
    depth=120-(x-.5)*np.sin(xy)+(y+87)*np.cos(xy)
    zone=(abs(x-.5)<26)&(abs(z-746)<19)&(y<-65)
    head=zone&(A['Object Index.X']==1)
    visible=pixel[:,:,3]>0
    same=visible&(abs(depth-pixel[:,:,3])<.60)
    # Includes all errors even when raster depth is wrong. Use a second depth-conditioned diagnostic.
    red,green=A['Diffuse Color'][:,:,:2].transpose(2,0,1)
    lip=head&(green<.41*red)&(abs(x-.5)<23)&(abs(z-746)<17)
    edge=head&dilation(lip,3)&dilation(~lip,3)
    # Outer quartile on each side of current colored lip footprint, plus a 2 mm margin.
    w=np.percentile(abs(x[lip]-.5),98)
    corner=head&(abs(abs(x-.5)-w)<3.5)&(abs(z-746)<6.5)
    masks=dict(skin=head,lip=lip,edge=edge,corner=corner,shared=head&same)
    # Additional screen-space silhouette test for the central opening, including false positives.
    yy,xx=np.ogrid[:480,:640]
    center=(abs(yy-240)<140)&(abs(xx-320)<184)
    ref=(A['Object Index.X']==1)&(y<-65)
    projected_y=(pixel[:,:,3]-120)*np.cos(xy)+(xx-319.5)*np.sin(xy)/8-87
    pred=visible&(projected_y<-65)
    union=(ref|pred)&center
    iou=float((ref&pred&center).sum()/max(union.sum(),1))
    return masks,dict(iou=iou,depth_match=float(same[head].mean()),
                      missed=int((head&~visible).sum()),reference=int(head.sum()))

def score(pred,truth,masks):
    diff=np.abs(pred-truth)
    out={k:float(diff[v].mean()) for k,v in masks.items()}
    assert all(np.isfinite(list(out.values())))
    out.update(p95=float(np.percentile(diff[masks['skin']],95)),negative=float((pred[masks['skin']]<0).mean()))
    return out

def write_exr(p,img):
    assert not p.exists()
    with OpenEXR.File({'compression':OpenEXR.ZIP_COMPRESSION},{'RGB':np.ascontiguousarray(img,dtype='<f4')}) as f:
        f.write(str(p))

def summarize(rows):
    groups={}
    for k in ['all','iouf_base']+sorted({r['split'] for r in rows}):
        group=[r for r in rows if (k=='all' or k==r['split'] or
               (k=='iouf_base' and r['start']>=14 and r['fraction']==0 and r['split']=='loop'))]
        if not group:continue
        g=groups[k]={'count':len(group)}
        for mode in ('asr','frozen','simple'):
            g[mode]={key:float(np.mean([r[mode][key] for r in group])) for key in group[0][mode]}
        for key in ('iou','depth_match','live_delta','geom_max_mm'):
            g[key]=float(np.mean([r[key] for r in group]))
        g['worst_geometry_mm']=max(r['geom_max_mm'] for r in group)
        g['max_live_delta']=max(r['live_delta'] for r in group)
        g['asr_better_than_simple']=sum(r['asr']['skin']<r['simple']['skin'] for r in group)
        g['worst_skin']=max(group,key=lambda r:r['asr']['skin'])['name']
    return groups

def evaluate(args):
    log={'rows':[],'live':{},'cycles':{}}
    out=args.out
    out.mkdir(exist_ok=False)
    mesh,vk,lut=open_scene(args,log)
    loop={}
    with vk,projection(args.studio,args.aoem,mesh.w,1,log['live']) as project:
        assert log['live']['prepare']['device_uuid']==log['vk']['device_uuid']
        folders=[args.run,args.run.parent/'Sub02']
        if args.locked:folders.append(args.locked)
        for folder in folders:
            plan=read(folder/'plan.json')
            jobs=plan['tasks']
            assert plan['source_sha256']==mesh.asset['source_sha256']
            assert read(folder/'complete.json')==dict(source_unchanged=True,count=len(jobs))
            assert plan['size']==[640,480] and plan['samples']==128
            meta=log['cycles'][folder.name]={'seconds':0,'bytes':0,'count':len(jobs),'max_anchor_delta':0}
            for name,i,j,t,yaw,phi,seed,split in jobs:
                row=read(folder/(name+'.json'))
                assert [row[k] for k in ('name','start','end','fraction','yaw','lighting','seed','split')]==[name,i,j,t,yaw,phi,seed,split]
                if not t:
                    meta['max_anchor_delta']=max(row['max_delta_mm'],meta['max_anchor_delta'])
                    assert row['max_delta_mm']<1e-4
                meta['seconds']+=row['seconds_with_exr']
                meta['bytes']+=row['exr_bytes']
                if split=='basis':
                    assert name in mesh.asset['basis_sha256'] and digest(folder/(name+'.exr'))==mesh.asset['basis_sha256'][name]
                    continue
                assert name not in mesh.asset['basis_sha256']
                if folder==args.locked:
                    split='novelViewLight' if not t else 'novelMotion'
                elif folder!=args.run:split='offgrid'
                pc,span,tag=mesh.control(i,j,t,yaw,phi)
                coeff,receipt=project(control(phi,pc[12])[None,:])
                asr,frozen,simple=[vk.frame(pc,span,True,k) for k in range(3)]
                live=vk.frame(pc,span,True,coeff=coeff)
                assert all(np.isfinite(p).all() for p in [asr,frozen,simple,live])
                chk=folder/(name+'_check.npy')
                if chk.exists():xyz=np.load(chk)
                elif split=='loop':xyz=np.load(folder/(name+'_vn.npy'))[:,:3]
                else:xyz=np.load(args.run/f'loop{i}_0_vn.npy')[:,:3]
                import hashlib
                assert hashlib.sha256(xyz.astype('<f4').tobytes()).hexdigest()==row['vertex_sha256']
                geom=np.linalg.norm(xyz[mesh.ids]-mesh.predict(tag),axis=1)
                path=folder/(name+'.exr')
                assert digest(path)==row['exr_sha256']
                preview=args.studio/'Review/YA-001/Private/v009/ASR'/folder.name/(name+'.png')
                assert digest(preview)==row['png_sha256']
                A,head=layers(path)
                assert int(head['cycles.ViewLayer.samples'])==128 and np.isfinite(A['Combined']).all()
                masks,other=criteria(A,asr,yaw)
                ref=A['Combined'][:,:,:3]
                record=dict(name=name,start=i,end=j,fraction=t,yaw=yaw,light=phi,split=split,folder=folder.name,
                    geom_max_mm=float(geom.max()),geom_rms_mm=float(np.sqrt(np.mean(geom**2))),
                    live_delta=float(abs(live-asr).max()),live_mae=float(abs(live-asr)[masks['skin'],:3].mean()),
                    **other)
                for label,img in [('asr',asr),('simple',simple),('frozen',frozen)]:
                    record[label]=score(img[:,:,:3],ref,masks)
                if split in ('loop','moving','offgrid'):
                    loop.setdefault(split,[]).append((asr[:,:,:3]-ref,masks['skin']))
                log['rows'].append(record)
                write_exr(out/(name+'.exr'),asr[:,:,:3])
                if len(log['rows'])%12==1: print(name,record['asr']['skin'],record['depth_match'],flush=True)
    log['summary']=summarize(log['rows'])
    for tag,subset in [('separate_conditions',[r for r in log['rows'] if r['fraction'] or r['yaw'] or r['light']]),
                       ('locked',[r for r in log['rows'] if r['split'].startswith('novel')])]:
        if subset:log['summary'][tag]=summarize(subset)['all']
    for split,frames in loop.items():
        values=[]
        for (e,s),(f,t) in zip(frames,frames[1:]+frames[:1]):
            values.append(float(np.mean(abs(e-f)[s&t])))
        log['summary'][split].update(temporal_mae=float(np.mean(values)),worst_step=max(values),
                                      worst_from=int(np.argmax(values)),steps=values)
    log['validation_readback_bytes']=4*640*480*16*len(log['rows'])
    log['after']=gpu()
    store(out/'scores.json',log)
    print(log['summary']['all'])
if __name__=='__main__':
    evaluate(arguments())

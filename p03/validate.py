"""Held-out linear measurements. All commands are submitted before opening that frame's EXR."""
import sys
from pathlib import Path
import numpy as np
from resident import startup,read,digest
from calibrate import spec,footprint
from factor import store,layers
from evaluate import write_exr

def meanerr(diff,m):
    return float(diff[m].mean()) if np.any(m) else None

def examine(A,pred,old,diag,wet,fixed,lock,uncoated,yaw):
    x,y,z=[1000*A['Position.'+k] for k in 'XYZ']
    a=np.deg2rad(yaw)
    depth=120-(x-.5)*np.sin(a)+(y+87)*np.cos(a)
    true=A['Object Index.X'].astype(int)
    # Light03 predates the separate liner ID. A fixed 3D box excludes the unrelated hair.
    true[(true==6)&(abs(x-.5)<26)&(abs(z-746)<20)&(y< -52)]=7
    guessed=np.rint(diag[:,:,0]).astype(int)
    cavity=(true>=2)&(true<=5)
    inside=(guessed>=2)&(guessed<=5)
    face=(true==1)&(abs(x-.5)<26)&(abs(z-746)<19)&(y<-65)
    lip=footprint(A)
    all_roi=face|inside|cavity|(true==7)|(guessed==7)
    hit=abs(pred[...,3]-depth)<.6
    m=lip&hit&(guessed==1)
    colors=A['Combined'][...,:3]
    gt=spec(A)
    r={}
    for label,img in [('p02',old),('p03',pred),('no_view',uncoated)]:
        error=np.mean(abs(img[...,:3]-colors),axis=2)
        for key,mask in [('roi',all_roi),('skin',face),('lip',lip),('oral',cavity),('teeth',true==2),('tongue',true==3)]:
            r[label+'_'+key]=meanerr(error,mask)
    # Separate physical glossy pass, not difference between two tone-mapped pictures.
    bright=m&(gt.mean(axis=2)>=np.percentile(gt[m].mean(axis=1),90))
    for name,img in [('gloss',wet),('fixed_view',fixed),('frozen',lock)]:
        diff=abs(img[...,:3]-gt).mean(axis=2)
        r[name]=meanerr(diff,m)
        r[name+'_bright']=meanerr(diff,bright)
    r['view_response']=meanerr(abs(wet[...,:3]-fixed[...,:3]),m)
    r['gloss_reference_mean']=meanerr(gt,m)
    r['gloss_draw_mean']=meanerr(wet[...,:3],m)
    r['lip_samples']=int(m.sum())
    r['reference_oral']=int(cavity.sum())
    r['visible_oral']=int(inside.sum())
    r['empty_pixels']=int((all_roi&(pred[...,3]==0)).sum())
    r['negative']=int((pred[all_roi,:3]<0).sum())
    r['clamped_key']=meanerr(diag[...,2],face)
    r['oral_hit']=int((hit&cavity&inside).sum())
    r['skin_visible']=meanerr(hit,face)
    r['oral_class_match']=int(((true==guessed)&cavity).sum())
    for label,mask,test in [('open',cavity,inside),('liner',true==7,guessed==7)]+[(k,true==j,guessed==j) for j,k in enumerate(('teeth','tongue','gums','wall'),2)]:
        r[label+'_intersection']=int((mask&test).sum())
        r[label+'_union']=int((mask|test).sum())
    return r

def run(studio,aoem,oral,fit,build,out,ref):
    out.mkdir(exist_ok=False)
    plan=read(ref/'plan.json')
    fitdata=read(fit/'fit.json')
    jobs=[row for row in plan['tasks'] if row[7] not in ('anchor','side','isolate','basis')]
    assert read(ref/'complete.json')==dict(source_unchanged=True,count=len(plan['tasks']))
    assert plan['source_sha256']==fitdata['source']
    assert not {r[0] for r in jobs}&set(fitdata['calibration'])
    report=dict(plan=digest(ref/'plan.json'),rows=[])
    mesh,draw=startup(studio,aoem,oral,fit,build,report)
    with draw:
        for name,i,j,t,yaw,phi,seed,split,gain in jobs:
            pc,span,skin=mesh.params(i,j,t,yaw,phi,gain)
            imgs=[draw.frame(pc,skin if mode==1 else span,True,mode) for mode in [0,1,2,3,4,6,5]]
            assert all(np.isfinite(im).all() for im in imgs)
            meta=read(ref/(name+'.json'))
            file=ref/(name+'.exr')
            assert meta['exr_sha256']==digest(file) and meta['exr_sha256'] not in fitdata['calibration'].values()
            assert [meta[k] for k in ('name','start','end','fraction','yaw','lighting','seed','split','gain')]==[name,i,j,t,yaw,phi,seed,split,gain]
            A,h=layers(file)
            assert int(h['cycles.ViewLayer.samples'])==plan['samples']
            row=examine(A,*imgs,yaw)
            row.update(name=name,i=i,j=j,t=t,yaw=yaw,phi=phi,split=split,gain=gain,hash=meta['exr_sha256'])
            report['rows'].append(row)
            for label,img in [('',imgs[0]),('_old',imgs[1])]:
                write_exr(out/(name+label+'.exr'),img[...,:3])
            if split in ('view','power','cross','stress','azimuth'):
                mask=imgs[2][:,:,1:2]
                write_exr(out/(name+'_spec.exr'),imgs[3][...,:3]*mask*18)
                write_exr(out/(name+'_spec_ref.exr'),spec(A)*footprint(A)[...,None]*18)
            if len(report['rows'])%12==0:print('validated',len(report['rows']),flush=True)
    store(out/'scores.json',report)
    print('Validation complete',len(jobs))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run(*map(Path,sys.argv[1:]))

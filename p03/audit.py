"""Supplementary edge and time-difference diagnostics on saved linear data."""
from pathlib import Path
import sys,numpy as np,OpenEXR
from resident import read
from calibrate import footprint
from factor import store,layers
from evaluate import dilation

def color(path):
    return OpenEXR.File(str(path)).channels()['RGB'].pixels

def run(root,trial,test,out):
    out.mkdir(exist_ok=False)
    rows=[]
    for folder,run in [('Light03',trial),('Unseen03',test)]:
        src=root/folder
        dest=root/run
        scores=read(dest/'scores.json')
        last={};first={}
        for row in scores['rows']:
            name=row['name']
            A,_=layers(src/(name+'.exr'))
            x,y,z=[A['Position.'+k]*1000 for k in 'XYZ']
            lip=footprint(A)
            face=(A['Object Index.X']==1)&(abs(x-.5)<26)&(abs(z-746)<19)&(y<-65)
            width=np.percentile(abs(x[lip]-.5),98)
            corners=face&(abs(abs(x-.5)-width)<3.5)&(abs(z-746)<6.5)
            edge=face&dilation(lip,3)&dilation(~lip,3)
            truth=A['Combined'][...,:3]
            r=dict(name=name,split=row['split'])
            for k,ext in [('old','_old'),('new','')]:
                err=color(dest/(name+ext+'.exr'))-truth
                r[k+'_edge']=float(abs(err[edge]).mean())
                r[k+'_corners']=float(abs(err[corners]).mean())
                if row['split']=='motion':
                    crop=err[98:382,128:512].copy()
                    if k not in first:first[k]=crop
                    if k in last:r[k+'_step']=float(abs(crop-last[k]).mean())
                    last[k]=crop
            rows.append(r)
        if first:
            for k in ('old','new'):rows[0][k+'_step']=float(abs(first[k]-last[k]).mean())
    stats={}
    for name,items in [('all',rows),('held_out',rows[-36:]),('motion',rows[:48])]:
        stats[name]={k:float(np.mean([r[k] for r in items])) for k in ('old_edge','old_corners','new_edge','new_corners')}
    for k in ('old','new'):
        stats['motion'][k+'_step']=float(np.mean([r[k+'_step'] for r in rows[:48]]))
    store(out/'audit.json',dict(rows=rows,summary=stats))
    print(stats)
if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2],sys.argv[3],Path(sys.argv[4]))

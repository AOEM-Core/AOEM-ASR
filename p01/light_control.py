"""Control experiment. Fixed-view, fixed-pose two-term response to ONE light.
No network, optimization or frame selection. The target arrays enter evaluation only.
"""
from pathlib import Path
import argparse, time, sys
import numpy as np
from check import read,layers,errors,store
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p00'))
from aoem_wire import default_aoem_root, checked_client,multiply

def fetch(folder,letter,suffix):
    a,_=layers(folder/(letter+'_'+suffix+'.exr'))
    return {k:a[k][:,:,:3].copy() for k in ['Combined','Noisy Image']},a['Object Index.X']==1

def run(args):
    folder=args.studio/'Scratch/YA-001/v009/ASR/P01'/args.run
    assert read(folder/'complete.json')['source_unchanged']
    assert read(folder/'check.json')['count']==28
    bundle=args.studio/'Scratch/YA-001/v009/AOEM170c38b0'
    scales=[.45,1.55]
    coeff=np.array([[1-s/2,s/2] for s in scales],dtype='f')
    assert np.min(coeff)>=0 and np.allclose(coeff.sum(axis=1),1)
    out={'version':'P01 intensity control','order':['key0','key200'],'targets':scales,'poses':{}}
    with checked_client(args.aoem,bundle) as c:
        for letter in 'au':
            meta=[read(folder/(letter+'_'+k+'.json')) for k in ('key0','key200','key45','key155','base')]
            assert [r['key_scale'] for r in meta]==[0.,2.,.45,1.55,1.]
            assert len(set(r['seed'] for r in meta))==len(meta)
            assert len(set(r['vertex_sha256'] for r in meta))==1
            for r in meta:
                assert r['camera']==meta[0]['camera']
                for sun,base in zip(r['suns'],meta[-1]['suns'],strict=True):
                    assert sun['matrix']==base['matrix'] and sun['color']==base['color']
                    factor=r['key_scale'] if sun['name']=='Softbox.001' else 1.
                    assert abs(sun['energy']-base['energy']*factor)<1e-5
            lo,skin=fetch(folder,letter,'key0')
            hi,mask=fetch(folder,letter,'key200')
            skin &= mask
            paths={}
            for k in lo:
                basis=np.stack([lo[k].ravel(),hi[k].ravel()])
                t=time.perf_counter()
                y,receipt=multiply(c,coeff,basis)
                host_ms=(time.perf_counter()-t)*1000
                paths[k]=dict(receipt=receipt,host_ms_with_verification=host_ms,
                    input_bytes=basis.nbytes+coeff.nbytes,output_bytes=y.nbytes,
                    negative_before_clamping=float((y<0).mean()),
                    predictions=y.reshape(2,480,640,3),evaluation={})
            static,bm=fetch(folder,letter,'base')
            for index,label in enumerate(('key45','key155')):
                real,test_mask=fetch(folder,letter,label)
                valid=skin & bm & test_mask
                assert valid.mean()>.5
                for k,d in paths.items():
                    truth=real[k][valid]
                    pred=d['predictions'][index][valid]
                    d['evaluation'][label]=dict(pixels=int(valid.sum()),transfer=errors(pred,truth),
                        frozen=errors(static[k][valid],truth),bias=float((pred-truth).mean()))
            for d in paths.values():
                del d['predictions']
            out['poses'][letter]=paths
            print(letter,paths['Combined'],flush=True)
    store(args.out,out)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks disabled')
    p=argparse.ArgumentParser()
    p.add_argument('--studio',type=Path,required=True)
    p.add_argument('--run',required=True)
    p.add_argument('--aoem',type=Path,default=default_aoem_root())
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    assert args.run.isalnum()
    run(args)

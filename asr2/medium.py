"""Scene-specialized homogeneous media and Cycles phase/MIS lowering."""
import numpy as np
import re
from pathlib import Path
import control,machine

def lower(read,body,translate,media,limits,report):
    code=Path(__file__).with_name('medium.glsl').read_text(encoding='utf-8-sig')
    lights=Path(__file__).with_name('lights.glsl').read_text()
    code=code.replace('LIGHT_PROGRAM',lights.replace('RNG_STEP','LIGHT_STEP'))
    import angular
    code=angular.lower(read,body,report)+code
    mis=body(read('sample/mis.h'),'power_heuristic')
    import mis_search
    mis=mis_search.lower(mis,report)
    code=code.replace('MIS_TRIPLE',mis_search.family(read('sample/mis.h'),body,report))
    sample=read('light/sample.h')
    if not all('power_heuristic('+a+')' in sample for a in ('forward_pdf, nee_pdf','nee_pdf, forward_pdf')):raise ValueError('MIS convention')
    vol=read('closure/volume_util.h')
    phase=body(vol,'phase_henyey_greenstein')
    inverse=body(vol,'phase_henyey_greenstein_sample').split('*pdf =')[0].replace('rand.x','xi')
    phase=phase.replace('M_1_4PI_F','(1./(4.*PI))').replace('M_4PI_F','(4.*PI)').replace('safe_sqrtf','sqrtf')
    for name,text in [('PHASE_BODY',phase),('SAMPLE_BODY',inverse),('MIS_BODY',mis)]:
        code=code.replace(name,translate(text))
    def scalar(x):return repr(float(np.float32(x)))
    def vec(x):return 'vec3('+','.join(map(scalar,x))+')'
    records=[];scattering=False
    for m in media:
        a=np.asarray([m[k] for k in ('lower','upper','absorption','scattering')],dtype=np.float32)
        g=float(m['anisotropy'])
        if a.shape!=(4,3) or not np.isfinite(a).all() or np.any(a[0]>=a[1]) or np.any(a[2:]<0) or not abs(np.float32(g))<1:
            raise ValueError('medium coefficients or bounds')
        scattering|=bool(np.any(a[3]>0))
        em=np.asarray(m.get('emission',[0]*3),dtype='<f4')
        if em.shape!=(3,) or not np.isfinite(em).all() or np.any(em<0):raise ValueError('medium emission')
        records.append('Medium('+','.join(map(vec,a))+','+scalar(g)+','+vec(em)+')')
    count=len(records)
    cap=limits.get('max_volume_bounce',0)
    if type(cap)!=int or not 0<=cap<2**31:raise ValueError('volume bounce limit')
    if scattering and not cap:raise ValueError('scattering requires positive volume bounce budget')
    cap=min(cap,limits['max_bounce']) if scattering else 0
    z=machine.z3
    v,t=z.Ints('volumeSteps steps')
    proof=control.prove(z.Implies(z.And(v>=0,v<=t,t<=limits['max_bounce'],v<=limits.get('max_volume_bounce',0)),v<=cap)) if scattering else None
    choices=['if(i==%d)return %s;'%(i,r) for i,r in enumerate(records)]
    source='Medium mediumAt(int i){'+''.join(choices)+'return Medium(vec3(0),vec3(0),vec3(0),vec3(0),0.,vec3(0));}'
    report['media']=dict(count=count,scatter=scattering,limit=cap,proof=proof)
    return code.replace('MEDIA_SOURCE',source).replace('MEDIUM_COUNT',str(count)).replace('VOLUME_LIMIT',str(cap)),scattering

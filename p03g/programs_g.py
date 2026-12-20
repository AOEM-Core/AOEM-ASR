"""One-variable interventions on the locked exponent program. No new material fits."""
from common_g import *
from copy import deepcopy
from time import perf_counter
import re
def run():
    orig=read(F/'exp/params.json')
    src=(F/'exp/vert.vert').read_text()
    assert digest(F/'exp/vert.spv')==read(F/'lock.json')['programs']['exp'][1]
    for name,alpha,indices in [('alphaFit',2.02625,[0,1]),('half',1.,[0,1]),
                ('onlyA',2.,[0]),('onlyB',2.,[1]),('swapB',2.,[0,1])]:
        dest=checked_dir(G/name)
        p=deepcopy(orig)
        p['ops'][0][0][3]=alpha
        p['expressions'][0]=p['expressions'][0].replace('(2.)*l',f'({alpha})*l')
        if name=='swapB':
            p['ops'][1][0]=[2,0,1,-1,False,-1]
            p['expressions'][1]=term_e(p['ops'][1])
        def rgb(c):return 'vec3('+','.join(f'{z:.10e}' for z in c)+')'
        expression=' + '.join(p['expressions'][i]+'*'+rgb(p['weights'][1+i]) for i in indices)
        vs,num=re.subn(r'(?<=vec3 l\)\{return ).*?(?=;\})',lambda m:expression,src)
        assert num==1 and vs!=src
        p['ops']=[p['ops'][i] for i in indices]
        p['expressions']=[p['expressions'][i] for i in indices]
        p['weights']=[p['weights'][0]]+[p['weights'][i+1] for i in indices]
        for key in ['wet','views']:shutil.copyfile(F/'exp'/key,dest/key)
        p['spv']=compile_shader(vs,dest/'vert.vert')
        store(dest/'params.json',p)
        print(name,expression)
if __name__=='__main__':run()

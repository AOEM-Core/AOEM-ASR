"""Analytic, CPU-only quadrature check for P00. Not a learned model or renderer."""
import numpy as np
import json

def check():
    x=np.linspace(-1.,1.,200001,dtype=np.float64)
    target=np.maximum(x,0)
    approx=3/32+x/2+15*x*x/32
    kernels={'exact':target,'p00':approx,'clamped_p00':approx.clip(0,1),
             'positive_cubic':((1+x)/2)**3}
    result={}
    for key,y in kernels.items():
        # Integral over incident directions normalized to the clamped-cosine response.
        result[key]=dict(minimum=float(y.min()),maximum=float(y.max()),
                         unit_environment=float(2*np.trapezoid(y,x)),
                         back_hemisphere=float(2*np.trapezoid(y[x<=0],x[x<=0])),
                         at_terminator=float(y[len(x)//2]),
                         mae=float(np.trapezoid(abs(y-target),x)/2))
    assert abs(result['exact']['unit_environment']-1)<1e-8
    assert abs(result['positive_cubic']['unit_environment']-1)<1e-8
    assert result['positive_cubic']['minimum']>=0
    assert result['p00']['minimum']<0 and result['p00']['maximum']>1
    return result

if __name__=='__main__':
    print(json.dumps(check(),indent=2,allow_nan=False))

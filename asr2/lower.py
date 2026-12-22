"""Lower the scalar Cycles subgraphs from source. No material calibration."""
import re

def shortest(power):
    def search(seq,left):
        if seq[-1]==power:return seq
        if not left or seq[-1]<<left<power:return
        for n in sorted({i+j for i in seq for j in seq if seq[-1]<i+j<=power},reverse=True):
            path=search(seq+[n],left-1)
            if path:return path
    for count in range(power):
        answer=search([1],count)
        if answer:return answer

def lower(lib,read,translate,report):
    rw=read('integrator/subsurface_random_walk.h')
    def extract(pattern,s):
        m=re.search(pattern,s,re.S)
        if not m:raise ValueError(pattern)
        return translate(' '.join(m[1].split()))
    square=extract(r'const Spectrum s_sq = ([^;]+);',rw)
    ratio=extract(r'\*alpha = safe_divide\(([^;]+)\);',rw[rw.index('const Spectrum s_sq'):])
    limit=extract(r'clamp\(\*alpha, zero_spectrum\(\), make_spectrum\(([^)]+)\)',rw)
    numerator,denominator=ratio.split(',')
    if denominator.strip()!='1.0 - g * s_sq':raise ValueError('walk mapping changed')
    lib=lib.replace('VDH_SOURCE',f'float walkAlpha(float color){{float s_sq={square};return clamp({numerator},0.,{limit});}}')
    distance=extract(r'float t = (-logf\([^;]+);',rw).replace('logf','log')
    lib=lib.replace('FREE_SOURCE','float free_path(float randt,float sample_sigma_t){return '+distance+';}')
    hair=read('closure/bsdf_principled_hair_chiang.h')
    chains=report['power_chains']={}
    for field in ['v','s','m0_roughness']:
        rhs=extract(r'bsdf->'+field+r' = ([^;]*pow\d+\([^;]+);',hair).replace('bsdf->'+field,'p1')
        rhs=rhs.replace('M_SQRT_PI_8_F','sqrt(PI/8.)')
        power=int(re.search(r'pow(\d+)\(p1\)',rhs)[1])
        if not 2<=power<=32:raise ValueError('unsupported power')
        path=chains[field]=shortest(power)
        lines=[]
        for i,k in enumerate(path[1:],1):
            a=next(x for x in path[:i] if k-x in path[:i])
            lines.append(f'float p{k}=p{a}*p{k-a};')
        rhs=rhs.replace(f'pow{power}(p1)',f'p{power}').replace('sqr(p1)','p2')
        lib=lib.replace('MAP_'+field,'float chiang_'+field+'(float p1){'+' '.join(lines)+' return '+rhs+';}')
    def convert(s):
        for a,b in [('M_1_PI_F','(1./PI)'),('M_2PI_F','(2.*PI)'),('FLT_MIN','uintBitsToFloat(0x00800000u)'),('sin_from_cos','cosFromSin'),('safe_acosf','acos'),('one_spectrum()','vec3(1.)'),('make_spectrum','vec3'),('Spectrum','vec3'),('saturatef(roughness)','clamp(roughness,0.,1.)'),('saturate(color)','clamp(color,0.,1.)'),('safe_asinf','asin'),('cos_from_sin','cosFromSin'),('bsdf->eta','eta')]:
            s=s.replace(a,b)
        return translate(s)
    oren=read('closure/bsdf_oren_nayar.h')
    G=extract(r'bsdf_oren_nayar_G\(const float cosTheta\)\s*\{(.*?)\n\}',oren)
    param=extract(r'bsdf_oren_nayar_param\([^{}]+\{(.*?)return\s*\{',oren)
    evalpart=extract(r'const OrenNayarParam param = bsdf->param;(.*?)\n\}',oren)
    evalpart=evalpart.replace('const float nv = max(dot(n, v), 0.0);','').replace('param.multiscatter_term','(Ems*(1.-Ev))').replace('param.','')
    code='float bsdf_oren_nayar_G(float cosTheta){'+G+'}\nvec3 roughDiffuse(vec3 color,float roughness,vec3 n,vec3 v,vec3 l){float nv=clamp(dot(n,v),0.,1.);if(roughness<=0.)return vec3(max(dot(n,l),0.)/PI);'+param+evalpart+'}'
    lib=lib.replace('OREN_SOURCE',convert(code).replace('acos(cosTheta)','acos(clamp(cosTheta,0.,1.))'))
    gamma=extract(r'const float sin_gamma_o = bsdf->h;(.*?)const Spectrum T =',hair)
    trans=extract(r'const Spectrum T = exp\(-bsdf->sigma \* (.*?);',hair)
    lib=lib.replace('FIBER_SOURCE',convert(gamma)).replace('FIBER_DISTANCE',convert(trans.rstrip()[:-1]))
    attenuation=extract(r'Ap\[0\] = make_spectrum\(f\);(.*?)Ap_energy\[3\]',hair)
    attenuation=re.sub(r'Ap_energy\[\d\] = [^;]+;', '',attenuation)
    attenuation=attenuation.replace('safe_divide(T * f, one_spectrum() - T * f)','safeRatio(T*f,vec3(1.)-T*f)')
    lib=lib.replace('ATTENUATION_SOURCE',convert(attenuation))
    huang=read('closure/bsdf_principled_hair_huang.h')
    tail=extract(r'bsdf_hair_huang_eval_trrt\([^{}]+\{(.*?)\n\}',huang)
    lib=lib.replace('HUANG_SOURCE',convert(tail))
    report['huang_scope']='TRRT+ attenuation only, Chiang angular model'
    micro=read('closure/bsdf_microfacet.h')
    vndf=extract(r'microfacet_ggx_sample_vndf\([^{}]+\{(.*?)\n\}',micro)
    vndf=vndf.replace('make_vec3','vec3').replace('float2','vec2').replace('sample_uniform_disk','disk').replace('safe_sqrt','safeRoot')
    vndf=vndf.replace('to_global(disk_to_hemisphere(t), T1, T2, wi_)','(T1*t.x+T2*t.y+wi_*safeRoot(1.-dot(t,t)))')
    aspect=extract(r'const float aspect = (sqrtf\(1\.0f - anisotropic[^;]+);',read('svm/closure.h'))
    lib=lib.replace('VNDF_SOURCE',vndf).replace('ASPECT_SOURCE',aspect)
    return lib

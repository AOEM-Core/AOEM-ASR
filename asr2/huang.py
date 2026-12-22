"""Blender Cycles source lowering for Huang far-field evaluation."""
import re,hashlib
from pathlib import Path
import numpy as np
import os
here=Path(__file__).parent
def table_path():return Path(os.environ['ASR_CYCLES_TABLES'])
def tables():
    raw=table_path().read_bytes()
    if hashlib.sha256(raw).hexdigest()!='74c315f8bae331c26d0fdaa85c4527d5203175732fc1d81dca101868c499b339':raise ValueError('Cycles table mismatch')
    s=raw.decode()
    def block(name):
        b=re.search(r'table_'+name+r'\[32768\]\s*=\s*\{([^}]+)',s)[1]
        arr=np.array([float(x.strip().rstrip('f')) for x in b.split(',') if x.strip()],'<f4')
        if arr.size!=32768 or not np.all(arr>0):raise ValueError(name)
        return arr
    return np.concatenate([block('ggx_glass_E'),block('ggx_glass_inv_E')]).reshape(-1,4)

def film():
    source=table_path().read_text()
    data=source.split('table_thin_film_cmf[512][6] = {',1)[1].split('};',1)[0]
    values=[float(x) for x in re.findall(r'([+-]?\d+\.\d+e[+-]\d+)f',data,re.I)]
    return np.ascontiguousarray(np.array(values,'<f4').reshape(512,6).T.reshape(-1,4))

def lower(read,body,report):
    s=' '.join(read('closure/bsdf_principled_hair_huang.h').split())
    def segment(a,b):return s[s.index(a):s.index(b,s.index(a))]
    helpers=segment('float sin_theta(','ccl_device_inline bool is_nearfield')
    visible=segment('bool microfacet_visible(','ccl_device Spectrum bsdf_hair_huang_eval_r')
    def convert(src):
        src=re.sub(r'\bccl_device\w*\s+','',src)
        src=re.sub(r'\bconst\s+','',src)
        src=re.sub(r'(?<=\d)f\b','',src)
        src=src.replace('fast_sincosf(to_gamma(phi, b), &sin_gamma, &cos_gamma);','sin_gamma=sin(to_gamma(phi,b));cos_gamma=cos(to_gamma(phi,b));')
        src=re.sub(r'fast_sincosf\((\w+), &(\w+), &(\w+)\);',r'\2=sin(\1); \3=cos(\1);',src)
        for a,b in [('zero_float3()','vec3(0)'),('zero_spectrum()','vec3(0)'),('make_spectrum','vec3'),('make_float','vec'),('float2','vec2'),('float3','vec3'),('Spectrum','vec3'),('fast_',''),('safe_sqrtf','safeRoot'),('sqrtf','sqrt'),('atan2','atan'),('asinf','asin'),('acosf','acos'),('fabsf','abs'),('sinf','sin'),('cosf','cos'),('signf','sign'),('M_1_2PI_F','(0.5/PI)'),('M_2_PI_F','(2./PI)'),('M_PI_F','PI'),('bsdf_lambda<MicrofacetType::GGX>','hLambda'),('bsdf_D<MicrofacetType::GGX>','ggx_D'),('bsdf_G<MicrofacetType::GGX>','hG'),('bsdf_hair_huang_energy_scale(kg,','hScale('),('bsdf_hair_huang_eval_trrt','huangTail'),('longitudinal_scattering','longitudinal'),('fresnel_dielectric_cos','fresnel'),('refract_angle','bend'),('len(','length('),('isfinite_safe','finite3'),('bsdf->extra->h.length()','(span.y-span.x)'),('bsdf->extra->h.min','span.x'),('bsdf->extra->TT','weights.y'),('bsdf->extra->TRT','weights.z'),('bsdf->extra->R','weights.x'),('bsdf->extra->e2','(1.-b*b)'),('bsdf->aspect_ratio','aspect'),('bsdf->roughness','rough'),('bsdf->tilt','tilt'),('bsdf->eta','ior'),('bsdf->sigma','absorption'),('(size_t)ceilf(h_range / res * 0.5)','int(ceil(h_range/res*0.5))'),('size_t','int'),('vec2(lcg_step_float(rng_quadrature), lcg_step_float(rng_quadrature))','hPair(seed)'),('fresnel_dielectric(cos_hi1, eta, &cos_theta_t1)','hFresnel(cos_hi1,eta,cos_theta_t1)')]:
            src=src.replace(a,b)
        return src.replace(';',';\n')
    code=convert(helpers+visible)
    for suffix in ['r','residual']:
        chunk=body(s,'bsdf_hair_huang_eval_'+suffix)
        chunk=chunk[chunk.index(';')+1:]
        code+='\nvec3 h_'+suffix+'(vec3 wi,vec3 wo,float rough,float ior,float tilt,float aspect,vec3 weights,vec3 absorption,vec2 span,inout uint seed){'+convert(chunk)+'}\n'
    report['huang_scope']='Cycles R and residual integrals with camera coverage, tube proxy, uniform outgoing sampling'
    report['tables_sha256']=hashlib.sha256(table_path().read_bytes()).hexdigest()
    return (here/'huang.glsl').read_text(encoding='utf-8-sig').replace('GENERATED',code)

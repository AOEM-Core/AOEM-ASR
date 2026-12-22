"""Scalar Math node lowering for corner evaluation and resident texture programs."""
import math
import re

# Only closed templates are emitted. No material-provided string reaches GLSL.
ops={}
def op(name,code,fn):
    ops[name]=(code,fn)

for name,symbol,fn in [
    ('ADD','+',lambda a,b:a+b),('SUBTRACT','-',lambda a,b:a-b),
    ('MULTIPLY','*',lambda a,b:a*b),('LESS_THAN','<',lambda a,b:a<b),
    ('GREATER_THAN','>',lambda a,b:a>b)]:
    op(name,'float(a'+symbol+'b)',fn)
for name,fun in dict(SINE='sin',COSINE='cos',TANGENT='tan',SINH='sinh',COSH='cosh',
                     TANH='tanh',ARCTANGENT='atan',ABSOLUTE='abs',FLOOR='floor',
                     CEIL='ceil',TRUNC='trunc',RADIANS='radians',DEGREES='degrees',
                     EXPONENT='exp').items():
    op(name,fun+'(a)',abs if fun=='abs' else getattr(math,fun))
op('MINIMUM','min(a,b)',min)
op('MAXIMUM','max(a,b)',max)
op('ARCTAN2','(a==0.&&b==0.?0.:atan(a,b))',math.atan2)
op('MULTIPLY_ADD','a*b+c',lambda a,b,c:a*b+c)
op('SIGN','sign(a)',lambda a:(a>0)-(a<0))
op('ROUND','floor(a+0.5)',lambda a:math.floor(a+.5))
op('SQRT','sqrt(max(a,0.))',lambda a:math.sqrt(max(a,0)))
op('INVERSE_SQRT','(a>0.?inversesqrt(a):0.)',lambda a:1/math.sqrt(a) if a>0 else 0)
op('ARCSINE','asin(clamp(a,-1.,1.))',lambda a:math.asin(max(-1,min(1,a))))
op('ARCCOSINE','acos(clamp(a,-1.,1.))',lambda a:math.acos(max(-1,min(1,a))))
op('FRACT','fract(a)',lambda a:a-math.floor(a))
op('DIVIDE','(b==0.?0.:a/b)',lambda a,b:a/b if b else 0)
op('MODULO','(b==0.?0.:a-trunc(a/b)*b)',lambda a,b:math.fmod(a,b) if b else 0)
op('FLOORED_MODULO','(b==0.?0.:mod(a,b))',lambda a,b:a%b if b else 0)
op('SNAP','(b==0.?0.:floor(a/b)*b)',lambda a,b:math.floor(a/b)*b if b else 0)
op('WRAP','(b==c?c:c+mod(a-c,b-c))',lambda a,b,c:c+(a-c)%(b-c) if b!=c else c)
op('PINGPONG','(b==0.?0.:abs(mod(a+b,2.*b)-b))',lambda a,b:abs((a+b)%(2*b)-b) if b else 0)
op('LOGARITHM','(a>0.&&b>0.&&b!=1.?log(a)/log(b):0.)',lambda a,b:math.log(a,b) if a>0 and b>0 and b!=1 else 0)
op('POWER','(b==0.?1.:a==0.|| (a<0.&&b!=floor(b))?0.:pow(abs(a),b)*(a<0.&&mod(b,2.)!=0.?-1.:1.))',
   lambda a,b:1 if b==0 else 0 if a==0 or a<0 and b!=math.floor(b) else math.pow(a,b))
op('COMPARE','float(a==b||abs(a-b)<=max(c,1.1920928955078125e-7))',lambda a,b,c:a==b or abs(a-b)<=max(c,2**-23))
for name,fun,sign in [('SMOOTH_MIN','min',-1),('SMOOTH_MAX','max',1)]:
    op(name,fun+'(a,b)'+('+' if sign>0 else '-')+'(c<=0.?0.:pow(max(c-abs(a-b),0.)/c,3.)*c/6.)',
       lambda a,b,c,s=sign:(max if s>0 else min)(a,b)+s*(max(c-abs(a-b),0)/c)**3*c/6 if c>0 else (max if s>0 else min)(a,b))

def arity(name):
    return max('abc'.index(v)+1 for v in re.findall(r'\b[abc]\b',ops[name][0]))

def glsl(name,refs):
    if len(refs)!=arity(name):raise ValueError('math arity')
    return 'vec4('+re.sub(r'\b[abc]\b',lambda m:refs['abc'.index(m[0])]+'.x',ops[name][0])+')'

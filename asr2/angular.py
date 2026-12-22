"""Translate the scalar Cycles equiangular inverse and density pair."""
import re


def lower(read,body,report):
    src=read("integrator/shade_volume.h")
    inv=body(src,"volume_equiangular_sample")
    pdf=body(src,"volume_equiangular_pdf")
    def field(s,name):
        return re.search(r"const float "+name+r" = ([^;]+);",s)[1]
    def limit(s):
        return re.search(r"theta_d < ([\d.e+-]+)f",s)[1]
    if limit(inv)!=limit(pdf) or any(field(inv,k)!=field(pdf,k) for k in ('theta_a','theta_b','theta_d')):
        raise ValueError("inconsistent Cycles angular support")
    report["angular"]={"threshold":limit(inv),"scope":"uniform box emission"}
    return """
bool angularRange(vec3 relative,vec3 d,float tmax,out vec4 params){
 float delta=dot(relative,d),D=length(relative-d*delta),tmin=0.;
 if(D==0.)return false;
 float theta_a=%s,theta_b=%s,theta_d=%s;
 params=vec4(delta,D,theta_a,theta_b);
 return theta_d>=%s;
}
float angularSample(vec4 v,float xi,float tmax){
 float D=v.y,theta_a=v.z,theta_b=v.w;
 return clamp(v.x+(%s),0.,tmax);
}
float angularDensity(vec4 v,float sample_t){
 float D=v.y,delta=v.x,theta_d=v.w-v.z,t_=%s;
 return %s;
}
"""%(field(inv,'theta_a').replace('atan2f','atan'),field(inv,'theta_b').replace('atan2f','atan'),
     field(inv,'theta_d'),limit(inv),field(inv,'t_').replace('tanf','tan').replace('1 - xi','1. - xi'),
     field(pdf,'t_'),density(field(pdf,'pdf'),report['angular']))


def density(expr,record):
    import ast
    import machine,control,csd_bridge
    z=machine.z3
    tree=ast.parse(expr,mode='eval').body
    def value(t,d,x,a):
        if isinstance(t,ast.Name):return {'D':d,'t_':x,'theta_d':a}[t.id]
        if not isinstance(t,ast.BinOp):raise ValueError('angular expression')
        l=value(t.left,d,x,a)
        r=value(t.right,d,x,a)
        if isinstance(t.op,ast.Add):return l+r
        if isinstance(t.op,ast.Mult):return l*r
        if isinstance(t.op,ast.Div):return l/r
        raise ValueError('angular operator')
    def relative(x,y):
        return 1/value(tree,1.,x,1.)-1
    n=csd_bridge.discover(relative,record)
    if not n:return expr
    d,x,a=z.Reals('distance offset angle')
    original=value(tree,d,x,a)
    r=x/d
    power=r
    for _ in range(n-1):power*=r
    equivalent=z.Implies(z.And(d>0,a>0),original==1/(a*d*(1+power)))
    proof=z.SolverFor('QF_NRA')
    proof.add(z.Not(equivalent))
    if proof.check()!=z.unsat:return expr
    record['proof']=control.prove(equivalent)
    record['csd']['accepted']=True
    return '1./(theta_d*D*(1.+'+'*'.join(['(t_/D)']*n)+'))'

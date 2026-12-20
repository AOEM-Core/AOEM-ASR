from variants import *
def control():
    f=Fit()
    o=f.o
    # Fixed P03D raw2 directions. Vary only the exponent of the first direction.
    def trial(p):
        X=design_e(o,[((0,1,2,1,True,1),p,'continuous'),((2,0,1,1,True,1),1,'continuous')])
        w=nonnegative(X,o[:,18:])
        return float(np.mean((X@w-o[:,18:])**2))
    scan={str(i):trial(i) for i in range(1,65)}
    best=int(min(scan,key=scan.get))
    finer={str(round(t,2)):trial(t) for t in np.linspace(max(1,best-1),best+1,21)}
    store(E/'control.json',dict(scan=scan,fine=finer))
    print(min(finer,key=finer.get),best,scan['16'],min(finer.values()))
def spatial():
    root=E/'continuous'
    src=(root/'vert.vert').read_text()
    p=read(root/'params.json')['ops'][0][1]
    for tag,z in [('zones','(p.z>0.?1.:-1.)'),('rank','clamp((coat.r-1.)*2.,-1.,1.)*(2.*r.x-1.)*(1.-abs(rot.y))*(1.-frac.r)')]:
        for k in (-1,1):
            name=tag+('Lo' if k<0 else 'Hi')
            dest=checked_dir(E/name)
            v=src.replace('vec3 evalLight','float localP;\nvec3 evalLight').replace(','+str(p)+')',',localP)')
            v=v.replace('curr=coat.rgb',f'localP={p}*(1.+({k}.)*.45*{z});\n        curr=coat.rgb')
            assert v.count('localP')==3
            a=read(root/'params.json')
            a.update(spv=compile_shader(v,dest/'vert.vert'),modulation=z,sign=k)
            for part in ['views','wet']:shutil.copyfile(root/part,dest/part)
            store(dest/'params.json',a)
if __name__=='__main__':spatial();control()

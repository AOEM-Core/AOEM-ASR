"""Compile a portable triangle surface scene into an ASR2 bundle."""
from pathlib import Path
import sys,re,json,subprocess,hashlib
import machine,control,mesh,ssa
import numpy as np
from pack import write
here=Path(__file__).resolve().parent

def compile_program(kernel,limits,classes,out,blocks=None,media=(),programs=(),textures=0):
    report={'runtime_tested':False,'inputs':{}}
    def read(name):
        b=(kernel/name).read_bytes()
        report['inputs'][name]=hashlib.sha256(b).hexdigest()
        return control.clean(b.decode())
    def body(code,name):
        m=re.search(r'\b'+name+r'\([^{};]*\)\s*\{',code)
        return code[m.end():control.close(code,m.end())]
    constants=read('../util/math_base.h')
    def translate(s):
        for sym in ['M_PI_4_F','M_PI_2_F','M_PI_F']:
            s=s.replace(sym,re.search(r'define '+sym+r' \(([\d.]+)f\)',constants)[1])
        return re.sub(r'(?<=\d)f\b','',s).replace('fabsf','abs').replace('sqrtf','sqrt').replace('float3','vec3')
    util=read('closure/bsdf_util.h')
    triangle=body(read('../util/math_intersect.h'),'ray_triangle_intersect')
    triangle=triangle[triangle.index('const float3 v0'):triangle.index('if (!(t >=')]
    triangle=translate(triangle.replace('UNLIKELY(den == 0.0f)','den == 0.0f').replace('ray_triangle_cross','cross').replace('ray_triangle_dot','dot').replace('return false;','return INF;').replace('FLT_EPSILON',str(float(np.finfo('f').eps))))
    disk=body(read('sample/mapping.h'),'sample_uniform_disk').replace('zero_float2()','vec2(0.)').replace('polar_to_cartesian(r, phi)','r*vec2(cos(phi),sin(phi))')
    optics='float fresnel(float cosi,float eta){'+body(util,'fresnel_dielectric_cos')+'}\nvec3 bend(vec3 incident,vec3 normal,float cos_theta_t,float inv_eta){'+body(util,'refract_angle')+'}\nvec2 disk(vec2 rand){'+disk+'}'
    prob=body(read('integrator/path_state.h'),'path_state_continuation_probability')
    rr=translate(re.findall(r'return (.*?);',prob)[-1].replace('reduce_max(fabs(throughput))','max(abs(throughput.r),max(abs(throughput.g),abs(throughput.b)))'))
    step=re.search(r'\*rng = (.*?);',read('sample/lcg.h'))[1].replace('*rng','state')
    step=re.sub(r'\b\d+\b',lambda m:m[0]+'u',step)
    import dispatch
    events,has_walk,has_alpha=dispatch.plan(classes,blocks,report)
    import paths
    event_expression=paths.derive(read,events,report)
    plan=machine.derive(kernel,limits,events)
    rows=[]
    for rrflag,*targets in plan['rows']:
        routes=dict(zip(events,targets))
        rows.append([rrflag,*[routes.get(e,-1) for e in ['diffuse','glossy','transmission']]])
    report['machine']=plan
    compact,report['discovery']=machine.synthesize(rows,plan['initial'],events)
    s=(here/'transport.frag.in').read_text(encoding='utf-8-sig')
    walk=re.search(r'#define BSSRDF_MAX_BOUNCES\s+(\d+)',read('types.h'))[1]
    lib=(here/'closures.glsl').read_text(encoding='utf-8-sig')
    import selection
    s=s.replace("PICK_THRESHOLD",selection.lower(read,body,report))
    import roulette
    old_rr='float prob=RR_PROB;\n       if(sample1(rng)>=prob)break;\n       throughput/=prob;'
    if s.count(old_rr)!=1:raise ValueError('roulette site mismatch')
    s=s.replace(old_rr,roulette.roulette(prob,rr,report))
    import lower
    polarized=body(util,'fresnel_dielectric_polarized')
    airy=body(util,'iridescence_airy_summation_channel')
    lib=lib.replace('AMPLITUDES',translate(polarized[polarized.index('const float r_s'):polarized.index('if (r_cos_phi)',polarized.index('const float r_s'))]))
    lib=lib.replace('AIRY_INIT',translate(airy[airy.index('const float T121'):airy.index('complex<float> accumulator')]))
    concentration=translate(body(util,'bsdf_principled_hair_sigma_from_concentration')).replace('make_vec3','vec3').replace('rgb_to_spectrum','vec3')
    lib=lib.replace('CONCENTRATION_SOURCE',concentration)
    lib=lower.lower(lib,read,translate,report)
    import huang
    lib+='\n'+huang.lower(read,body,report)
    report['closure_sha256']=hashlib.sha256(lib.encode()).hexdigest()
    s=s.replace('LIBRARY',lib+'\n'+paths.seed(read,body))
    s=s.replace('state=int(row[event+1]);','event='+event_expression+';state=int(row[event+1]);')
    import medium
    volume,spectral=medium.lower(read,body,translate,media,limits,report)
    import textures as texture_codegen
    s=s.replace('COLOR_PROGRAM',texture_codegen.emit(programs,textures))
    report['materialPrograms']=len(programs)
    report['scope']={'surface':'conditional lobe sampling','medium':'HG free-flight, piecewise constant density','control':'bounded counter synthesis plus handwritten driver','runtime_tested':False}
    report['residentImages']=textures
    s=s.replace('MEDIUM_PROGRAM',volume).replace('SELECT_CHANNEL',str(spectral).lower())
    import joint
    stop,update,minimum,alpha_limit=joint.derive(read,limits,events,spectral,report)
    s=s.replace('int state=INITIAL;', 'ivec3 surfaceCounts=ivec3(0);')
    for marker in ('state<0||bounce+volumes>=LIMIT','JOINT_STOP'):
        if s.count(marker)!=1:raise ValueError('unexpected termination guard count')
        s=s.replace(marker,'('+stop+')')
    report['joint_control']['sites']=['surface','volume']
    s=s.replace('uvec4 row=floatBitsToUint(buf[pc.bank.y+uint(state)]);','')
    s=s.replace('row.x!=0u','bounce+volumes>'+str(minimum))
    s=s.replace('state=int(row[event+1]);',update)
    if 'row[' in s or 'state<0' in s:raise ValueError('partial joint control lowering')
    rows=[]
    if type(alpha_limit)!=int or not 0<=alpha_limit<2**31:raise ValueError('transparent_max_bounce')
    for k,v in dict(ALPHA_LIMIT=alpha_limit,WALK_LIMIT=walk,TRIANGLE=triangle,OPTICS=translate(optics),LIGHT_STEP=step.replace("state","rng"),RNG_STEP=step,RR_PROB=rr,INITIAL=plan['initial'],LIMIT=limits['max_bounce'],EPSILON=float(np.finfo('f').eps),PI=translate('M_PI_F')).items():
        s=re.sub(r'\b'+k+r'\b',lambda m:str(v),s)
    if not has_walk:
        s=s.replace('bool enteredWalk=sample1(rng)<skin.w;', 'bool enteredWalk=false;')
    if not has_alpha:
        start=s.index(' float total=0.;',s.index('float visibleHit('))
        end=s.index('bool clearSun',start)
        s=s[:start]+'return traceRegion(origin,d,normal,id,0xffffffffu,skip);\n}\n'+s[end:]
    decisions=[]
    # Remove a material branch only with proof that every bound material agrees.
    x=machine.z3.Int('material')
    domain=machine.z3.Or(*[x==i for i in classes])
    for cond,k in [('al.a==0.',0),('al.a==2.',2),('al.a==3.',3),('al.a==4.',4),('al.a==6.',6)]:
        if k in classes and (len(classes)>1 or k==4):continue
        truth=k in classes
        guard=control.prove(machine.z3.Implies(domain,(x==k)==truth))
        selected=control.choose_operand(truth)
        s=s.replace(cond,str(selected==1).lower())
        decisions.append(dict(condition=cond,proof=guard,operand=selected))
    if blocks is not None:
        # The selector is finite. Upper-bound reachability over every Principled binding.
        mats=[b for k,b in blocks if k==4]
        for field,i,j in [('skin.w',1,3),('coat.y',2,1),('B.z',0,2),('B.y',0,1),('tint.w',3,3)]:
            if field=='B.y' and any(b[7,3] for b in mats):continue
            values=set(float(b[i,j]) for b in mats)
            if len(values)!=1 or not values.issubset({0.,1.}):continue
            z=machine.z3.Real('socket')
            domain=machine.z3.Or(*[z==t for t in values])
            val=next(iter(values))
            proof=control.prove(machine.z3.Implies(domain,z==val))
            op=control.choose_operand(val==1.)
            head,tail=s.split('}else if(al.a==4.){',1) if '}else if(al.a==4.){' in s else (None,None)
            if head is None:continue
            s=head+'}else if(al.a==4.){'+tail.replace(field,'1.' if op==1 else '0.')
            decisions.append(dict(condition=field,proof=proof,operand=op))
    report['material_guards']=decisions
    samples=limits.get('samples_per_pixel',1)
    if type(samples)!=int or not 1<=samples<=2147483647:raise ValueError('samples_per_pixel')
    s=s.replace('SAMPLE_COUNT',str(samples))
    count=limits.get('max_components',1)
    if not 1<=count<=2**24:raise ValueError('component count')
    s=s.replace('MAX_COMPONENTS',str(count))
    report['max_components']=count
    report['samples_per_pixel']=samples
    for stage,text in [('vert',(here/'fullscreen.vert').read_text(encoding='utf-8-sig')),('frag',s)]:
        path=out/('program.'+stage);path.write_text(text)
        binary=out/(stage+'.spv')
        subprocess.run(['glslc','-O',str(path),'-o',str(binary)],check=True)
        ssa.run(binary,report.setdefault(stage,{}))
        subprocess.run(['spirv-val',str(binary)],check=True)
        report[stage]['bytes']=binary.stat().st_size
        report[stage]['sha256']=hashlib.sha256(binary.read_bytes()).hexdigest()
    (out/'compiler.json').write_text(json.dumps(report,indent=2))
    return np.asarray(rows,dtype='<i4').reshape(-1,4)

def compile_scene(spec,root,out,kernel):
    def array(name):
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()):raise ValueError('outside asset')
        return np.load(path,mmap_mode='r',allow_pickle=False)
    pos=array(spec['positions']);norm=array(spec['normals'])
    select=array(spec['selector']);tris=[array(k) for k in spec['triangles']]
    materials=spec['materials'];index=array(spec['materialIds'])
    poses=spec['poses'];n,v,xyz=pos.shape
    if xyz!=3 or len(poses)!=n or norm.shape!=pos.shape or not np.isfinite(norm).all() or np.any(np.linalg.norm(norm,axis=2)==0):raise ValueError('pose/normal data')
    if index.shape!=(v,) or index.dtype.kind not in 'iu' or index.max()>=len(materials) or index.min()<0:raise ValueError('material bindings')
    if select.shape!=(n,n) or select.dtype.kind not in 'iu' or select.max()>=len(tris) or select.min()<0:raise ValueError('selector')
    props=[];layers=[]
    axes=array(spec['axis']) if 'axis' in spec else np.zeros((n,v,4),'<f4')
    profile=array(spec['profile']) if 'profile' in spec else np.zeros_like(axes)
    if profile.shape!=(n,v,4) or not np.isfinite(profile).all():raise ValueError('profile')
    region=array(spec['region']) if 'region' in spec else np.zeros(v,'<u4')
    if axes.shape!=(n,v,4) or not np.isfinite(axes).all() or region.shape!=(v,) or region.dtype!=np.dtype('<u4'):raise ValueError('attributes')
    for tri in tris:
        if not np.all(region[tri]==region[tri[:,0],None]):raise ValueError('mixed region')

    groups=[m['components'] if m['closure']=='mixture' else [(1.,m)] for m in materials]
    signatures=[tuple(b['closure'] for _,b in g) for g in groups]
    if any(not g for g in groups):raise ValueError('empty closure')
    starts=np.cumsum([0]+[len(g) for g in groups[:-1]],dtype='<u4')
    unique={s:i for i,s in enumerate(dict.fromkeys(signatures))}
    graphs=[tuple((b.get('colorProgram',0),tuple(b['layers'][7][2:]) if b['closure']=='principled' else ()) for w,b in g) for g in groups]
    graphs_id={key:i for i,key in enumerate(dict.fromkeys(graphs))}
    graph_id=np.asarray([graphs_id[key] for key in graphs])[index]
    layout=np.asarray([unique[s] for s in signatures])[index]
    for tri in tris:
        if np.any(graph_id[tri]!=graph_id[tri[:,0],None]):raise ValueError('split on image boundary')
        if np.any(layout[tri]!=layout[tri[:,0],None]):raise ValueError('split closure graph at face boundaries')
    descriptors=[]
    for group in groups:
        total=sum(float(w) for w,_ in group)
        if not np.isfinite(total) or total<=0:raise ValueError('closure weight sum')
        for w,m in group:
            if w<0 or not np.isfinite(w):raise ValueError('closure weight')
            if len(group)>1 and (m['closure'] in ('huang','chiang') or
                    (m['closure']=='principled' and m['layers'][6][3]!=1)):
                raise ValueError('mixed alpha or fiber graph')
            code=m.get('colorProgram',0)
            if type(code)!=int or not 0<=code<=len(spec.get('colorPrograms',[])):raise ValueError('invalid material program')
            descriptors.append([w,total,len(group),code])
    for _,m in (pair for group in groups for pair in group):
        mode=['diffuse','mirror','dielectric','emission','principled','chiang','huang'].index(m['closure'])
        color=m['reflectance'];em=m['radiance'];eta=m.get('ior',1.)
        if len(color)!=3 or len(em)!=3 or not all(0<=x<=1 for x in color) or min(em)<0 or eta<=0:raise ValueError('surface parameters')
        block=np.zeros((8,4),'<f4')
        if mode>=4:
            data=np.asarray(m['layers'],dtype='<f4')
            if data.shape!=((8 if mode==4 else 3),4) or not np.isfinite(data).all() or eta<=1:raise ValueError('layer layout or IOR')

            if mode==4:
                for slot in data[7,2:]:
                    if not (0<=slot<=len(spec.get('colorPrograms',[])) and slot==int(slot)):
                        raise ValueError('invalid scalar program')
            block[:len(data)]=data
        layers.append(block)
        props.append([[*color,mode],[*em,eta]])
    table=np.asarray(props,dtype='<f4')
    index=starts[index]
    kinds=table[index,0,3]
    if np.any(profile[:,kinds==6,3]<=0) or np.any(np.linalg.norm(profile[:,kinds==6,:3],axis=-1)==0):raise ValueError('fiber profile')
    if np.any(np.linalg.norm(axes[:,kinds>=5,:3],axis=-1)==0):raise ValueError('missing fiber direction')
    for tri in tris:
        if np.any(kinds[tri[:,0]]>=5) and np.any((kinds[tri[:,0]]>=5)[:,None] & (index[tri]!=index[tri[:,0],None])):raise ValueError('fiber material boundary')
        if not np.all(kinds[tri]==kinds[tri[:,0],None]):raise ValueError('closure boundary')
    if not np.isfinite(table).all():raise ValueError('nonfinite material')
    limits=dict(spec['kernelLimits'],max_components=max(map(len,groups)))
    rows=compile_program(kernel,limits,set(map(int,table[:,0,3])),out,list(zip(table[:,0,3],layers)),spec.get('media',[]),spec.get('colorPrograms',[]),len(spec.get('textures',[])))
    file=out/'scene.bin'
    with file.open('xb') as stream:
        gpu=mesh.OffsetStream(stream,0)
        def push(x):
            ptr=stream.tell()//16
            gpu.put(x)
            if stream.tell()%16:raise ValueError('alignment')
            return ptr
        P=np.pad(pos.astype('<f4'),((0,0),(0,0),(0,1)))
        N=np.pad(norm.astype('<f4'),((0,0),(0,0),(0,1)))
        P.view('<u4')[:,:,3]=2*n*v+11*index.astype('<u4')
        N.view('<u4')[:,:,3]=region
        push(P);noff=push(N)
        records=np.concatenate([np.asarray(layers,dtype='<f4'),table,np.asarray(descriptors,dtype='<f4')[:,None,:]],axis=1)
        if not np.isfinite(records).all():raise ValueError('material overflow')
        push(records)
        tangent=push(axes.astype('<f4'))
        push(profile.astype('<f4'))
        mat=push(table[index])
        states=push(rows) if len(rows) else 0
        low=pos.min(axis=(0,1));high=pos.max(axis=(0,1))
        size=np.linalg.norm(high-low)/2
        if not size>0:raise ValueError('zero extent')
        emit=np.zeros(len(table),dtype=bool)
        for start,group in zip(starts,groups):
            emit[start]=any(w>0 and max(m['radiance'])>0 for w,m in group)
        import lights
        power=np.zeros(len(table))
        for start,group in zip(starts,groups):
            power[start]=sum(w*sum(m['radiance']) for w,m in group)
        medium_ranges=[]
        for med in spec.get('media',[]):
            values=np.asarray(med.get('boundary',[]),dtype='<f4')
            if 'densityGrid' in med:
                if values.size:raise ValueError('density grid defines its own volume box')
                grid=array(med['densityGrid'])
                if grid.dtype!=np.dtype('<f4') or grid.ndim!=3 or min(grid.shape)<1 or grid.size>=2**31 or not np.isfinite(grid).all() or np.any(grid<0):raise ValueError('density grid')
                header=push(np.array([*grid.shape[::-1],0],dtype='<i4'))
                push(np.pad(grid.ravel(),(0,(-grid.size)%4)).reshape(-1,4))
                medium_ranges.append([0,0,header,0])
            elif values.size:
                if values.ndim!=3 or values.shape[1:]!=(3,3) or not np.isfinite(values).all():raise ValueError('volume boundary layout')
                if np.any(values<np.asarray(med['lower'],dtype='<f4')) or np.any(values>np.asarray(med['upper'],dtype='<f4')):raise ValueError('volume bounds')
                start=push(np.pad(values.reshape(-1,3),((0,0),(0,1))))
                medium_ranges.append([start,len(values),0,0])
            else:medium_ranges.append([0]*4)
        directory=push(np.asarray(medium_ranges,dtype='<u4')) if medium_ranges else 0
        images=[]
        for filename in spec.get('textures',[]):
            data=array(filename)
            if data.ndim!=3 or data.shape[-1]!=4 or min(data.shape)==0 or data.dtype!=np.dtype('<f4') or not np.isfinite(data).all():raise ValueError('RGBA image')
            images.append([push(data),data.shape[1],data.shape[0],0])
        image_table=push(np.asarray(images,dtype='<u4')) if images else 0
        ranges=[]
        for tri in tris:
            faces=np.unique(tri[np.any(emit[index[tri]],axis=1)],axis=0)
            ptr=push(lights.build(faces,pos,power[index])) if len(faces) else 0
            ranges.append([ptr,len(faces),directory,image_table])
        push(np.asarray(ranges[::-1],'<u4'))
        cam=push(np.asarray([[*((low+high)/2),size],[*spec['environment'],0]],dtype='<f4'))
        if 6 in kinds or any(b[7,0]>0 for b in layers):
            import huang
            lut=push(huang.film())
            if 6 in kinds:push(huang.tables())
            if lut!=cam+2:raise ValueError('LUT alignment')
        report={}
        mesh.compile_domains(gpu,pos,select,{'surface':tris},None,report)
        tree=report['surface']
        image=stream.tell()//16
        stream.seek(1920*1080*16,1);idx=stream.tell()
        gpu.put(np.array([0,1,2],'<u4'))
    routes=[]
    for a,b in np.ndindex(n,n):
        snap=poses[a].get('snap',False) or poses[b].get('snap',False)
        if snap:a=b
        k=int(select[a,b])
        args=[a*v,b*v,noff,mat,tree['table']+tree['faces'],tree['nodes'],tree['table'],1<<k,cam,states,image,0,0,0,v,tangent]
        routes.append(dict(first=0,count=3,snap=snap,bindings=args))
    desc=dict(version=2,device=spec['device'],poses=poses,routes=routes,initial=spec['initial'],indexBytes=idx,views=[],clips=spec.get('clips',[]),transitionMs=spec['transitionMs'],clear=[*spec['environment'],0.])
    write(desc,file,0,out/'vert.spv',out/'frag.spv',out/'scene.asr')

if __name__=='__main__':
    desc,out,kernel=map(Path,sys.argv[1:4]);out.mkdir()
    compile_scene(json.loads(desc.read_text(encoding='utf-8-sig')),desc.parent,out,kernel)

"""Compile material-color DAGs to closed GLSL expressions. No asset text is executable."""

from pathlib import Path
import numpy as np

def emit(programs,count):
    functions=[]
    for graph in programs:
        lines=[]
        for i,inst in enumerate(graph):
            op,*args=inst
            def ref(k):
                if type(k)!=int or not 0<=k<i:raise ValueError('graph backedge')
                return 'n'+str(k)
            if op=='constant':
                a=np.asarray(args,dtype='<f4')
                if a.shape!=(4,) or not np.isfinite(a).all():raise ValueError('graph constant')
                rhs='vec4('+','.join(repr(float(x)) for x in a)+')'
            elif op=='uv':rhs='vec4(uv,0.,1.)'
            elif op=='texture':
                k,coord,extension,linear,alpha=args
                if type(k)!=int or not 0<=k<count:raise ValueError('image slot')
                mode=['REPEAT','EXTEND','CLIP','MIRROR'].index(extension)
                rhs='textureAt(%du,%s.xy,%d,%s)'%(k,ref(coord),mode,'true' if linear else 'false')
                if alpha:rhs+=' .wwww'
            elif op=='mix':
                a,b,t,clamp=args
                factor=ref(t)+'.x'
                if clamp:factor='clamp('+factor+',0.,1.)'
                rhs='mix('+ref(a)+','+ref(b)+','+factor+')'
            elif op=='clip':rhs='clamp('+ref(args[0])+',0.,1.)'
            elif op in ('add','sub','mul'):
                a,b=map(ref,args)
                rhs=a+{'add':'+','sub':'-','mul':'*'}[op]+b
            elif op=='math':
                import scalar_nodes
                rhs=scalar_nodes.glsl(args[0],[ref(k) for k in args[1:]])
            elif op=='channel':
                rhs=ref(args[0])+'.'+('rgba'[['Red','Green','Blue','Alpha'].index(args[1])]*4)
            else:raise ValueError('unsupported instruction')
            lines.append('vec4 n%d=%s;'%(i,rhs))
        if not lines:raise ValueError('empty graph')
        functions.append('case %du:{%s return n%d.rgb;}'%(len(functions)+1,'\n'.join(lines),len(lines)-1))
    return (Path(__file__).with_name('texture.glsl').read_text(encoding='utf-8-sig')
            .replace('COLOR_FUNCTIONS','\n'.join(functions)))

class Baker:
    def __init__(self,root):
        self.root=root
        self.images={}
        self.programs=[]
        self.memo={}

    def compile(self,pin,graph):
        ops=[];seen={}
        def intern(inst):
            token=tuple(inst)
            if token not in seen:
                seen[token]=len(ops);ops.append(inst)
            return seen[token]
        groups=list(graph.groups)
        active=set()
        def visit(sock):
            key=(tuple(g.as_pointer() for g in groups),sock.as_pointer())
            if key in active:raise ValueError("texture cycle")
            active.add(key)
            try:return resolve(sock)
            finally:active.remove(key)
        def resolve(sock):
            if not sock.is_linked:
                val=sock.default_value
                return intern(['constant',*(list(val) if hasattr(val,'__len__') else [float(val)]*4)])
            src=sock.links[0].from_socket;n=src.node
            if n.mute:return visit(graph.bypass(src))
            if n.type=='GROUP':
                if any(g.node_tree==n.node_tree for g in groups):raise ValueError("recursive texture group")
                output=next(x for x in n.node_tree.nodes if x.type=='GROUP_OUTPUT' and x.is_active_output)
                groups.append(n)
                try:return visit(next(s for s in output.inputs if s.identifier==src.identifier))
                finally:groups.pop()
            if n.type=='GROUP_INPUT':
                parent=groups.pop()
                try:return visit(next(s for s in parent.inputs if s.identifier==src.identifier))
                finally:groups.append(parent)
            if n.type=='TEX_COORD' and src.name=='UV':return intern(['uv'])
            if n.type=='REROUTE':return visit(n.inputs[0])
            if n.type in ('RGB','VALUE'):
                x=src.default_value
                return intern(['constant',*(list(x) if n.type=='RGB' else [float(x)]*4)])
            if n.type=='TEX_IMAGE' and n.image:
                key=n.image.as_pointer()
                if key not in self.images:
                    i=len(self.images)
                    image=graph.images[key]
                    np.save(self.root/('texture%d.npy'%i),image,allow_pickle=False)
                    self.images[key]=i
                return intern(['texture',self.images[key],visit(n.inputs[0]) if n.inputs[0].is_linked else intern(['uv']),n.extension,n.interpolation=='Linear',src.name=='Alpha'])
            if n.type=='SEPARATE_COLOR' and n.mode=='RGB':
                return intern(['channel',visit(n.inputs[0]),src.name])
            if n.type=='MIX' and n.data_type in ('FLOAT','RGBA') and n.blend_type=='MIX':
                k=2 if n.data_type=='FLOAT' else 6
                r=intern(['mix',visit(n.inputs[k]),visit(n.inputs[k+1]),visit(n.inputs[0]),n.clamp_factor])
                return intern(['clip',r]) if n.clamp_result else r
            if n.type=='MATH':
                import scalar_nodes
                r=intern(['math',n.operation,*[visit(n.inputs[i]) for i in range(scalar_nodes.arity(n.operation))]])
                return intern(['clip',r]) if n.use_clamp else r
            raise NotImplementedError(n.type)
        if not pin.is_linked:return 0
        key=(tuple(g.as_pointer() for g in graph.groups),pin.as_pointer())
        if key in self.memo:return self.memo[key]
        try:root=visit(pin)
        except NotImplementedError:return 0
        if not any(i[0]=='texture' for i in ops):return 0
        if root!=len(ops)-1:raise ValueError('invalid graph root')
        if ops not in self.programs:self.programs.append(ops)
        self.memo[key]=self.programs.index(ops)+1
        return self.memo[key]

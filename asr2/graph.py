"""Offline, memoized evaluation of static Blender socket DAGs at mesh corners."""
import numpy as np
import math


class Graph:
    def __init__(self,mesh):
        self.mesh=mesh
        self.normal_map=None
        self.reset_storage()

    @staticmethod
    def bypass(src):
        pins=[link.from_socket for link in src.node.internal_links if link.to_socket==src]
        if len(pins)!=1:raise ValueError('ambiguous muted socket')
        return pins[0]

    def reset_storage(self):
        self.images={}
        self.active=set()
        self.image_deps=set()
        self.cache={}
        self.loop=None
        self.groups=[]

    def begin(self,loop):
        self.cache.clear()
        self.image_deps.clear()
        self.loop=loop

    def uv(self,name=None):
        if self.loop is None:raise ValueError('UV lookup requires mesh corner')
        layers=self.mesh.uv_layers
        layer=layers[name] if name else next((x for x in layers if x.active_render),None)
        if layer is None:raise ValueError('missing render UV')
        return np.array([*layer.data[self.loop].uv,0.])

    def read(self,pin):
        if not pin.is_linked:return pin.default_value
        src=pin.links[0].from_socket
        key=(tuple(x.as_pointer() for x in self.groups),src.as_pointer())
        if key in self.active:raise ValueError('cycle in socket graph')
        if key not in self.cache:
            self.active.add(key)
            try:self.cache[key]=self.output(src)
            finally:self.active.remove(key)
        if src.node.type=='TEX_IMAGE':self.image_deps.add(key)
        if key in self.image_deps:self.image_deps.update(self.active)
        x=self.cache[key]
        if pin.type=='RGBA' and np.isscalar(x):return [x,x,x,1.]
        if pin.type=='VALUE' and not np.isscalar(x):raise ValueError('explicit RGB to scalar conversion required')
        return x

    def inner(self,src):
        tree=src.node.node_tree
        if tree is None or any(x.node_tree==tree for x in self.groups):raise ValueError('recursive or missing group')
        out=next(n for n in tree.nodes if n.type=='GROUP_OUTPUT' and n.is_active_output)
        return next(p for p in out.inputs if p.identifier==src.identifier)

    def outer(self,src):
        return next(p for p in self.groups[-1].inputs if p.identifier==src.identifier)

    def shader(self,pin,compile_leaf,path=()):
        if not pin.is_linked:raise ValueError('unconnected shader')
        src=pin.links[0].from_socket
        n=src.node
        key=(tuple(x.as_pointer() for x in self.groups),src.as_pointer())
        if key in path:raise ValueError('shader cycle')
        def visit(p):return self.shader(p,compile_leaf,path+(key,))
        if n.type=='GROUP':
            inner=self.inner(src)
            self.groups.append(n)
            try:return visit(inner)
            finally:self.groups.pop()
        if n.type=='GROUP_INPUT':
            outer=self.outer(src)
            parent=self.groups.pop()
            try:return visit(outer)
            finally:self.groups.append(parent)
        if n.type=='REROUTE':return visit(n.inputs[0])
        if n.mute:return visit(self.bypass(src))
        if n.type in ('ADD_SHADER','MIX_SHADER'):
            mix=n.type=='MIX_SHADER'
            f=float(np.clip(self.read(n.inputs[0]),0,1)) if mix else 1.
            factors=[1.-f if mix else 1.,f]
            return [(scale*w,leaf) for i,scale in enumerate(factors)
                    for w,leaf in visit(n.inputs[i+int(mix)])]
        return [(1.,compile_leaf(n))]

    def output(self,src):
        n=src.node
        if n.mute:return self.read(self.bypass(src))
        def val(k):return self.read(n.inputs[k])
        op=n.type
        if op=='GROUP':
            p=self.inner(src)
            self.groups.append(n)
            try:return self.read(p)
            finally:self.groups.pop()
        if op=='GROUP_INPUT':
            p=self.outer(src)
            parent=self.groups.pop()
            try:return self.read(p)
            finally:self.groups.append(parent)
        if op=='VECTOR_MATH':
            a=np.asarray(val(0));b=np.asarray(val(1))
            ops={'ADD':lambda:a+b,'SUBTRACT':lambda:a-b,'MULTIPLY':lambda:a*b,
                 'DIVIDE':lambda:np.divide(a,b,out=np.zeros_like(a,dtype=float),where=b!=0),
                 'SCALE':lambda:a*val(3),'DOT_PRODUCT':lambda:float(a@b),'CROSS_PRODUCT':lambda:np.cross(a,b),
                 'LENGTH':lambda:float(np.linalg.norm(a)),'NORMALIZE':lambda:a/np.linalg.norm(a) if a.any() else a,
                 'DISTANCE':lambda:float(np.linalg.norm(a-b)),'ABSOLUTE':lambda:abs(a)}
            if n.operation not in ops:raise ValueError(n.operation)
            return ops[n.operation]()
        if op=='COMBXYZ':return np.array([val(i) for i in range(3)])
        if op=='SEPXYZ':return val(0)['XYZ'.index(src.name)]
        if op=='MAPPING':
            from mathutils import Euler
            v=np.asarray(val(0));pos=np.asarray(val(1));scale=np.asarray(val(3))
            rot=np.asarray(Euler(tuple(val(2)),'XYZ').to_matrix())
            if n.vector_type=='POINT':return rot@(v*scale)+pos
            if n.vector_type=='VECTOR':return rot@(v*scale)
            if n.vector_type=='TEXTURE' and scale.all():return (rot.T@(v-pos))/scale
            raise ValueError('unsupported mapping')
        if op=='REROUTE':return val(0)
        if op in ('VALUE','RGB'):return src.default_value
        if op=='UVMAP':return self.uv(n.uv_map)
        if op=='TEX_COORD' and src.name=='UV':return self.uv()
        if op=='TEX_IMAGE':
            im=n.image
            if not im or im.source not in ('FILE','GENERATED') or n.projection!='FLAT':raise ValueError('unsupported image source')
            if im.channels!=4 or n.interpolation not in ('Linear','Closest'):raise ValueError('require RGBA linear or nearest lookup')
            key=im.as_pointer()
            w,h=im.size
            if not w or not h:raise ValueError('image missing')
            if key not in self.images:
                pixels=np.empty(w*h*4,np.float32)
                im.pixels.foreach_get(pixels)
                self.images[key]=pixels.reshape(h,w,4)
            uv=val(0) if n.inputs[0].is_linked else self.uv()
            x,y=uv[0]*w-.5,uv[1]*h-.5
            def index(i,size):
                if n.extension=='REPEAT':return i%size
                if n.extension=='MIRROR':
                    q=i%(2*size)
                    return min(q,2*size-1-q)
                if n.extension in ('EXTEND','CLIP'):return max(0,min(size-1,i))
                raise ValueError(n.extension)
            def sample(i,j):
                if n.extension=='CLIP' and not (0<=i<w and 0<=j<h):return np.zeros(4)
                return self.images[key][index(j,h),index(i,w)]
            if n.interpolation=='Closest':c=sample(math.floor(x+.5),math.floor(y+.5))
            else:
                i,j=math.floor(x),math.floor(y)
                u,v=x-i,y-j
                c=(1-v)*((1-u)*sample(i,j)+u*sample(i+1,j))+v*((1-u)*sample(i,j+1)+u*sample(i+1,j+1))
            return float(c[3]) if src.name=='Alpha' else c
        if op=='VALTORGB':
            c=n.color_ramp.evaluate(val(0))
            return c[3] if src.name=='Alpha' else c
        if op=='SEPARATE_COLOR' and n.mode=='RGB':return val(0)[['Red','Green','Blue'].index(src.name)]
        if op=='COMBINE_COLOR' and n.mode=='RGB':return [val(0),val(1),val(2),1.]
        if op=='MATH':
            import scalar_nodes as scalar
            x=float(scalar.ops[n.operation][1](*(float(val(i)) for i in range(scalar.arity(n.operation)))))
            return min(1,max(0,x)) if n.use_clamp else x
        if op=='MIX' and n.data_type in ('FLOAT','RGBA') and n.blend_type=='MIX':
            k=2 if n.data_type=='FLOAT' else 6
            f=val(0)
            if n.clamp_factor:f=np.clip(f,0,1)
            x=(1-f)*np.asarray(val(k))+f*np.asarray(val(k+1))
            if n.clamp_result:x=np.clip(x,0,1)
            return float(x) if k==2 else x
        raise ValueError('unlowered output '+op+'.'+src.name)

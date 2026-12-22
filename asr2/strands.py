"""Parallel transport of native open polyline strands into stable indexed tubes."""
import math
from mathutils import Quaternion

def append(obj,region,sides,compile_material,materials,xyz,nor,ids,regions,axis,faces,correspondence,profile):
    if type(sides)!=int or sides<3:raise ValueError('asset must specify strandSides >= 3')
    data=obj.data
    mat=obj.matrix_world
    rotation=mat.to_3x3()
    normal=rotation.inverted().transposed()
    attrs=data.attributes
    slots={}
    def attr(key,i,default):
        return attrs[key].data[i].value if key in attrs else default
    if 'radius' not in attrs:raise ValueError('missing strand radius')
    for i,curve in enumerate(data.curves):
        if attr('cyclic',i,False) or attr('curve_type',i,1)!=1:raise ValueError('need evaluated open polyline curves')
        k=int(attr('material_index',i,0))
        if k not in slots:
            material=compile_material(obj.material_slots[k].material)
            if material['closure'] not in ('chiang','huang'):raise ValueError('expected Chiang hair')
            slots[k]=len(materials)
            materials.append(material)
        if 'strand_random' not in attrs and (materials[slots[k]]['layers'][1][0] or (materials[slots[k]]['layers'][2][3]==1 and materials[slots[k]]['layers'][2][2])):
            raise ValueError('export strand_random on curve domain')
        rand=attr('strand_random',i,0.)
        points=list(curve.points)
        if len(points)<2:raise ValueError('short strand')
        last=None
        for j,pt in enumerate(points):
            direction=(points[min(j+1,len(points)-1)].position-points[max(0,j-1)].position).normalized()
            if not direction.length or pt.radius<=0:raise ValueError('degenerate strand segment or radius')
            if last is None:radial=direction.orthogonal().normalized()
            else:radial=(last.rotation_difference(direction)@radial).normalized()
            last=direction
            T=(rotation@direction).normalized()
            start=len(xyz)
            for s in range(sides):
                r=Quaternion(direction,math.tau*s/sides)@radial
                xyz.append(tuple(mat@(pt.position+pt.radius*r)))
                nor.append(tuple((normal@r).normalized()))
                ids.append(slots[k]);regions.append(region+i);axis.append([*T,rand])
                major=rotation@radial
                profile.append([*major.normalized(),pt.radius*major.length])
                correspondence.append((obj.name,i,j,s,k))
                if j:
                    a=start+s;b=start+(s+1)%sides
                    for tri in ([a-sides,b-sides,a],[a,b-sides,b]):
                        faces.append(tri[::-1] if rotation.determinant()<0 else tri)

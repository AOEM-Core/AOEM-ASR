from portable import compile_program, Path, json
import sys
m=json.loads(Path(__file__).with_name('compile_limits.json').read_text())
limits={k:m[v] for k,v in dict(max_volume_bounce="volume_bounces",transparent_max_bounce='transparent_max_bounces',max_bounce='max_bounces',min_bounce='min_light_bounces',max_diffuse_bounce='diffuse_bounces',max_glossy_bounce='glossy_bounces',max_transmission_bounce='transmission_bounces').items()}
out=Path(sys.argv[2]);out.mkdir()
limits["max_components"]=2
limits["max_volume_bounce"]=limits["max_bounce"]
import huang
huang.tables()
huang.film()
import scalar_nodes
expressions=[['uv'],['texture',0,0,'REPEAT',True,False]]
for name in scalar_nodes.ops:
    expressions.append(['math',name,*([len(expressions)-1]*scalar_nodes.arity(name))])
import textures
for name in textures.VECTOR:
    expressions.append(['vector',name,len(expressions)-1,0])
expressions.append(['combine',0,1,len(expressions)-1])
for mode in ('POINT','VECTOR','TEXTURE'):
    expressions.append(['mapping',mode,len(expressions)-1,0,1,1])
for mode in ('LINEAR','EASE','CONSTANT'):
    expressions.append(['ramp',len(expressions)-1,mode,False,[(0.,0),(1.,1)]])
rows=compile_program(Path(sys.argv[1]),limits,{0,1,2,3,4,5,6},out,media=[dict(lower=[-1]*3,upper=[1]*3,absorption=[0]*3,scattering=[1]*3,emission=[1]*3,anisotropy=0)],programs=[expressions],textures=1)
rows.tofile(out/'states.bin')

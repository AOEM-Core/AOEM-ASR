"""Validate the private PNGs before writing the interactive comparison."""
from compile_b import p3,studio,read,digest,here,sys,json

if not __debug__:raise RuntimeError()
scene,bench=sys.argv[1:]
review=studio/'Review/YA-001/Private/v009/ASR'/scene
report=read(p3/bench/'scores.json')
assert len(report['rows'])==27 and len(report['noise'])==5
for i in range(27):
    src=review/f'b{i}.png'
    assert digest(src)==read(p3/scene/f'b{i}.json')['png_sha256']
    for file in [src]+[review/bench/f'{key}_b{i}.png' for key in ('exp','eye','auto','physical')]:
        with file.open('rb') as f:
            assert f.read(24)[16:]==bytes.fromhex('0000078000000438')
report['folder']=bench
with (review/(bench+'.html')).open('x',encoding='utf8') as f:
    f.write((here/'review.html').read_text('utf8').replace('PAYLOAD',json.dumps(report,allow_nan=False)))
print('135 images checked')

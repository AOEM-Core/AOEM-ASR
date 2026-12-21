"""Private comparison page and anonymized statistics."""
from pathlib import Path
import json,sys,os,hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
studio=Path(os.environ['ASR_STUDIO_ROOT'])
p=studio/'Scratch/YA-001/v009/ASR/P03'
args=sys.argv[1:]
scene,asset,bench=args
private=studio/'Review/YA-001/Private/v009/ASR'/scene


def read(file):
    return json.loads(file.read_text('utf8'))


def image(path):
    with path.open('rb') as fp:
        assert fp.read(8)==bytes.fromhex('89504e470d0a1a0a')
        fp.seek(16)
        assert fp.read(8)==bytes.fromhex('0000078000000438')


if not __debug__:raise RuntimeError()
d=read(p/bench/'scores.json')
meta=read(p/'Compiler'/asset/'meta.json')
assert len(d['frames'])==9 and meta['source']==read(p/scene/'plan.json')['source_sha256']
assert all(len(frame)==6 for frame in d['frames'])
scene_file=p/'Compiler'/asset/'face.bin'
with scene_file.open('rb') as buf:
    assert hashlib.file_digest(buf,'sha256').hexdigest()==meta['hash']
geo=np.memmap(scene_file,'<f4','r',offset=(1028+8*meta['N'])*16,shape=(9,meta['N'],4))
assert read(p/scene/'complete.json')==dict(count=17,source_unchanged=True)
for i in range(9):
    tag=f'b{i}'
    r=read(p/scene/(tag+'.json'))
    t=i/8
    assert np.allclose([r['fraction'],r['yaw'],r['lighting'],r['gain']],
                       [t,10-19*t,-19*np.cos(4.5*t),.94+.19*np.cos(5*t)])
    assert np.array_equal(geo[i,:,:3],np.load(p/scene/(tag+'.npy'))[:,:3])
    image(private/(tag+'.png'))
    with (private/(tag+'.png')).open('rb') as fp:
        assert hashlib.file_digest(fp,'sha256').hexdigest()==read(p/scene/(tag+'.json'))['png_sha256']
    for n in d['timing']:
        image(private/bench/(n+'_'+tag+'.png'))
for n,t in d['timing'].items():
    rows=[a[n] for a in d['frames']]
    result={k:np.mean([r[k] for r in rows if k in r]) for k in rows[-1]}
    print(n,*[round(q,4) for q in t['cpu']+t['gpu']],{k:round(float(q),6) for k,q in result.items()})
print('allocation',d['allocations'],'init',d['init_ms'],'asset',meta['upload'],'vertices',meta['N'])
d['folder']=bench
html=(HERE/'review.html').read_text('utf8')
assert html.count('PAYLOAD')==1
with (private/(bench+'.html')).open('x',encoding='utf8') as file:
    file.write(html.replace('PAYLOAD',json.dumps(d,allow_nan=False)))

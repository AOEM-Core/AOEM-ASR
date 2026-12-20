from pathlib import Path
import sys,json
root,review=map(Path,sys.argv[1:])
def load(key):
    return json.loads((root/key/'scores.json').read_text(encoding='utf8'))['rows']
def trim(r):
    return {k:r[k] for k in ('name','folder','split','fraction','start','end','yaw','light','asr','simple','geom_max_mm')}
old={r['name']:trim(r) for r in load('Score02')}
new=[trim(r) for r in load('Score04')]
assert len(new)==159 and len(old)==147
for r in new:
    name=r['name']
    def check(p):
        with p.open('rb') as f: sig=f.read(25)
        assert sig[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(sig[16:20],'big')==640 and int.from_bytes(sig[20:24],'big')==480 and sig[24]==16,p
    check(review.parent/r['folder']/(name+'.png'))
    check(review/'Score04'/(name+'.png'))
    if name in old:
        r['original']=old[name]
        check(review/'Score02'/(name+'.png'))
    else:assert r['folder']=='Hold02'
html=Path(__file__).with_name('review.html').read_text(encoding='utf8')
html=html.replace('/*DATA*/',json.dumps(new,separators=(',',':'),allow_nan=False)).replace('/*SCORE*/','Score04')
with (review/'index.html').open('x',encoding='utf8') as f:f.write(html)
print(len(new),'reference pairs,',len(old),'comparisons')

"""Offline side-by-side inspection. Load unchanged display files from the private review directory."""
from common_i import *


def build():
    root = studio/'Review/YA-001/Private/v009/ASR/Blind03I'
    jobs = read(BLIND/'plan.json')['tasks']
    report = read(p3/'Show03I/scores.json')
    lock = read(I/'lock.json')
    assert report['lock']==digest(I/'lock.json')
    shown = report['shown']
    for tag,*_ in jobs:
        for prefix in ['']+['Show03I/'+n+'_' for n in shown]:
            assert (root/(prefix+tag+'.png')).is_file()
    payload = dict(jobs=jobs, scores=report['result'], checks=report['quality'],
                   auto=lock['policy']['automatic'], deploy=lock['policy']['deploy'],
                   series={n:read(I/('blind_'+n+'.json')) for n in shown}, shown=shown)
    page = (SRC/'review_i.html').read_text(encoding='utf8')
    with (root/'index.html').open('x',encoding='utf8') as f:
        f.write(page.replace('PAYLOAD',json.dumps(payload,allow_nan=False)))
    print('Review', len(jobs)*(len(shown)+1), 'images', shown)


if __name__ == '__main__':
    build()

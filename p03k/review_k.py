"""Build the private P03K viewer after scoring and the separate image audit."""
from pathlib import Path
import json
import math

HERE=Path(__file__).resolve().parent


def validate(segments,picks,names):
    assert len(segments)==len(picks)==8 and len(names)==13
    for row,pick in zip(segments,picks,strict=True):
        assert row['pick']==pick and row['raw'] in ('exp','field1')
        assert isinstance(row['reject'],bool)
        assert math.isfinite(row['pred'])
        scores=row['scores']
        assert set(scores)==set(names) and all(math.isfinite(v) for v in scores.values())
        best=min(scores.values())
        assert math.isclose(scores[row['winner']],best,abs_tol=1.e-10)
        assert math.isclose(row['regret'],100*(scores[pick]-best),abs_tol=1.e-8)
        assert math.isclose(row['actual'],100*(scores['field1']-scores['exp']),abs_tol=1.e-8)
        assert set(row['fp']).isdisjoint(row['fn'])
        assert (set(row['fp'])|set(row['fn']))<=set(names)-{'p03'}
        for series in ('truth','direction'):
            signs=row[series]
            assert len(signs)==15 and set(signs)<={-1,0,1}


def build():
    from package_k import K,B,SHOW,PROGRAMS,check,digest,read,verify_inputs
    from common_i import names,studio
    root=studio/'Review/YA-001/Private/v009/ASR'/B.name
    segments=read(K/'review.json')['segments']
    validate(segments,verify_inputs(),names)
    tasks=check(B)
    lock=digest(K/'decision.json')
    assert read(SHOW/'scores.json')['decision']==lock
    assert len(tasks)==len(segments)*16
    for tag,*_ in tasks:
        assert tag.isalnum()
        assert digest(root/(tag+'.png'))==read(B/(tag+'.json'))['png_sha256']
        for n in PROGRAMS:
            path=root/SHOW.name/(n+'_'+tag+'.png')
            with path.open('rb') as f:
                assert f.read(8)==b'\x89PNG\r\n\x1a\n'
                f.seek(16)
                assert f.read(8)==b'\0\0\x02\x80\0\0\x01\xe0'
    payload=dict(segments=segments,tasks=tasks,programs=PROGRAMS,lock=lock)
    html=(HERE/'review_k.html').read_text('utf8')
    assert html.count('PAYLOAD')==1
    obj=json.dumps(payload,allow_nan=False).replace('<',r'\u003c')
    with (root/'index.html').open('x',encoding='utf8') as f:
        f.write(html.replace('PAYLOAD',obj))
    print('verified review files',len(tasks)*(1+len(PROGRAMS)))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    build()

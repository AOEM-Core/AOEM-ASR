"""Run original resident player unchanged, with separate offline picture export."""
import sys,json,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import k,L,B,check,report,ROOT
from replay import results
import package_k as pack
from package_i import measured
from review_k import validate
from common_i import studio

SHOW=k.p3/'Show03L'


def bench():
    for n in pack.PROGRAMS:
        pack.audit_player(n)
        root=k.K/('Player_'+n)
        raw=subprocess.check_output([sys.executable,'-I','-S','-B',str(root/'player.py'),
                                     '--aa','--check','--frames','1110'],cwd=root)
        r=json.loads(raw)
        assert r['diagnostic']==k.read(root/'manifest.json')['checks']['1']
        assert (r['control_B'],r['readbacks'],r['samples'])==(64,0,1110)
        dev=measured(n,True)
        assert dev['readbacks']==0
        print('L',n,dev['p95_ms'],r['p95'],flush=True)
        k.store(L/(n+'_runtime.json'),dict(reload=r,device=dev))


def quality():
    rows={}
    for n in pack.PROGRAMS:
        rows[n]=k.read(L/(n+'_images.json'))
        assert [s['name'] for s in rows[n]]==[j[0] for j in check(B)]
        assert pack.quality(rows[n])==k.read(SHOW/'scores.json')['quality'][n]
    picks=report('L-before')['picks']
    print('offline',pack.quality([rows[picks[i//16]][i] for i in range(128)]))


def review():
    quality()
    root=studio/'Review/YA-001/Private/v009/ASR'/B.name
    tasks=check(B)
    d=report('L-before')
    segments=results(d,report('L-held'))
    validate(segments,d['picks'],k.names)
    assert k.read(SHOW/'scores.json')['decision']==d['decision']
    for tag,*_ in tasks:
        assert k.digest(root/(tag+'.png'))==k.read(B/(tag+'.json'))['png_sha256']
        for n in pack.PROGRAMS:
            with (root/SHOW.name/(n+'_'+tag+'.png')).open('rb') as fp:
                assert fp.read(8)==bytes.fromhex('89504e470d0a1a0a')
                fp.seek(16)
                assert fp.read(8)==bytes.fromhex('00000280000001e0')
    payload=dict(segments=segments,tasks=tasks,programs=pack.PROGRAMS,lock=d['decision'])
    html=(ROOT/'p03k/review_k.html').read_text('utf8')
    html=html.replace('P03K','P03L').replace('Show03K','Show03L').replace('[0,4].includes(i)','i%2===0')
    html=html.replace('每段只选一次。','相邻两段同相位，先中速后快速。预警使用直接预测。')
    html=html.replace('证据不足','预计改选代价更高')
    assert html.count('PAYLOAD')==1
    with (root/'index.html').open('x',encoding='utf8') as fp:
        fp.write(html.replace('PAYLOAD',json.dumps(payload,allow_nan=False).replace('<',r'\u003c')))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    if sys.argv[1]=='bench':
        bench()
    elif sys.argv[1]=='paint':
        pack.K,pack.B,pack.SHOW,pack.check=L,B,SHOW,check
        pack.paint()
        quality()
    elif sys.argv[1]=='review':
        review()
    else:
        raise ValueError(sys.argv[1])

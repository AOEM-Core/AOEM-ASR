"""Export only group averages and cost counts. No poses, frames, shaders or fitted parameters."""
from common_i import *
from replay_i import replay, ENV, LABELS
from metrics_i import totals


def reduce_dev(r):
    rows = []
    for phase in (0,1):
        for e in ENV:
            subset = [totals(dict(z,gpu=r['gpu'])) for k,batch in r['pairs'].items()
                      if k.startswith(e) for z in batch[phase::2]]
            rows.append(np.mean(subset,0).tolist())
    return rows+[totals(dict(r['tracks'][s],gpu=r['gpu'])).tolist() for s in 'jk']


def export(dev_only,rapid=False):
    locked = read(I/'lock.json')['policy']
    out = dict(format='asr.p03i.groups/1', lock=digest(I/'lock.json'), columns=LABELS,
               costs=locked['costs'], dev={n:reduce_dev(read(I/(n+'.json'))) for n in names},
               rankings=locked['rankings'], decisions=[locked['automatic'],locked['deploy']],
               theta=locked['cv'][0]['theta'])
    if not dev_only:
        stats = read(p3/'Show03I/scores.json')
        assert stats['lock']==out['lock']
        out['held'] = {n:{s:totals(v).tolist() for s,v in read(I/('blind_'+n+'.json')).items()} for n in names}
        out['regrets'] = {k:v['mean_regret'] for k,v in stats['result']['policies'].items()}
    pol,res = replay(out)
    for a,b in zip(pol['cv'],locked['cv']):
        assert a['theta']==b['theta'] and a['picks']==b['picks']
        assert abs(a['objective']-b['objective'])<1e-12
    for n,s in pol['scores'].items():
        assert abs(s['risk']-locked['scores'][n]['risk'])<1e-12
        assert s['alert']==locked['scores'][n]['alert']
    if res:
        assert res['all_alerts']==stats['result']['all_alerts']
    if rapid:
        from replication import summary
        assert not dev_only
        extra = read(I/'Rapid03I/scores.json')
        assert extra['bind']==digest(I/'Rapid03I_bind.json')
        assert read(I/'Rapid03I_bind.json')['lock']==out['lock']
        assert summary(out,extra['rapid'])==extra['result']
        out['rapid']=extra['rapid']
    print(json.dumps(out,allow_nan=False,indent=1))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    export('--development' in sys.argv, '--rapid' in sys.argv)

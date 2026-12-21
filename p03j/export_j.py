"""Allowlisted numeric summaries for independent CPU replay. Never publish image or asset data."""
from local_j import J,D,B,read,digest,names,np
from freeze_j import stats
from metrics_j import compare
import json,sys


def export(final):
    p=read(J/'decision.json')
    lock=read(J/'lock.json')
    assert p['lock']==digest(J/'lock.json') and p['controls']==digest(J/'controls.json')
    assert lock['files']['training.json']==digest(J/'training.json')
    data=dict(format='asr.p03j.groups/1',lock=p['lock'],decision=digest(J/'decision.json'),
              transfer=lock['files']['Transfer/lock.json'],training=read(J/'training.json'),
              features=[r['x'] for r in p['features']],old=lock['old'],theta=lock['cv'][0]['theta'],
              picks=p['picks'],alarms=[r['alerts'] for r in p['selection']['conditional']],
              fit_ms=lock['fit_ms'],batch_ms=p['batch_ms'])
    if final:
        raw={n:read(J/B.name/(n+'.json')) for n in names}
        data['held']=[{n:stats(raw[n]['b'+str(i)],n) for n in names} for i in range(6)]
        r=compare(p['selection'],lock['old'],data['held'])
        data['regret']={n:v['avg'] for n,v in r['strategies'].items()}
    return data


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(export('--final' in sys.argv),allow_nan=False,indent=1))

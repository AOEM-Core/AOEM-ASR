"""Write an offline private comparison page from the measured programs and existing PNG files."""
from package_j import programs
from common_i import studio
from export_j import export
from metrics_j import compare
from local_j import B,J,HERE,check,read,digest
import json


def build():
    root=studio/'Review/YA-001/Private/v009/ASR/Blind03J'
    data=export(True)
    sel=read(J/'decision.json')['selection']
    metrics=compare(sel,data['old'],data['held'])
    tasks=check(B)
    names=programs()
    for row in tasks:
        for prefix in ['']+['Show03J/'+n+'_' for n in names]:
            assert (root/(prefix+row[0]+'.png')).stat().st_size>0
    info=dict(tasks=tasks,names=names,stats=metrics,choices=sel['conditional'],
              lock=digest(J/'decision.json'))
    html=(HERE/'review_j.html').read_text('utf8')
    with (root/'index.html').open('x',encoding='utf8') as f:
        f.write(html.replace('PAYLOAD',json.dumps(info,allow_nan=False)))
    print('verified review files',len(tasks)*(len(names)+1))


if __name__=='__main__':
    build()

"""Assemble a local-only review, without embedding any reference in the deployable assets."""
from common import *
import statistics
def run():
    folder=x/'BlindScores01'
    scores=read(folder/'scores.json')
    stage=x/'Select01'
    lock=read(stage/'lock.json')
    assert scores['lock']==digest(stage/'lock.json')
    group=scores['reference']
    dest=studio/'Review/YA-001/Private/v009/ASR'/group
    edge=read(x/'Centroid01/scores.json')
    views=['p03',lock['search'],'p03_centroid',lock['search']+'_centroid']
    summary={**scores['summary'],**edge['summary']}
    metrics={n:v['metrics'] for n,v in summary.items()}
    jobs=read(x/'Pool01/programs.json')
    table=sorted([dict(name=k,terms=jobs[k]['terms'],params=jobs[k]['params'],bytes=jobs[k]['size'],
                       p95=v['p95'],q=v['quality'],score=v['objective'],rejects=v['rejects'])
                  for k,v in lock['table'].items()],key=lambda v:v['score'])
    for row in scores['tests']:
        name=row['name']
        row['files']=[name+'.png']+[(edge['show'] if v.endswith('_centroid') else scores['show'])+'/'+v+'_'+name+'.png' for v in views]
        for n in row['files']:assert (dest/n).is_file()
    html=(src/'review.html').read_text(encoding='utf8')
    content=json.dumps(dict(tests=scores['tests'],table=table,metrics=metrics,views=views,search=lock['search'],
                        top=lock['top'],lock=scores['lock']),ensure_ascii=False).replace('<',r'\u003c')
    with (dest/'index.html').open('x',encoding='utf8') as f:f.write(html.replace('/*DATA*/null',content))
    print(dest, len(table),len(scores['tests']))
if __name__=='__main__':run()

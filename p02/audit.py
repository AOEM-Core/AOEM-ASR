"""Collect the local evidence without distributing any source assets, device UUIDs or payloads."""
import sys,json,hashlib
from pathlib import Path
def get(path):return json.loads(path.read_text(encoding='utf8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main(root,out):
    data={}
    final=get(root/'Score04/scores.json')
    compare=get(root/'Score02/scores.json')
    base=get(root/'Score01/scores.json')
    assert [len(p['rows']) for p in (base,compare,final)]==[147,147,159]
    rig=get(root/'Rig02/rig.json')
    mesh=get(root/'Surface01/asset.json')
    assert len(rig['checks'])==165 and len(rig['routes'])==15 and rig['unchanged']
    for folder in final['cycles']:
        assert get(root/folder/'complete.json')['source_unchanged']
        assert get(root/folder/'plan.json')['source_sha256']==rig['source_sha256']==mesh['source_sha256']
    assert len({r['name'] for r in final['rows']})==159
    assert set(range(12,18))=={r['start'] for r in final['rows'] if r['split']=='novelViewLight'}
    assert len({tuple(sorted([r['start'],r['end']])) for r in final['rows'] if r['fraction']})==15
    assert all(r['asr']['negative']==0 for r in final['rows'])
    reverse=get(root/'Check01/reverse.json')
    assert reverse['exact_reverse_frames']==180 and reverse['light_wrap']
    data.update(anchors=6,shape_states=rig['states'],rig_checks=len(rig['checks']),
        rig_check_max_mm=max(r['max_mm'] for r in rig['checks']),reverse_frames=reverse['exact_reverse_frames'],
        reference=final['cycles'],surface={k:mesh[k] for k in ['vertices','rank','log_energy','source_sha256']},
        geometry_before_max=base['summary']['all']['worst_geometry_mm'],two_anchor=compare['summary'],
        six_anchor=final['summary'],validation_readback=final['validation_readback_bytes'],
        live_mean_abs=sum(r['live_mae'] for r in final['rows'])/len(final['rows']))
    data['matched']={}
    for group in ('all','viewL','viewR','loop','joint','light','offgrid','moving','extra'):
        variants=[]
        for result in (compare,final):
            rows=[r for r in result['rows'] if (r['split']==group or group=='all') and r['folder']!='Hold02']
            variants.append({k:sum(r['asr'][k] for r in rows)/len(rows) for k in ['skin','lip','corner','edge']})
        data['matched'][group]=variants
    data['performance']=[]
    for name in ['Final01','Final02','Final03']:
        f=root/name; b=get(f/'bench.json')
        for file,h in b['files'].items():
            if file=='evaluate.py':continue # Holdout geometry lookup corrected after timing.
            assert sha(Path(__file__).with_name(file))==h,file
        for file,h in final['files'].items():assert sha(Path(__file__).with_name(file))==h,file
        assert b['rig']==sha(root/'Rig02/rig.json') and b['anchors']==sha(root/'Anchor01/anchors.json')
        assert b['vk']==final['vk']==reverse['vk']
        for op in ['precompute','live']:
            record=b[op];p=record['prepare'];result=record['example' if op=='live' else 'execute']
            assert p['backend_requested']=='auto' and p['backend_used']==result['backend_used']=='cuda'
            assert result['device_uuid']==b['vk']['device_uuid']==p['device_uuid']
            assert p['plan_id']==result['plan_id']==record['release']['plan_id']
            assert result['plan_reused'] and record['release']['released'] and not result['intermediate_host_transfer_bytes']
        v={k:b[k] for k in ('load_ms','project_ms','init_vk_ms','before','ready','after')}
        for key in ['resident','simple','live']:
            d=get(f/(key+'.json'))
            samples=d['samples'][d['warmup']:]
            assert len(samples)==(222 if key=='live' else 444) and d['pixel_readback_bytes']==0
            v[key]=d['quantiles']['ms']
            if key=='live':
                assert all(s['read']==s['upload']==32 for s in samples)
                assert [s['sequence'] for s in d['samples']]==list(range(2,len(d['samples'])+2))
                v['slowest_live']=max(samples,key=lambda row:row['ms'])
                v['wire_request_range']=[min(d['request_bytes'][1:-1]),max(d['request_bytes'][1:-1])]
        data['performance'].append(v)
    data['graphics']={k:v for k,v in final['vk'].items() if k!='device_uuid'}
    data['compute']={k:final['precompute']['execute'][k] for k in ['backend_used','input_upload_bytes','final_readback_bytes','resident_bytes','shape','plan_reused']}
    data['live']={k:b['live']['example'][k] for k in data['compute']}
    data['source_files']=final['files']
    with out.open('x',encoding='utf8') as file:
        json.dump(data,file,indent=2,allow_nan=False)
    print('Verified',len(final['rows']),'frames, 3 timing runs, 15 transitions and 180 reverse comparisons')
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

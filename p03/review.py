"""Assemble a self-contained local comparison index. Images stay under the private review root."""
from pathlib import Path
import sys,json,struct
from summary import summarize

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def image(path):
    with path.open('rb') as f:s=f.read(25)
    assert s[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIB',s[16:])==(640,480,16),path

def main(root,review,name,primary,locked):
    assert name.isalnum()
    out=review/name
    assert not out.exists()
    rows=[];same=None
    for folder,run in [('Light03',primary),('Unseen03',locked)]:
        assert run.isalnum()
        doc=load(root/run/'scores.json')
        identity=(doc['fit'],doc['graphics']['build_sha256'])
        if same:assert same==identity
        same=identity
        for r in doc['rows']:
            n=r['name']
            assert n.replace('-','').replace('_','').isalnum()
            image(review/folder/(n+'.png'))
            spec=r['split'] in ('view','power','cross','stress','azimuth')
            for suffix in ['','_old']+(['_spec','_spec_ref'] if spec else []):
                image(review/folder/run/(n+suffix+'.png'))
            rows.append(dict(r,folder=folder,test=run,spec=spec))
    assert len(rows)==len({r['name'] for r in rows})==122
    stats=summarize(rows)
    assert [stats[k]['n'] for k in ['motion','cross','power','view','seal','azimuth','stress']]==[48,12,6,5,15,12,24]
    fields=('name','folder','test','spec','split','i','j','t','yaw','phi','gain','p02_roi','p03_roi','p03_lip','gloss','open_intersection','open_union')
    data=[{k:r[k] for k in fields} for r in rows]
    template=Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    html=template.replace('__DATA__',json.dumps(data,separators=(',',':'),allow_nan=False))
    out.mkdir()
    with (out/'index.html').open('x',encoding='utf8') as f:f.write(html)
    with (out/'summary.json').open('x',encoding='utf8') as f:json.dump(stats,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(len(rows),'frames + associated PNGs verified',out)
if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])

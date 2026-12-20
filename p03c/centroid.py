"""Exploratory post-lock AA comparison. Never replace the frozen results with these scores."""
from tournament import *
from search import compile_shader
def run(trial,show,group):
    out=checked_dir(x/trial)
    previews=checked_dir(p3/show)
    blind=read(x/group/'scores.json')
    tests=[inputs(p3/blind['reference'],r) for r in blind['tests']]
    lock=read(x/'Select01/lock.json')
    assert digest(x/'Select01/lock.json')==blind['lock']
    frag=(repo/'p02/surface.frag').read_text(encoding='utf8')
    assert 'in vec4 pixel' in frag
    compile_shader(frag.replace('in vec4 pixel','centroid in vec4 pixel'),out/'centroid.frag')
    summary={}
    for n,root in [(lock['top'],x/'Release01'),(lock['search'],x/'Release02')]:
        name=n+'_centroid'
        pkg=read(root/'manifest.json')
        for f,h in pkg['files'].items():assert digest(root/f)==h
        with Player(read(root/'controls.json'),(root/'scene.bin').read_bytes(),root/'msaa.dll',
                    (root/'vert.spv').read_bytes(),(out/'centroid.spv').read_bytes()) as player:
            timing_rows=[timing(player,444,74) for _ in range(3)]
            for rec in timing_rows:rec.pop('raw')
            dest=checked_dir(out/name)
            rows=compare(player,tests,dest)
            for file in dest.glob('*.exr'):file.rename(previews/(name+'_'+file.name))
            store(out/(name+'.json'),rows)
            summary[name]=dict(negative=sum(r['negative'] for r in rows),empty=sum(r['empty'] for r in rows),
                               metrics=avg(rows),timing=timing_rows,checks=fingerprint(player))
            print(name,summary[name]['negative'],summary[name]['empty'],avg(rows),flush=True)
    info=dict(summary=summary,show=show,spv=digest(out/'centroid.spv'),diagnostic_only=True)
    store(out/'scores.json',info)
    store(previews/'scores.json',info)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run(*sys.argv[1:])

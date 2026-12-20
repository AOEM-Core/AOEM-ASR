from common_f import *
E=F
def package():
    lock=read(E/'lock.json')
    n=lock['top']
    root=checked_dir(E/'Candidate')
    buf=data(n)
    assert [sha(buf),digest(E/n/'vert.spv')]==lock['programs'][n]
    (root/'scene.bin').write_bytes(buf)
    store(root/'controls.json',dict(meta,scene_sha256=sha(buf)))
    for name in ['draw.dll','frag.spv']:shutil.copyfile(base/name,root/name)
    for a,b in [('vert.vert','formula.vert'),('vert.spv','vert.spv')]:shutil.copyfile(E/n/a,root/b)
    # This candidate is validated for single sampling only.
    s=(base/'player.py').read_text().replace("a.add_argument('--aa',action='store_true')","a.set_defaults(aa=False)")
    (root/'player.py').write_text(s,encoding='utf8')
    store(root/'structure.json',dict(candidate=n,lock=digest(E/'lock.json'),parameters=read(E/n/'params.json')))
    with player(n) as p:checks=fingerprint(p)
    store(root/'manifest.json',dict(format='ASR-03C-v1',files={f.name:digest(f) for f in root.iterdir()},checks={'0':checks}))
    print(sum(f.stat().st_size for f in root.iterdir()))
if __name__=='__main__':package()

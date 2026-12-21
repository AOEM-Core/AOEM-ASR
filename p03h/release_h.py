"""Export the decision made before the new reference render, including a P03 fallback."""
from common_h import *


def package():
    lock = read(H/'lock.json')
    n = lock['top']
    assert n == lock['rank']['robust']['deploy']
    buf = data(n)
    src = paths(n)
    assert [sha(buf), digest(src/'vert.spv')] == lock['programs'][n]
    root = checked_dir(H/'Candidate')
    (root/'scene.bin').write_bytes(buf)
    store(root/'controls.json', dict(meta, scene_sha256=sha(buf)))
    for name in ['draw.dll', 'frag.spv']:
        assert digest(base/name) == lock['files']['../G01/../Release01/'+name]
        shutil.copyfile(base/name, root/name)
    shutil.copyfile(src/('formula.vert' if n == 'p03' else 'vert.vert'), root/'formula.vert')
    shutil.copyfile(src/'vert.spv', root/'vert.spv')
    s = (base/'player.py').read_text().replace("a.add_argument('--aa',action='store_true')",
                                              "a.set_defaults(aa=False)")
    (root/'player.py').write_text(s, encoding='utf8')
    recipe = read(src/('structure.json' if n == 'p03' else 'params.json'))
    store(root/'structure.json', dict(candidate=n, lock=digest(H/'lock.json'), parameters=recipe))
    with player(n) as p:
        checks = fingerprint(p)
    store(root/'manifest.json', dict(format='ASR-03C-v1', files={f.name:digest(f) for f in root.iterdir()},
                                     checks={'0':checks}))
    print(n, sum(f.stat().st_size for f in root.iterdir()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    package()

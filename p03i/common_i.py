"""Read the fixed G01 program pool. Keep all I01 measurements outside the source tree."""
import sys
from pathlib import Path
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC.parent/'p03h'))
from common_h import *

I = x/'I01'
DEV = p3/'Design03I'
BLIND = p3/'Blind03I'
CENTROID = x/'Centroid01'
TRACKS = 'abcd'


def frozen():
    parent = read(H/'lock.json')
    assert digest(H/'lock.json') == read(H/'Blind03H_bind.json')['lock']
    assert digest(G/'lock.json') == parent['files']['../G01/lock.json']
    assert pins(names) == previous['programs'] == parent['programs']
    for f, h in previous['files'].items():
        assert digest(G/f) == h, f
    assert read(CENTROID/'scores.json')['spv'] == digest(CENTROID/'centroid.spv')
    assert read(base/'manifest.json')['files']['msaa.dll'] == digest(base/'msaa.dll')


def hot(n):
    return Player(meta, data(n), base/'msaa.dll', (paths(n)/'vert.spv').read_bytes(),
                  (CENTROID/'centroid.spv').read_bytes())


def gpu(n):
    return read(G/(n+'.json'))['gpu']


def disk_hashes(folder, entries):
    return {k:digest(folder/k) for k in entries}

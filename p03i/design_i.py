"""Paired development interventions and continuous calibration tracks. No holdout I/O."""
import json
import math
from pathlib import Path
import random
import sys


def track(prefix, seed, frequencies, phase=None):
    rng = random.Random(seed)
    offset = rng.uniform(.10,.90)
    a,b,c = phase if phase else [rng.uniform(0,math.tau) for _ in range(3)]
    lamp, gain = frequencies
    jobs = []
    for q in range(24):
        j = 12+q//4
        t = math.tau*(q+offset)/24
        jobs.append([f'{prefix}{q:02}', j, 12+(j-11)%6, (q%4+offset)/4,
                     round(28*math.sin(t+a), 6), round(116*math.cos(lamp*t+b), 6),
                     rng.randrange(30000, 1000000), prefix, round(1+.88*math.cos(gain*t+c), 6)])
    return jobs


def design():
    jobs, pairs = [], {}
    for m in range(6):
        j = 12+m
        t = [.08,.23,.41,.54,.33,.68][m]
        y = [-19,17,3,10,-1,-13][m]
        dy = [7.4,-7.4,-7.4,7.4,7.4,-7.4][m]
        for phase in range(2):
            lamp = [-34, 34][phase]
            anchor = f'i{m}{phase}'
            def add(name, gain, angle, move=False):
                tag = anchor+name
                jobs.append([tag,j,12+(m+1)%6,round(t+.25*move,4),y+dy*move,
                             lamp+angle, 87191+m, name, round(1+gain,4)])
                if name != 'base':
                    pairs.setdefault(name, []).append([anchor+'base',tag])
            add('base',0,0)
            for sign, g in [('p',1),('n',-1)]:
                add('gain'+sign,.93*g,0)
                add('light'+sign,0,96*g)
                for side, l in [('p',1),('n',-1)]:
                    add('mid'+sign+side,.43*g,40*l,True)
                    add('fast'+sign+side,.93*g,96*l,True)
    for prefix, seed, freq in [('j',502169,(2,3)),('k',623717,(3,4))]:
        jobs.extend(track(prefix,seed,freq))
    assert len(jobs) == len({j[0] for j in jobs}) == 204
    assert all(0 < j[3] < 1 and abs(j[4])<=28 and 0<j[8]<2 for j in jobs)
    return dict(jobs=jobs, pairs=pairs, tracks=['j','k'])


if __name__ == '__main__':
    with (Path(sys.argv[1])/'design.json').open('x') as f:
        json.dump(design(), f, indent=2)

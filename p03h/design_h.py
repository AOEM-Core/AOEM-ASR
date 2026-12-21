"""Matched, common-seed finite differences. Order: gain, light, camera, expression."""
import json
from pathlib import Path
import sys

FACTORS = ('gain', 'light', 'camera', 'pose')


def experiment():
    steps = {'base': (0, 0, 0, 0), 'legacy': (0, 12, 4, .08),
             'middle': (.43, 38, 4.5, .25), 'fast': (.65, 58, 7.2, .25)}
    for i, factor in enumerate(FACTORS):
        for speed, values in [('slow', (.12, 12, 2, .08)), ('fast', steps['fast'])]:
            steps[factor+'_'+speed] = tuple(v if j == i else 0 for j, v in enumerate(values))
        steps['without_'+factor] = tuple(v if i != j else 0 for j, v in enumerate(steps['fast']))
    jobs, pairs = [], {name: [] for name in steps if name != 'base'}
    for k in range(6):
        pose = 12+k
        # Opposing directions, different starting levels and phases.
        g, l, y, t = [(.21, -108, 3, .56), (1.82, 88, -20, .15), (.77, -18, 19, .36),
                      (1.38, 30, -6, .69), (1.2, 5, -14, .07), (.88, -54, 11, .47)][k]
        for j, (name, (dg, dl, dy, dt)) in enumerate(steps.items()):
            gain = round(g+(-1)**k*dg, 6)
            lamp = l+(1 if k in (0, 2, 5) else -1)*dl
            yaw = y+(1 if k in (1, 3, 5) else -1)*dy
            assert 0 < gain <= 1.9 and abs(lamp) <= 116 and abs(yaw) <= 28 and 0 < t+dt < 1
            tag = f'd{k}{j:02}'
            jobs.append([tag, pose, 12+(k+1)%6, round(t+dt, 6), yaw, lamp, 90861+k, name, gain])
            if j:
                pairs[name].append([f'd{k}00', tag])
    return dict(jobs=jobs, pairs=pairs, steps=steps, factors=FACTORS)


if __name__ == '__main__':
    with (Path(sys.argv[1])/'design.json').open('x') as out:
        json.dump(experiment(), out, indent=2)

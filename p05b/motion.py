"""Independent of Blender and the player. Controls are in degrees."""
import math

# Neutral mouth, open, wide, left, right, blink.
KEYS=[12,13,14,6,8,11]

def motion(i):
    # Go through neutral between ocular and oral clips.
    stops=[(0,12),(3,6),(6,12),(9,8),(12,12),(14,11),(16,12),(19,13),(23,14),(26,12)]
    for (a,j),(b,k) in zip(stops,stops[1:]):
        if i<=b:
            u=(i-a)/(b-a)
            t=.5-.5*math.cos(math.pi*u)
            if k==12:j,k,t=12,j,1-t
            return j,k,t,13*math.sin(.37*i+.31),33*math.cos(.46*i+.79),1+.39*math.sin(.59*i-.7)
    raise ValueError(i)

def schedule(mode):
    if mode=='train':
        controls=[(j,j,0,0,0,1) for j in KEYS]
        controls.extend((j,j,0,y,l,g) for j,y,l,g in [
            (12,-10,17,.81),(13,10,-21,1.16),(14,-7,-14,.93),
            (6,-8,12,1.2),(8,9,-10,.7),(11,7,16,.9)])
        return [(f'a{i}',j,k,t,y,l,61300+i,'develop',g) for i,(j,k,t,y,l,g) in enumerate(controls)]
    if mode=='middle':
        return [('d0',12,6,.55,5,-18,60001,'develop',1.1),('d1',12,8,.45,-5,11,60002,'develop',.87)]
    rows=[]
    for i in range(27):
        j,k,t,y,l,g=motion(i)
        rows.append((f'b{i}',j,k,t,y,l,62000+i,'test',g))
        if i in (2,7,13,20,24):rows.append((f'r{i}',j,k,t,y,l,65000+i,'repeat',g))
    return rows

"""Isolated correctness checks with explicit framebuffer readbacks, never used in timing."""
from bench import *
from itertools import combinations

def verify(args):
    log={}
    args.out.mkdir(exist_ok=False)
    mesh,vk,lut=open_scene(args,log)
    coords=np.array([0.,.015625,.0625,.125,.25,.375,.5,.625,.75,.875,.984375,1.])
    checks=[]
    with vk:
        def frame(i,j,t,phi=-27):
            pc,span,tag=mesh.control(i,j,t,19,phi)
            return vk.frame(pc,span,True)
        base={i:frame(i,i,0) for i in range(12,18)}
        for i,j in combinations(range(12,18),2):
            for t in coords:
                a=frame(i,j,t)
                b=frame(j,i,1.-t)
                assert np.isfinite(a).all() and (a[:,:,3]>0).mean()>.45
                assert np.array_equal(a,b),(i,j,t)
                if t in (0,1):
                    assert np.max(abs(a-base[i if t==0 else j]))<.0002,(i,j,t)
                checks.append([i,j,t])
        assert np.allclose(frame(16,17,.5,0),frame(16,17,.5,360),atol=1e-6,rtol=0.)
    log.update(exact_reverse_frames=len(checks),pairs=15,phases=coords.tolist(),light_wrap=True,
               validation_pixel_bytes=(len(checks)*2+8)*640*480*16)
    store(args.out/'reverse.json',log)
    print('All reverse pairs identical:',len(checks))
if __name__=='__main__':verify(arguments())

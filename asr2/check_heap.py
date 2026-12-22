"""Offline checks for the resident emitter heap. No scene or GPU needed."""
import numpy as np
import lights


def verify(n):
    rng=np.random.default_rng(n)
    faces=np.arange(3*n,dtype='<u4').reshape(n,3)
    positions=rng.normal(size=(2,3*n,3))
    records=lights.build(faces,positions,rng.random(3*n))
    heap=records[n:].view('<f4').reshape(-1,2,4)
    w=int(heap[0,0,0])
    for p in (np.zeros(3),np.ones(3),np.full(3,-1)):
        mass={1:1.}
        def left(k):
            a,b=heap[2*k:2*k+2]
            if not b[1,1]:return 1.
            x,y=[np.linalg.norm(t[0,:3]-p)+t[1,0] for t in (a,b)]
            wx,wy=a[0,3]*y*y,b[0,3]*x*x
            return (a[1,1]/(a[1,1]+b[1,1])+wx/(wx+wy))/2
        for k in range(1,w):
            if k not in mass:continue
            q=left(k)
            mass[2*k]=mass[k]*q
            if q<1:mass[2*k+1]=mass[k]*(1-q)
        total=0.
        for i in range(n):
            leaf=int(heap[w+i,1,2])
            assert heap[leaf,1,3]==i
            k=leaf
            prob=1.
            while k>1:
                q=left(k//2)
                prob*=1-q if k%2 else q
                k//=2
            assert prob>0 and np.isclose(prob,mass[leaf],atol=0)
            total+=prob
        assert np.isclose(total,1.)


if __name__=='__main__':
    for n in (1,2,3,5,7,8,9,63,64,65,257):verify(n)

"""Domain-free basis composition, sparse selection and grouped risk."""
import numpy as np

def product_key(operands):
    """Canonical identity, independent of the order that produced a monomial."""
    return tuple(sorted(operands))

def basis(features):
    # Preserve the original matrix column order for index-based sparse paths.
    terms={():np.ones_like(next(iter(features.values())))}
    for i,k in enumerate(features):
        terms[k,]=features[k]
        for j in list(features)[:i+1]:
            terms[product_key((j,k))]=features[j]*features[k]
    return terms

def path(X,y,w,steps):
    A=X.T@(w[:,None]*X)
    b=X.T@(w*y)
    A+=np.diag(np.maximum(1.e-9,.002*A.diagonal()))
    selected=[]
    for i in range(steps):
        def solve(k):
            ix=selected+[k]
            v=np.linalg.solve(A[np.ix_(ix,ix)],b[ix])
            return -float(b[ix]@v),k,v
        _,k,v=min(solve(k) for k in range(len(b)) if k not in selected)
        selected.append(k)
        yield dict(zip(selected,v.tolist()))

def risk(groups,baseline,weights):
    # Aggregate before normalization to avoid division by near-zero pair losses.
    def score(g,b):return float((g.mean(0)/np.maximum(b.mean(0),1.e-10))@weights)
    total=score(groups,baseline)
    leave=[score(np.delete(groups,k,0),np.delete(baseline,k,0)) for k in range(len(groups))]
    return total+.35*(max(leave)-total),total,leave

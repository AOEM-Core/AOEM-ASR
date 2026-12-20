"""Lossless initialization-only sparse table experiment. Never replaces the resident layout."""
from common_f import *
import zlib
def unpack(blob,shape):
    a=np.frombuffer(blob,dtype='<u4')
    out=np.zeros(np.prod(shape),dtype='<u4')
    ix,v=a.reshape(-1,2).T
    out[ix]=v
    return out.tobytes()
def run():
    dest=checked_dir(F/'Compact')
    for n in ['exp','rational']:
        for key in ['wet','views']:
            original=(F/n/key).read_bytes()
            a=np.frombuffer(original,dtype='<u4')
            ix=np.flatnonzero(a)
            blob=np.column_stack((ix,a[ix])).astype('<u4').tobytes()
            path=dest/(n+'_'+key)
            path.write_bytes(blob)
            assert unpack(path.read_bytes(),a.shape)==original
            compressed=zlib.compress(original,6)
            packed=dest/(n+'_'+key+'.zlib')
            packed.write_bytes(compressed)
            assert zlib.decompress(packed.read_bytes())==original
            print(n,key,len(original),len(blob),len(compressed))
if __name__=='__main__':run()

"""Compare original LUT packing against in-place Vulkan expansion. Diagnostic copies outside timing."""
import sys,time,ctypes as c,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import x,read,np
from common import prepare,checked_dir,sha
from player import Player,timing,fingerprint


def main(out,bin):
    root=x/'K01/Player_exp'
    m=read(root/'controls.json')
    asset=bytearray((root/'scene.bin').read_bytes())
    assert sha(asset)==m['scene_sha256']
    vs,fs=[(root/(k+'.spv')).read_bytes() for k in ('vert','frag')]
    off=16*m['lut']
    start=time.perf_counter()
    mesh,lut,logs=prepare(out)
    print('AOEM including load, repeated execution and release ms',1000*(time.perf_counter()-start))
    assert lut.tobytes()==asset[off:off+32896]
    assert logs[0]['prepare']['device_uuid']==m['uuid']
    print('final readbacks', [v['execute']['final_readback_bytes'] for v in logs])
    raw=lut.reshape(4,257,8).view('<u4')
    assert not (raw&65535).any()
    packed=np.zeros_like(raw)
    packed.reshape(4,-1)[:,:1024]=(raw[:,:256,::2]>>16 | (raw[:,:256,1::2]&0xffff0000)).reshape(4,-1)
    scenes=[bytes(asset)]
    asset[off:off+32896]=packed.tobytes()
    scenes.append(bytes(asset))
    baseline=None
    report=[]
    for turn in [0,1,1,0,0,1]:
        lib=bin/('shared.dll' if turn else 'plain.dll')
        if turn and len(report)==1:
            try:
                Player(dict(m,uuid='00'*16),scenes[turn],lib,vs,fs)
            except RuntimeError as e:
                assert 'UUID' in str(e)
            else:
                raise AssertionError('device mismatch ignored')
        start=time.perf_counter()
        with Player(m,scenes[turn],lib,vs,fs) as p:
            init=(time.perf_counter()-start)*1000
            bench=timing(p,1110,74)
            del bench['raw']
            assert p.copies==0
            stamps=np.zeros(2)
            if turn:
                table=np.zeros_like(lut)
                fun=p.lib.inspect_table
                fun.argtypes=[c.c_void_p,c.c_void_p]
                assert fun(table.ctypes.data,stamps.ctypes.data)==0
                assert table.tobytes()==lut.tobytes()
            h=fingerprint(p)
            if baseline is None:
                baseline=h
            assert h==baseline
            if p.lib.frame_vk(None,0,0,0,None)==0:
                raise AssertionError('invalid draw accepted')
            assert fingerprint(p)==h
        assert p.lib.frame_vk(None,0,0,0,None)!=0
        row=dict(shared=turn,init_ms=init,device=p.sizes[:3],us=stamps.tolist(),bench=bench)
        report.append(row)
        print(turn,init,p.sizes[:3],stamps,bench['p95'],flush=True)
    (out/'stats.json').write_text(json.dumps(report),'utf8')


if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main(checked_dir(x/sys.argv[2]),x/sys.argv[1])

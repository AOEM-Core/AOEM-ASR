"""D103 local, pinned diagnostic. Only auto dispatch via AOEM public FFI."""
import ctypes, hashlib, json, os, secrets, struct, sys
from pathlib import Path
import numpy as np


def default_aoem_root():
    repo = Path(__file__).resolve().parents[1]
    hint = repo/'local/aoem-root.txt'
    if os.environ.get('AOEM_ROOT'):
        return Path(os.environ['AOEM_ROOT'])
    if hint.is_file():
        return Path(hint.read_text(encoding='utf-8-sig').strip())
    return repo.parent/'AOEM'


def checked_client(root, bundle):
    ids = json.loads((bundle/'diagnostic/20261220-205007/libs.json').read_text(encoding='utf-8-sig'))
    core, cuda = bundle/'diagnostic/aoem_ffi.dll', bundle/'cuda-diag/aoem_cuda.dll'
    for path, row in zip([core, cuda], ids, strict=True):
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['Hash'].lower():
            raise RuntimeError(f'Unrecognized D103 build {path}')
    os.environ['AOEM_CUDA_BACKEND_LIBRARY'] = str(cuda.resolve())
    sys.path.insert(0, str(root/'crates/ffi/aoem-ffi/examples'))
    from packed2_projection import Client
    return Client(str(core))


def multiply(client, a, b):
    from packed2_projection import Result
    m, k = a.shape
    n = b.shape[1]
    assert k == b.shape[0] and np.isfinite(a).all() and np.isfinite(b).all()
    rid = secrets.token_hex(12).encode()
    key = b'aoem.compute.output/' + rid
    # AOTM v1, verify and return tensor plus metadata, automatic backend.
    part = b'AOTM\0' + struct.pack('<HHB3xHHIIII', 1,7,0,24,len(key),1,m,k,n) + rid + key
    part += a.astype('<f4').tobytes() + b.astype('<f4').tobytes()
    wire = b'AOV2\0' + struct.pack('<HHIBBHIIqQQ',1,0,1,64,0,0,len(key),len(part),0,2**64-1,0) + key + part
    buf = client.buf(wire)
    res = Result()
    rc = client.lib.aoem_execute_ops_wire_v1(client.handle, buf, len(wire), ctypes.byref(res))
    if rc or res.success != 1 or res.total_writes != 3:
        raise RuntimeError(client.lib.aoem_last_error(client.handle))
    val = client.read(key.decode() + '/tensor/0')
    meta = client.read(key.decode() + '/metadata')
    assert val['backend_used'] == meta['backend_used'] and meta['correctness']['reference_verified']
    y = np.frombuffer(bytes.fromhex(val['output_hex']), dtype='<f4').reshape(m,n)
    err = float(np.max(np.abs(y - a @ b)))
    assert np.isfinite(err) and err < 1e-5
    return y, dict(backend=meta['backend_used'], reason=meta['backend_selection_reason'],
                   device=meta.get('gpu_device_uuid'), shape=[m,k,n], max_math_error=err)

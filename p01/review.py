"""Publish a local review next to the private renders. No external assets."""
import json, sys
from pathlib import Path

root=Path(sys.argv[1])
run=sys.argv[2]
assert run.isalnum()
src=root/'Scratch/YA-001/v009/ASR/P01'/run
dest=root/'Review/YA-001/Private/v009/ASR'/run
def data(name):
    return json.loads((src/(name+'.json')).read_text(encoding='utf8'))
qa=data('check')
controls=data('control')['poses']
assert qa['count']==28 and all((dest/(k+'.png')).is_file() for k in qa['frames'])
payload={}
for letter in 'au':
    assert all((dest/'Perf01'/f'{letter}_key{v}.png').is_file() for v in (45,155))
    payload[letter]=dict(controls[letter]['Combined']['evaluation'],noise=qa['noise'][letter]['Combined']['rmse'])
template=Path(__file__).with_name('view.html').read_text(encoding='utf8')
with (dest/'index.html').open('x',encoding='utf8') as f:
    f.write(template.replace('__METRICS__',json.dumps(payload,allow_nan=False)))

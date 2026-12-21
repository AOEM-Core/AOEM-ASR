"""Show corrected frames alongside the untouched blind-test results."""
from compile_b import p3,studio,read

root=studio/'Review/YA-001/Private/v009/ASR/EyeBlind02'
scores=read(p3/'EyeFix01/scores.json')
html=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>芽 · 眼睑遮挡核对</title>
<style>body{background:#101417;color:#eef4fa;font:16px system-ui;margin:4vw}h1{font-size:24px}section{display:flex;gap:10px}figure{margin:0;flex:1}div{overflow:hidden;aspect-ratio:2;position:relative;border-radius:8px}img{position:absolute;width:100%;height:100%;object-fit:cover;transform:scale(2.3);transform-origin:50% 54%}figcaption{padding:10px 0 24px;color:#a3e2de}button{padding:9px;background:#20404a;color:white;border:none;border-radius:6px}</style>
<h1>芽　眼睑遮挡复测</h1><p>前三行是回归帧，其后是五个新增角度与闭眼强度。下方显示眼部线性 RGB 误差。眼睑边界仍可见。</p>
<button onclick="for(const i of document.images)i.style.transform=i.style.transform?'':'scale(1)'">缩放</button>''']
for k in scores['after']:
    old=k.startswith('b')
    entries=[('Cycles',k+'.png' if old else '../EyeCheck01/'+k+'.png')]
    if old:entries.append(('原盲测 %.5f'%scores['before'][k],'EyeRun02/auto_'+k+'.png'))
    entries.append(('几何修正 %.5f'%scores['after'][k],'EyeFix01/fix_'+k+'.png'))
    html.append('<p>'+k+'</p><section>')
    for title,path in entries:
        assert (root/path).is_file()
        html.append(f'<figure><div><img src="{path}"></div><figcaption>{title}</figcaption></figure>')
    html.append('</section>')
with (root/'BlinkCheck.html').open('x',encoding='utf8') as f:f.write(''.join(html)+'</html>')

from common_f import *
E=F
dest=studio/'Review/YA-001/Private/v009/ASR/Blind03F'
plan=read(p3/'Blind03F/plan.json')
scores=read(p3/'Show03F/scores.json')
lock=read(E/'lock.json')
assert scores['lock']==digest(E/'lock.json')
shown=list(dict.fromkeys(['exp','rational',*scores['arms'].values()]))
for r in plan['tasks']:
    for prefix in ('','Show03F/p03_',*['Show03F/'+n+'_' for n in shown]):
        assert (dest/(prefix+r[0]+'.png')).is_file()
html="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P03F · 口周连续变化</title><style>
body{background:#f4f5f0;color:#133832;font:15px/1.6 system-ui;margin:3vw;font-variant-numeric:tabular-nums}
section,nav{display:flex;gap:12px;align-items:center}figure{margin:0;flex:1}figure div{overflow:hidden;border-radius:10px}img{display:block;width:100%;transform:scale(1.55);transform-origin:50% 54%}
.full img{transform:none}figcaption{font-weight:bold;margin-bottom:7px}button,select{font:inherit;background:white;padding:7px 13px;border-radius:6px;border:1px solid #a6beb8;color:inherit}
nav{margin:18px 0;flex-wrap:wrap}input{flex:1;accent-color:#156255}table{width:100%;background:white;border-collapse:collapse}td,th{text-align:right;padding:10px;border-bottom:1px solid #dde4de}td:first-child,th:first-child{text-align:left}small{color:#49766d}#play{background:#195d51;color:white}@media(max-width:700px){section{display:block}table{font-size:12px}td,th{padding:4px}}</style>
<small>AOEM · ASR　/　P03F　　私有实验</small><h1>六种口型的连续换光对照</h1>
<section><figure><figcaption>Cycles　128 采样</figcaption><div><img alt="参考"></div></figure>
<figure><figcaption>P03　对照</figcaption><div><img alt="对照"></div></figure>
<figure><figcaption>对照程序　<select id="pick">OPTIONS</select></figcaption><div><img alt="新候选"></div></figure></section>
<nav><button id="play">播放</button><button id="prev">←</button><button id="next">→</button><input aria-label="选择帧" id="bar" type="range" min="0" max="23" value="4"><button id="zoom">切换全幅</button><b id="state"></b></nav>
<p>同一帧的灯光、视角、口型和显示变换一致。全幅黑色部分超出局部网格。播放用于逐帧检查，不代表实时帧率。</p>
<h2>新 24 帧 · 线性误差越低越好</h2><table><tr><th>程序</th><th>最高亮 10%</th><th>帧间变化</th><th>全唇光泽</th><th>口周</th></tr>ROWS</table>
<p>帧间变化只计算相邻帧共同可见的同一表面点。口周一列为画面像素误差。主动组 ACTIVE，随机组 RANDOM。</p>
<script>const ts=TASKS,$=id=>document.getElementById(id),ims=document.querySelectorAll('img');let i=4,timer;
function show(k){i=(k+24)%24;const [n,a,b,t,y,l,,,g]=ts[i],s='maiouf';$('bar').value=i;
['','Show03F/p03_','Show03F/'+$('pick').value+'_'].forEach((p,j)=>ims[j].src=p+n+'.png');
$('state').textContent=(i+1)+'/24　'+s[a-12]+' → '+s[b-12]+'　'+Math.round(100*t)+'%　视角 '+y.toFixed(1)+'°　灯组 '+l.toFixed(1)+'°　×'+g.toFixed(2)}
$('bar').oninput=e=>show(+e.target.value);$('prev').onclick=()=>show(i-1);$('next').onclick=()=>show(i+1);
$('zoom').onclick=()=>document.body.classList.toggle('full');$('play').onclick=()=>{if(timer){clearInterval(timer);timer=null}else timer=setInterval(()=>show(i+1),520);$('play').textContent=timer?'暂停':'播放'};$('pick').onchange=()=>show(i);show(i)</script></html>"""
rows=''
for n in ('p03',*shown):
    v=scores['results'][n]
    rows+='<tr><td>'+n+'</td>'+''.join(f'<td>{a:.7f}</td>' for a in (v['mae'][1],v['motion'][0],v['mae'][0],v['pixel']['roi']))+'</tr>'
with (dest/'index.html').open('x',encoding='utf8') as file:file.write(html.replace('OPTIONS',''.join('<option>'+n+'</option>' for n in shown)).replace('ACTIVE',scores['arms']['active']).replace('RANDOM',scores['arms']['random']).replace('ROWS',rows).replace('TASKS',json.dumps(plan['tasks'])))

"""Standalone local review. No network requests, no image processing."""
from common_h import *
import json
def build():
    dest=studio/'Review/YA-001/Private/v009/ASR/Blind03H'
    plan=read(p3/'Blind03H/plan.json')
    res=read(p3/'Show03HInspect/scores.json')
    lock=read(H/'lock.json')
    assert res['lock']==digest(H/'lock.json')
    shown=list(dict.fromkeys([lock['winners']['robust'],'exp',*res['shown']]))
    for r in plan['tasks']:
        for prefix in ['']+['Show03HInspect/'+n+'_' for n in shown]:
            assert (dest/(prefix+r[0]+'.png')).is_file()
    images={n:read(H/('blind_'+n+'.json')) for n in shown}
    payload=dict(poses=plan['tasks'],images=images,info=res['trials'],chosen=lock['winners'],
                 names=[s for s in shown if s!='p03'],top=lock['winners']['robust'])
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P03H · 三轮独立换光</title>
<style>
*{box-sizing:border-box}body{background:#111b21;color:#f4f1eb;font:15px/1.65 system-ui;margin:2.5vw;font-variant-numeric:tabular-nums}
header,section,nav,.row{display:flex;align-items:center;justify-content:space-between;gap:13px}
figure{margin:0;flex:1;min-width:0}figure div{overflow:hidden;border-radius:8px;background:#000}
img{width:100%;display:block;transform:scale(1.65);transform-origin:50% 53%}.wide img{transform:none}
figcaption{display:flex;align-items:center;justify-content:space-between;height:55px;font-weight:650}
h1{font-size:clamp(20px,2.25vw,36px);margin:0 0 6px}h2{font-size:18px;margin-top:26px}
button,select{font:inherit;background:#25353d;color:inherit;border:1px solid #52646b;border-radius:6px;padding:6px 12px;cursor:pointer}
nav{margin-top:15px;flex-wrap:wrap}input{flex:1;accent-color:#a4e5c7}small,#status,.row{color:#b7cbc9}
#play,b:first-child{background:#a4e5c7;color:#14252d}b{padding:3px 6px;border-radius:5px}
table{width:100%;border-collapse:collapse}th,td{padding:10px;text-align:right;border-bottom:1px solid #35434a}
td:first-child,th:first-child{text-align:left}.curr{color:#97e6c4;background:#172a30}
svg{display:block;width:100%;height:88px;margin:12px 0;background:#19262d;cursor:pointer}
.scroll{overflow:auto} @media(max-width:760px){section,header{display:block}td,th{padding:6px;font-size:12px;white-space:nowrap}}
</style>
<header><div><small>AOEM-ASR　/　P03H　·　口周光泽</small><h1>独立盲测 · 连续换光</h1></div>
<select aria-label="盲测轮次" id="arc"><option value="0">A　慢速</option><option value="1">B　P03G 速度</option><option value="2">C　快速</option></select></header>
<p style="color:#ffc594">仅供诊断　单采样未通过覆盖检查。B 轨第 20 帧的口周边界少 1 个像素，保留全部帧。 <button id="gap">查看该帧</button></p>
<p id="summary"></p>
<section><figure><figcaption>Cycles <small>128 采样</small></figcaption><div><img alt="Cycles"></div></figure>
<figure><figcaption>人工 P03 <small id="left"></small></figcaption><div><img alt="P03"></div></figure>
<figure><figcaption><select aria-label="程序" id="pick"></select><small id="right"></small></figcaption><div><img alt="候选"></div></figure></section>
<nav><button id="play">播放</button><button id="prev">←</button><button id="next">→</button>
<input type="range" min="0" max="23" aria-label="进度" id="bar"><button id="zoom">切换全幅</button></nav>
<p id="status"></p>
<div class="row"><span><select id="metric" aria-label="误差指标"><option value="0">光泽误差</option><option value="1">最亮一成误差</option><option value="2">同点帧差误差</option><option value="3" selected>亮区覆盖变化误差</option></select>　<button id="peak">跳至最大差距</button></span><span style="color:#edb692">人工 P03</span><span style="color:#9cedc8" id="legend"></span></div>
<svg id="plot" viewBox="0 0 920 90" preserveAspectRatio="none"></svg>
<h2>本轮完整轨迹 · 同一显示变换</h2>
<div class="scroll"><table><thead><tr><th>程序</th><th>光泽</th><th>最亮一成</th><th>同点帧差</th><th>覆盖变化</th><th>口周合成</th><th>综合分</th></tr></thead><tbody id="rows"></tbody></table></div>
<p>图中数值越低越好。帧差和覆盖变化从第二帧开始，最大差距按两个程序在该指标上的绝对误差之差取绝对值。综合分以人工为 1，含设备计时。选择遗憾以 含人工在内 13 个程序的本轮最低分为参照。此页只展示预选程序和固定对照。全幅的黑色区域在口周网格之外。播放速度仅供检查。</p>
<script>
const data=PAYLOAD,$=id=>document.getElementById(id),imgs=document.querySelectorAll('img')
let timer,i=0,largest=0
$('pick').innerHTML=data.names.map(n=>'<option>'+n+'</option>').join('')
$('pick').value=data.top
function show(f){
 i=(f+24)%24
 const k=+$('arc').value,a='abc'[k],trial=data.info[a],n=$('pick').value,
 [id,from,to,t,y,phi,,,gain]=data.poses[k*24+i],names=['p03',n],letter='maiouf'
 $('bar').value=i
 ;['','Show03HInspect/p03_','Show03HInspect/'+n+'_'].forEach((s,j)=>imgs[j].src=s+id+'.png')
 $('status').textContent=(i+1)+' / 24　'+letter[from-12]+' → '+letter[to-12]+'　'+(t*100).toFixed(1)+'%　相机 '+y.toFixed(1)+'°　灯组 '+phi.toFixed(1)+'°　主灯 ×'+gain.toFixed(2)
 $('summary').textContent=['legacyG','robust','deploy'].map((arm,j)=>{let v=data.chosen[arm],rg=trial.scores[v]-Math.min(...Object.values(trial.scores));return ['上轮','稳健预选','部署'][j]+' '+v+'，遗憾 '+(100*rg).toFixed(3)+' 个基准百分点'}).join('　 ·　 ')
 const metric=+$('metric').value, offset=metric>1?1:0
 const series=names.map(x=>{const r=data.images[x][a];return offset?[0,...r.seq.map(v=>v[metric===2?0:3])]:r.rows.map(v=>v[metric])}),max=Math.max(1e-10,...series.flat())
 const diff=series[1].map((v,k)=>Math.abs(v-series[0][k]))
 largest=diff.indexOf(Math.max(...diff))
 if(i){const prev=data.poses[k*24+i-1]; $('status').textContent+='　相邻变化　主灯 '+Math.abs(gain-prev[8]).toFixed(3)+'　灯向 '+Math.abs(phi-prev[5]).toFixed(1)+'°'}

 $('legend').textContent=n
 ;['left','right'].forEach((id,j)=>$(id).textContent=i<offset?'—':series[j][i].toFixed(6))
 $('plot').innerHTML=series.map((s,j)=>'<polyline fill="none" stroke="'+['#edb692','#9cedc8'][j]+'" stroke-width="2" points="'+s.slice(offset).map((q,z)=>[40*(z+offset),86-80*q/max].join(',')).join(' ')+'"/>').join('')+'<path stroke="white" d="M'+40*i+' 0v90"/>'
 $('rows').innerHTML=['p03',...data.names].map(key=>{let r=data.images[key][a];return '<tr class="'+(key==n?'curr':'')+'"><td>'+key+'</td>'+[...r.mae,r.motion[0],r.motion[3],r.pixel.roi,trial.scores[key]].map(x=>'<td>'+x.toFixed(6)+'</td>').join('')+'</tr>'}).join('')
}
$('gap').onclick=()=>{$('arc').value='1';document.body.classList.add('wide');show(19)}
$('peak').onclick=()=>show(largest)
$('metric').onchange=()=>show(i)
$('pick').onchange=()=>show(i);$('arc').onchange=()=>show(0)
$('bar').oninput=e=>show(+e.target.value);$('prev').onclick=()=>show(i-1);$('next').onclick=()=>show(i+1)
$('plot').onclick=e=>show(Math.round(23*(e.clientX-$('plot').getBoundingClientRect().left)/$('plot').clientWidth))
$('zoom').onclick=()=>document.body.classList.toggle('wide')
$('play').onclick=()=>{if(timer){clearInterval(timer);timer=null}else timer=setInterval(()=>show(i+1),560);$('play').textContent=timer?'暂停':'播放'}
document.addEventListener('keydown',e=>{if(['SELECT','INPUT'].includes(e.target.tagName))return
 if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();show(i+(e.key==='ArrowRight'?1:-1))}})
show(1)
</script></html>"""
    with (dest/'index.html').open('x',encoding='utf8') as f:f.write(doc.replace('PAYLOAD',json.dumps(payload,allow_nan=False)))
    print(shown,len(plan['tasks'])*(len(shown)+1))
if __name__=='__main__':build()

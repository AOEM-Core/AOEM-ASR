"""Standalone local review. No network requests, no image processing."""
from common_g import *
import json
def build():
    dest=studio/'Review/YA-001/Private/v009/ASR/Blind03G'
    plan=read(p3/'Blind03G/plan.json')
    res=read(p3/'Show03G/scores.json')
    lock=read(G/'lock.json')
    assert res['lock']==digest(G/'lock.json')
    shown=list(dict.fromkeys([lock['top'],'exp','field1','alphaFit',*res['shown']]))
    for r in plan['tasks']:
        for prefix in ['']+['Show03G/'+n+'_' for n in shown]:
            assert (dest/(prefix+r[0]+'.png')).is_file()
    images={n:read(G/('blind_'+n+'.json')) for n in shown}
    payload=dict(poses=plan['tasks'],images=images,info=res['trials'],chosen=lock['winners'],
                 names=[s for s in shown if s!='p03'],top=lock['top'])
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P03G · 三轮独立换光</title>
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
<header><div><small>AOEM-ASR　/　P03G　·　口周光泽</small><h1>独立盲测 · 连续换光</h1></div>
<select aria-label="盲测轮次" id="arc"><option value="0">第 1 轮</option><option value="1">第 2 轮</option><option value="2">第 3 轮</option></select></header>
<p id="summary"></p>
<section><figure><figcaption>Cycles <small>128 采样</small></figcaption><div><img alt="Cycles"></div></figure>
<figure><figcaption>人工 P03 <small id="left"></small></figcaption><div><img alt="P03"></div></figure>
<figure><figcaption><select aria-label="程序" id="pick"></select><small id="right"></small></figcaption><div><img alt="候选"></div></figure></section>
<nav><button id="play">播放</button><button id="prev">←</button><button id="next">→</button>
<input type="range" min="0" max="23" aria-label="进度" id="bar"><button id="zoom">切换全幅</button></nav>
<p id="status"></p>
<div class="row"><span>表面光泽 MAE　越低越好</span><span style="color:#edb692">人工 P03</span><span style="color:#9cedc8" id="legend"></span></div>
<svg id="plot" viewBox="0 0 920 90" preserveAspectRatio="none"></svg>
<h2>本轮完整轨迹 · 同一显示变换</h2>
<div class="scroll"><table><thead><tr><th>程序</th><th>光泽</th><th>最亮一成</th><th>同点帧差</th><th>覆盖变化</th><th>口周合成</th><th>综合分</th></tr></thead><tbody id="rows"></tbody></table></div>
<p>上方图例和图中数字对应当前帧。综合分以人工为 1，含设备计时。选择遗憾以 12 个候选的本轮最低分为参照。此页只展示预选程序和固定对照。全幅的黑色区域在口周网格之外。播放速度仅供检查。</p>
<script>
const data=PAYLOAD,$=id=>document.getElementById(id),imgs=document.querySelectorAll('img')
let timer,i=0
$('pick').innerHTML=data.names.map(n=>'<option>'+n+'</option>').join('')
$('pick').value=data.top
function show(f){
 i=(f+24)%24
 const k=+$('arc').value,a='ghi'[k],trial=data.info[a],n=$('pick').value,
 [id,from,to,t,y,phi,,,gain]=data.poses[k*24+i],names=['p03',n],letter='maiouf'
 $('bar').value=i
 ;['','Show03G/p03_','Show03G/'+n+'_'].forEach((s,j)=>imgs[j].src=s+id+'.png')
 $('status').textContent=(i+1)+' / 24　'+letter[from-12]+' → '+letter[to-12]+'　'+(t*100).toFixed(1)+'%　相机 '+y.toFixed(1)+'°　灯组 '+phi.toFixed(1)+'°　主灯 ×'+gain.toFixed(2)
 $('summary').textContent=['active','random'].map((arm,j)=>{let v=trial.selections[arm+k];return (j?'随机':'主动')+'组选中 '+v.name+'，遗憾 '+(100*v.regret).toFixed(3)+' 个基准百分点'}).join('　 ·　 ')
 const series=names.map(x=>data.images[x][a].rows.map(r=>r[0])),max=Math.max(...series.flat())
 $('legend').textContent=n
 ;['left','right'].forEach((id,j)=>$(id).textContent=series[j][i].toFixed(6))
 $('plot').innerHTML=series.map((s,j)=>'<polyline fill="none" stroke="'+['#edb692','#9cedc8'][j]+'" stroke-width="2" points="'+s.map((q,z)=>[40*z,86-80*q/max].join(',')).join(' ')+'"/>').join('')+'<path stroke="white" d="M'+40*i+' 0v90"/>'
 $('rows').innerHTML=['p03',...data.names].map(key=>{let r=data.images[key][a];return '<tr class="'+(key==n?'curr':'')+'"><td>'+key+'</td>'+[...r.mae,r.motion[0],r.motion[3],r.pixel.roi,trial.scores[key]].map(x=>'<td>'+x.toFixed(6)+'</td>').join('')+'</tr>'}).join('')
}
$('pick').onchange=()=>show(i);$('arc').onchange=()=>show(0)
$('bar').oninput=e=>show(+e.target.value);$('prev').onclick=()=>show(i-1);$('next').onclick=()=>show(i+1)
$('plot').onclick=e=>show(Math.round(23*(e.clientX-$('plot').getBoundingClientRect().left)/$('plot').clientWidth))
$('zoom').onclick=()=>document.body.classList.toggle('wide')
$('play').onclick=()=>{if(timer){clearInterval(timer);timer=null}else timer=setInterval(()=>show(i+1),560);$('play').textContent=timer?'暂停':'播放'}
show(0)
</script></html>"""
    with (dest/'index.html').open('x',encoding='utf8') as f:f.write(doc.replace('PAYLOAD',json.dumps(payload,allow_nan=False)))
    print(shown,len(plan['tasks'])*(len(shown)+1))
if __name__=='__main__':build()

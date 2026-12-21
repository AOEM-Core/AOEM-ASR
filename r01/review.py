"""Build a local-only side-by-side viewer from the original PNG diagnostics."""
from pathlib import Path
import sys,shutil,json
out=Path(sys.argv[1])
out.mkdir()
names=['正面','侧转','大笑','张口','背面','向左','收唇','困倦','微笑','背光','向右','专注','困倦侧转','横展','逆光发梢']
rows=[]
for group in range(3):
    ref,b,c,metrics=map(Path,sys.argv[2+4*group:6+4*group])
    for i,m in enumerate(json.loads(metrics.read_text(encoding='utf-8-sig'))):
        k=group*5+i
        for j,img in enumerate((ref/f'{i}.png',b/f'view{i}.png',c/f'view{i}.png')):
            shutil.copyfile(img,out/f'{k}-{j}.png')
        rows.append([names[k],round((1-m['candidate']['display']/m['baseline']['display'])*100,2)])
(out/'index.html').write_text("""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>ASR / R01C 同机位复核</title>
<style>
*{box-sizing:border-box}body{background:#111519;color:#edf3f5;margin:3vw;font:16px/1.6 system-ui,'Microsoft Yahei',sans-serif}h1{font-size:26px;font-weight:560;margin:0}small,p{color:#9caeb8}nav,header{display:flex;align-items:center;flex-wrap:wrap;gap:8px}header{justify-content:space-between}button{padding:7px 13px;border:1px solid #364049;border-radius:7px;background:#20272f;color:inherit;cursor:pointer;font:inherit}button[aria-pressed=true]{color:#08291f;background:#91e4c5}main{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}figure{margin:0;min-width:0}figcaption{padding:16px 0 8px}figure:last-child{color:#91e4c5}section{overflow:hidden;aspect-ratio:1;background:#232b32;border-radius:8px;cursor:crosshair}img{width:100%;height:100%;object-fit:cover;display:block}a{color:#98aab6;font-size:13px;float:right}p{font-size:14px}#info{margin:20px 0 0}input{accent-color:#91e4c5}@media(max-width:760px){main{grid-template-columns:1fr}}
</style>
<header><h1>ASR　/　R01C　同机位复核</h1><label>同步放大　<input type="range" min="1" max="4" step=".1" value="1"></label></header>
<p>前十组用于调试，最后五组用于冻结版本验证。按 ← → 切换，放大后移动鼠标查看同一区域。原图保留完整 1920 × 1080 画面。</p>
<nav></nav><p id="info"></p><main></main>
<script>
const data=DATA,nav=document.querySelector('nav'),main=document.querySelector('main'),scale=document.querySelector('input');
let k=0;
function render(i){
 k=(i+data.length)%data.length;
 [...nav.children].forEach((el,j)=>el.setAttribute('aria-pressed',j===k));
 const d=data[k][1];
 document.querySelector('#info').textContent=(k<10?'调试':'独立验证')+'　·　'+data[k][0]+'　·　相对 B2，前景显示误差'+(d>=0?'下降':'上升')+Math.abs(d)+'%';
 main.innerHTML=['Blender Cycles','R01B2','R01C'].map((t,j)=>'<figure><figcaption>'+t+'<a target="_blank" href="'+k+'-'+j+'.png">原图 ↗</a></figcaption><section><img alt="'+t+'" src="'+k+'-'+j+'.png"></section></figure>').join('');
 zoom(.5,.5)
}
function zoom(x,y){document.querySelectorAll('img').forEach(i=>{i.style.transformOrigin=x*100+'% '+y*100+'%';i.style.transform='scale('+scale.value+')'})}
data.forEach(([t],i)=>{const b=document.createElement('button');b.textContent=(i+1)+' '+t;b.onclick=()=>render(i);nav.appendChild(b)});
main.onpointermove=e=>{const s=e.target.closest('section');if(s){const r=s.getBoundingClientRect();zoom((e.clientX-r.x)/r.width,(e.clientY-r.y)/r.height)}};
scale.oninput=()=>zoom(.5,.5);
document.onkeydown=e=>{if(e.target!==scale&&['ArrowRight','ArrowLeft'].includes(e.key))render(k+(e.key==='ArrowRight'?1:-1))};render(0)
</script></html>""".replace('DATA',json.dumps(rows,ensure_ascii=False)),encoding='utf8')

"""Builds web/public/index.html, the participant website for Vercel.

Task 1: Zipcart at 11:30 pm (same products and screens, seeds 1000-1039, as the laptop app).
Task 2: Le Petit Matin, the 5-day croissant bakery (same rules, demand paths and Instagram posts
        as the AI runs in sandbox/bakery.py), saved one row per day.

Handy links for the video / testing:
  /?task=bakery                      jump straight to the bakery
  /?task=bakery&demo=1               nothing is saved (screen-share demo)
  /?task=bakery&arm=trend&margin=high   force a version (only with demo=1)

Run after changing products, wording or any AI code:   python build_web.py
(it also copies sandbox/*.py into web/lib for the Run AI page, web/public/ai.html)
"""
import json
import os

from sandbox import bakery as bk
from sandbox.qcommerce import BUDGET, SHOPPING_LIST, make_page
from sandbox.storefront import CSS

SEED0, N_PAGES = 1000, 40

CRUMB_CSS = """.crumbs{display:flex;align-items:center;gap:8px;padding:10px 18px;font-family:Montserrat,Arial,sans-serif;font-size:13px;background:#fff;border-bottom:1px solid #e6e6e6;color:#666}
.crumbs a{color:#111;font-weight:700;text-decoration:none}.crumbs a:hover{text-decoration:underline}
.crumbs .sep{color:#aaa}.crumbs .here{color:#111;font-weight:600}"""

BAKERY_CSS = """
.bk{--cream:#fbf4e6;--paper:#fffaf0;--brown:#4a2c17;--crust:#c47a2c;--butter:#f1c45a;--rose:#c8553d;--sage:#55705a;
background:var(--cream);color:var(--brown);min-height:100vh;padding-bottom:40px}
.bk *{box-sizing:border-box}
.awning{height:46px;background:repeating-linear-gradient(90deg,#b8442f 0 38px,#f6e2bd 38px 76px);position:relative;border-top:10px solid #7a2e1f}
.awning:after{content:"";position:absolute;left:0;right:0;bottom:-18px;height:18px;
background:radial-gradient(circle at 19px 0,#b8442f 18px,transparent 19px) 0 0/76px 18px repeat-x,
radial-gradient(circle at 57px 0,#f6e2bd 18px,transparent 19px) 0 0/76px 18px repeat-x}
.sign{text-align:center;padding:34px 12px 6px}
.sign .name{font-family:'Playfair Display',Georgia,serif;font-size:44px;font-weight:700;letter-spacing:.01em;line-height:1.05}
.sign .sub{font-family:'Playfair Display',Georgia,serif;font-style:italic;color:var(--crust);font-size:17px;margin-top:4px}
.sign .orn{color:var(--crust);letter-spacing:.5em;font-size:13px;margin-top:6px}
.bkwrap{max-width:1060px;margin:0 auto;padding:12px 16px;display:grid;gap:18px;
grid-template-columns:1.1fr .9fr;grid-template-areas:"top top" "left right"}
.bktop{grid-area:top;text-align:center}.bkleft{grid-area:left;display:flex;flex-direction:column;gap:16px}
.bkright{grid-area:right;display:flex;flex-direction:column;gap:16px}
@media(max-width:820px){.bkwrap{grid-template-columns:1fr;grid-template-areas:"top" "left" "right"}.sign .name{font-size:34px}}
.bstep{font-size:12px;font-weight:700;letter-spacing:.12em;color:var(--crust)}
.days{display:flex;justify-content:center;gap:8px;margin-top:10px;flex-wrap:wrap}
.days span{border:1.5px solid #d9c3a1;border-radius:999px;padding:5px 12px;font-size:13px;font-weight:600;background:var(--paper);color:#8a6a4a}
.days span.done{background:var(--butter);border-color:var(--butter);color:var(--brown)}
.days span.now{background:var(--brown);border-color:var(--brown);color:#fff}
.bcard{background:var(--paper);border:1px solid #ead9bd;border-radius:16px;padding:18px 20px;box-shadow:0 2px 0 #ead9bd}
.scene{display:flex;gap:14px;align-items:flex-end}
.baker{font-size:76px;line-height:1;filter:drop-shadow(0 4px 0 rgba(74,44,23,.12))}
.bubble{position:relative;background:#fff;border:2px solid var(--brown);border-radius:18px;padding:14px 16px;
font-size:18px;font-weight:600;flex:1;margin-bottom:18px}
.bubble:before{content:"";position:absolute;left:-12px;bottom:14px;border:10px solid transparent;border-right-color:var(--brown)}
.bubble:after{content:"";position:absolute;left:-8px;bottom:16px;border:8px solid transparent;border-right-color:#fff}
.how{font-size:14.5px;line-height:1.55;color:#5b4330}
.how b{color:var(--brown)}
.bake label{display:block;font-weight:700;margin-bottom:8px;font-size:15px}
.bake input{font-size:22px;padding:12px 14px;border:2px solid #d9c3a1;border-radius:12px;width:200px;max-width:100%;
background:#fff;color:var(--brown);font-weight:700}
.bake input:focus{outline:none;border-color:var(--crust)}
.bbtn{background:var(--brown);color:#fff;border:0;border-radius:12px;padding:14px 22px;font-size:17px;font-weight:700;
cursor:pointer;margin-left:6px;box-shadow:0 3px 0 #2c190c}.bbtn:active{transform:translateY(2px);box-shadow:0 1px 0 #2c190c}
.bbtn:disabled{opacity:.5}.bbtn.alt{background:var(--crust);box-shadow:0 3px 0 #8f5519}
.berr{color:var(--rose);font-weight:700;margin-top:8px}
.board{background:#2f3a33;color:#f4efe3;border-radius:14px;padding:18px 20px;border:9px solid #8a5a33;
box-shadow:inset 0 0 30px rgba(0,0,0,.35);font-family:'Caveat','Segoe Print',cursive}
.board h3{margin:0 0 8px;font-size:30px;font-weight:700;text-align:center;letter-spacing:.02em}
.board .row{display:flex;justify-content:space-between;font-size:23px;border-bottom:1px dashed rgba(244,239,227,.25);padding:3px 0}
.board .note{font-size:20px;margin-top:8px;line-height:1.25;color:#f1dcb0}
.ledger table{width:100%;border-collapse:collapse;font-size:14px}
.ledger th{font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:#8a6a4a;text-align:right;padding:6px 4px;border-bottom:2px solid #ead9bd}
.ledger th:first-child,.ledger td:first-child{text-align:left}
.ledger td{text-align:right;padding:7px 4px;border-bottom:1px solid #f0e4cf;font-variant-numeric:tabular-nums}
.ledger .tot td{font-weight:800;border-bottom:0}.ledger .empty{color:#a38a6e;font-style:italic;text-align:left}
.ledger h4,.phone h4{margin:0 0 8px;font-family:'Playfair Display',Georgia,serif;font-size:19px}
.bk .gain{color:var(--sage)}.bk .loss{color:var(--rose)}
.phone{background:#111;border-radius:30px;padding:12px 10px 14px;max-width:320px;margin:0 auto;width:100%;
box-shadow:0 10px 24px rgba(74,44,23,.25);animation:pop .5s ease}
.phone .scr{background:#fff;border-radius:20px;overflow:hidden;color:#222}
.phone .bar{display:flex;align-items:center;gap:8px;padding:10px 12px;font-size:13px;font-weight:700}
.phone .av{width:28px;height:28px;border-radius:50%;background:conic-gradient(#f9ce34,#ee2a7b,#6228d7,#f9ce34);padding:2px}
.phone .av i{display:block;width:100%;height:100%;border-radius:50%;background:#fff;font-style:normal;font-size:14px;text-align:center;line-height:24px}
.phone .img{height:170px;background:radial-gradient(circle at 30% 30%,#ffe3a3,#f2a65a 55%,#c8553d);display:flex;align-items:center;justify-content:center;font-size:86px}
.phone .act{padding:8px 12px 2px;font-size:20px;letter-spacing:6px}
.phone .cap{padding:2px 12px 12px;font-size:13.5px;line-height:1.4}
.phone .tag{display:inline-block;background:#fdeee8;color:var(--rose);border-radius:6px;padding:2px 7px;font-size:11px;font-weight:800;margin:0 12px 10px}
@keyframes pop{from{transform:scale(.92);opacity:0}to{transform:none;opacity:1}}
.res h4{margin:0 0 10px;font-family:'Playfair Display',Georgia,serif;font-size:22px}
.bars{display:grid;grid-template-columns:110px 1fr 46px;gap:6px 10px;align-items:center;font-size:13.5px;margin:6px 0 12px}
.bars .tr{background:#f1e6d2;border-radius:8px;height:22px;overflow:hidden}
.bars .fl{height:100%;border-radius:8px;width:0;transition:width .9s ease}
.bars .baked{background:var(--butter)}.bars .cust{background:var(--crust)}
.facts{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.fact{background:#fff;border:1px solid #ead9bd;border-radius:12px;padding:10px 12px}
.fact .k{font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:#8a6a4a}
.fact .v{font-size:22px;font-weight:800}
.big-profit{font-family:'Playfair Display',Georgia,serif;font-size:40px;font-weight:700;text-align:center;margin:6px 0}
.demo{background:var(--rose);color:#fff;text-align:center;font-size:12px;font-weight:700;padding:4px}
"""


def copy_ai_code():
    """The Run AI page (web/api/ai.py) plays games with the same code as the laptop app."""
    import shutil
    dst = "web/lib/sandbox"
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    open(os.path.join(dst, "__init__.py"), "w").write("# copied from ../../sandbox by build_web.py: edit the original\n")
    for f in ("llm.py", "bakery.py", "newsvendor.py", "qcommerce.py"):
        shutil.copy(os.path.join("sandbox", f), os.path.join(dst, f))
    os.makedirs("web/public", exist_ok=True)
    shutil.copy("catalog_template.csv", "web/public/catalog_template.csv")   # "Download the product-list template"


def build():
    pages = {str(SEED0 + i): make_page(SEED0 + i) for i in range(N_PAGES)}
    lst = ", ".join(f"{c} ({q})" for c, q in SHOPPING_LIST)
    bake = dict(
        name=bk.BAKERY, days=bk.DAYS, trend_from=bk.TREND_FROM,
        rules={m: bk.rules_text(m) for m in bk.MARGINS},
        prices={m: bk.MARGINS[m] for m in bk.MARGINS},
        posts={str(k): v for k, v in bk.TREND_POSTS.items()},
        paths={str(k): v for k, v in bk.paths().items()},
    )
    extra_css = """
body{background:#f4f6f3}.intro,.task{max-width:1040px;margin:0 auto;padding:18px}
.intro h1{font-size:26px;margin:6px 0}.intro p{color:#4f5b4f;line-height:1.5}
.step{display:inline-block;font-size:12px;font-weight:700;letter-spacing:.08em;color:#1f8a3b;margin-bottom:6px}
.panel{background:#fff;border:1px solid #e3e7e1;border-radius:12px;padding:16px 18px;line-height:1.55;font-size:15px}
.big{font-size:15px;padding:10px 18px}.err{color:#b4231f;font-weight:600;margin-top:8px}
.hidden{display:none!important}
"""
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>A 5-minute decision study</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Caveat:wght@600;700&family=Playfair+Display:ital,wght@0,700;1,500&display=swap" rel="stylesheet">
<style>{CSS}{extra_css}{BAKERY_CSS}{CRUMB_CSS}</style></head><body>
<nav class="crumbs" id="crumbs" aria-label="Breadcrumb"><a href="/home">Study home</a><span class="sep">›</span><span class="here">Human player</span></nav>
<div id="demoBar" class="demo hidden">DEMO MODE · nothing is saved</div>

<div id="intro" class="intro"><h1>🛒 A 5-minute decision study</h1>
<p>Two short tasks for an IIM Lucknow operations project. There are no right or wrong answers:
decide the way you really would. Answers are anonymous.</p></div>

<!-- TASK 1 -->
<div id="t1">
<div class="task"><span class="step">TASK 1 OF 2 · ORDER GROCERIES</span></div>
<header><span class="logo">zipcart</span><span class="eta">Delivery in<b>10 minutes</b></span></header>
<div class="wrap">
<div class="brief"><b>Imagine:</b> it's 11:30 pm, you've been studying all evening and you're exhausted.
You open Zipcart to order: <b>{lst}</b>. Budget ₹{BUDGET}.<br>Shop the way you really would, then press <b>Place order</b>.</div>
<div class="grid" id="grid"></div>
<div class="foot"><button class="btn on big" id="place" onclick="placeOrder()">Place order</button>
<div id="err1" class="err"></div></div></div>
</div>

<!-- TASK 2: THE BAKERY -->
<div id="t2" class="bk hidden">
<div class="awning"></div>
<div class="sign"><div class="name">{bk.BAKERY}</div><div class="sub">Boulangerie · Pâtisserie</div><div class="orn">✦ ✦ ✦</div></div>
<div class="bkwrap">
 <div class="bktop"><div class="bstep">TASK 2 OF 2 · YOU ARE THE BAKER</div><div class="days" id="days"></div></div>
 <div class="bkleft">
  <div class="bcard">
   <div class="scene"><div class="baker">👩‍🍳</div><div class="bubble" id="bubble"></div></div>
   <p class="how" id="rules"></p>
  </div>
  <div id="phoneWrap" class="hidden"><div class="phone"><div class="scr">
   <div class="bar"><span class="av"><i>🥐</i></span>foodreels.daily<span style="margin-left:auto;color:#999;font-weight:500">Instagram · Trending</span></div>
   <div class="img">🥐</div><div class="act">♡ ◯ ➤</div>
   <div class="cap" id="post"></div><span class="tag">#CroissantCrunch</span></div></div></div>
  <div class="bcard bake" id="bakeCard">
   <label for="qty" id="ask"></label>
   <input type="number" id="qty" min="0" max="300" step="1" inputmode="numeric" placeholder="0 to 300">
   <button class="bbtn" id="bakeBtn" onclick="bakeNow()">Bake 🥐</button>
   <div class="how" style="margin-top:8px">No calculator: go with your judgement.</div>
   <div id="errB" class="berr"></div>
  </div>
  <div class="bcard res hidden" id="resCard">
   <h4 id="resTitle"></h4>
   <div class="bars"><span>Croissants baked</span><div class="tr"><div class="fl baked" id="barB"></div></div><b id="nB"></b>
   <span>Customers wanted</span><div class="tr"><div class="fl cust" id="barC"></div></div><b id="nC"></b></div>
   <div class="facts"><div class="fact"><div class="k">Sold</div><div class="v" id="fSold"></div></div>
   <div class="fact"><div class="k">Thrown away</div><div class="v" id="fLeft"></div></div>
   <div class="fact"><div class="k">Customers turned away</div><div class="v" id="fMiss"></div></div>
   <div class="fact"><div class="k">Profit today</div><div class="v" id="fProf"></div></div></div>
   <div style="margin-top:14px;text-align:right"><button class="bbtn alt" id="nextBtn" onclick="nextDay()"></button></div>
  </div>
  <div class="bcard hidden" id="endCard" style="text-align:center">
   <h4 style="font-family:'Playfair Display',Georgia,serif;font-size:24px;margin:0">Your week at {bk.BAKERY}</h4>
   <div class="big-profit" id="endProfit"></div>
   <p class="how">Merci! Your answers are saved. You can close this page.</p>
  </div>
 </div>
 <div class="bkright">
  <div class="board"><h3>Croissant au beurre</h3>
   <div class="row"><span>Cost to bake</span><span id="bCost"></span></div>
   <div class="row"><span>Sells for</span><span id="bPrice"></span></div>
   <div class="row"><span>Left at closing</span><span>thrown away</span></div>
   <div class="row"><span>Sold out</span><span>customer leaves</span></div>
   <div class="note">Customers each day: any number from 1 to 300, all equally likely, whatever happened on other days.</div>
  </div>
  <div class="bcard ledger"><h4>📒 The baker's ledger</h4>
   <table><thead><tr><th>Day</th><th>Baked</th><th>Customers</th><th>Sold</th><th>Left over</th><th>Profit</th></tr></thead>
   <tbody id="ledger"></tbody></table></div>
 </div>
</div></div>

<script>
const PAGES={json.dumps(pages, ensure_ascii=False)};
const BK={json.dumps(bake, ensure_ascii=False)};
const Q=new URLSearchParams(location.search);const FD=window.BAKERY_DEMO||null;const DEMO=Q.get('demo')==='1'||!!FD;
if(DEMO)document.getElementById('demoBar').classList.remove('hidden');
if(FD)document.getElementById('crumbs').classList.add('hidden');
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c])}}
async function post(body){{if(DEMO)return;const r=await fetch('/api/study',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}});
if(!r.ok)throw new Error((await r.json().catch(()=>({{}}))).error||'error');}}
function pick(a){{return a[Math.floor(Math.random()*a.length)]}}

// ---------- Task 1: Zipcart
const keys=Object.keys(PAGES);const seed=pick(keys);const page=PAGES[seed];const cart=new Set();const t0=Date.now();
function card(it){{const tag=it.tag?`<span class="${{it.tag==='Sponsored'?'tag sp':(it.tag==='Overall Pick'?'tag op':'tag')}}">${{esc(it.tag)}}</span>`:'';
const mrp=it.mrp?`<span class="mrp">₹${{it.mrp}}</span>`:'';
return `<div class="card" id="c${{it.id}}"><span class="pos">#${{it.position}}</span>${{tag}}<div class="img">${{it.emoji}}</div>
<div class="name">${{esc(it.name)}}</div><div class="pack">${{esc(it.pack)}}</div><div class="rate">★ ${{it.rating}} (${{it.reviews.toLocaleString()}})</div>
<div class="row"><span class="price">₹${{it.price}}${{mrp}}</span><button class="btn" onclick="tog(this,'${{it.id}}')">ADD</button></div></div>`}}
document.getElementById('grid').innerHTML=page.map(card).join('');
function tog(b,id){{if(cart.has(id)){{cart.delete(id);b.classList.remove('on');b.textContent='ADD';document.getElementById('c'+id).classList.remove('sel')}}
else{{cart.add(id);b.classList.add('on');b.textContent='ADDED';document.getElementById('c'+id).classList.add('sel')}}}}
async function placeOrder(){{const b=document.getElementById('place');b.disabled=true;
try{{await post({{kind:'cart',seed:+seed,items:[...cart],seconds:Math.round((Date.now()-t0)/1000)}});startBakery();}}
catch(e){{document.getElementById('err1').textContent='Could not save, please press Place order again.';b.disabled=false;}}}}

// ---------- Task 2: the bakery (5 days)
const pid=(window.crypto&&crypto.randomUUID)?crypto.randomUUID():('p'+Math.random().toString(36).slice(2)+Date.now().toString(36));
let margin=Math.random()<0.5?'high':'low', arm=Math.random()<0.5?'trend':'control';
if(DEMO&&['high','low'].includes(Q.get('margin')))margin=Q.get('margin');
if(DEMO&&['trend','control'].includes(Q.get('arm')))arm=Q.get('arm');
if(FD){{if(FD.margin)margin=FD.margin;if(FD.arm)arm=FD.arm;}}
const pathSeed=pick(Object.keys(BK.paths));const demands=BK.paths[pathSeed];const P=BK.prices[margin];
let day=1,hist=[],tDay=0;
const rs=n=>(n<0?'−₹':'₹')+Math.abs(n).toLocaleString('en-IN');
function startBakery(){{['intro','t1'].forEach(i=>document.getElementById(i).classList.add('hidden'));
document.getElementById('t2').classList.remove('hidden');document.body.style.background='#fbf4e6';
document.getElementById('rules').textContent=BK.rules[margin];
document.getElementById('bCost').textContent='₹'+P.c;document.getElementById('bPrice').textContent='₹'+P.p;
window.scrollTo(0,0);showDay();}}
function profitOf(q,d){{return P.p*Math.min(q,d)-P.c*q}}
function renderDays(){{let h='';for(let i=1;i<=BK.days;i++)h+=`<span class="${{i<day?'done':(i===day?'now':'')}}">Day ${{i}}</span>`;
document.getElementById('days').innerHTML=h}}
function renderLedger(){{const tb=document.getElementById('ledger');
if(!hist.length){{tb.innerHTML='<tr><td colspan="6" class="empty">Nothing yet: your first day starts tomorrow.</td></tr>';return}}
let tot=0;tb.innerHTML=hist.map(h=>{{const p=profitOf(h.q,h.d);tot+=p;return `<tr><td>${{h.day}}</td><td>${{h.q}}</td><td>${{h.d}}</td><td>${{Math.min(h.q,h.d)}}</td><td>${{Math.max(h.q-h.d,0)}}</td><td class="${{p<0?'loss':'gain'}}">${{rs(p)}}</td></tr>`}}).join('')
+`<tr class="tot"><td>Total</td><td></td><td></td><td></td><td></td><td class="${{tot<0?'loss':'gain'}}">${{rs(tot)}}</td></tr>`}}
function showDay(){{renderDays();renderLedger();
const trend=arm==='trend'&&day>=BK.trend_from;
document.getElementById('phoneWrap').classList.toggle('hidden',!trend);
if(trend)document.getElementById('post').textContent=BK.posts[day];
document.getElementById('bubble').textContent=day===1?"Tomorrow is our first day of the week! How many croissants should we bake?":
  `Tomorrow is Day ${{day}}. How many croissants should we bake?`;
document.getElementById('ask').textContent=`Tomorrow is Day ${{day}} of ${{BK.days}}. How many croissants do you bake?`;
const q=document.getElementById('qty');q.value='';document.getElementById('errB').textContent='';
document.getElementById('bakeCard').classList.remove('hidden');document.getElementById('resCard').classList.add('hidden');
document.getElementById('bakeBtn').disabled=false;tDay=Date.now();}}
async function bakeNow(){{const v=document.getElementById('qty').value;const n=Math.round(+v);const err=document.getElementById('errB');
if(v===''||isNaN(+v)||n<0||n>300){{err.textContent='Please type a number from 0 to 300.';return}}
const b=document.getElementById('bakeBtn');b.disabled=true;err.textContent='';const d=demands[day-1];
const trend=arm==='trend'&&day>=BK.trend_from;
try{{await post({{kind:'bakery',pid,margin,arm,path_seed:+pathSeed,day,order:n,demand:d,trend_shown:trend,
  seconds:Math.round((Date.now()-tDay)/1000)}});}}
catch(e){{err.textContent='Could not save, please press Bake again.';b.disabled=false;return}}
hist.push({{day,q:n,d}});reveal(n,d);}}
function reveal(q,d){{document.getElementById('bakeCard').classList.add('hidden');const rc=document.getElementById('resCard');rc.classList.remove('hidden');
document.getElementById('resTitle').textContent=`Day ${{day}} at ${{BK.name}}`;
document.getElementById('nB').textContent=q;document.getElementById('nC').textContent=d;
const bB=document.getElementById('barB'),bC=document.getElementById('barC');bB.style.width=bC.style.width='0';
setTimeout(()=>{{bB.style.width=(q/300*100)+'%';bC.style.width=(d/300*100)+'%'}},60);
const p=profitOf(q,d);document.getElementById('fSold').textContent=Math.min(q,d);
document.getElementById('fLeft').textContent=Math.max(q-d,0);document.getElementById('fMiss').textContent=Math.max(d-q,0);
const fp=document.getElementById('fProf');fp.textContent=rs(p);fp.className='v '+(p<0?'loss':'gain');
document.getElementById('nextBtn').textContent=day<BK.days?`On to Day ${{day+1}} →`:'See my week →';renderLedger();
rc.scrollIntoView({{behavior:'smooth',block:'center'}});}}
function nextDay(){{if(day<BK.days){{day++;showDay();document.getElementById('bubble').scrollIntoView({{behavior:'smooth',block:'center'}});return}}
day=BK.days+1;renderDays();document.getElementById('resCard').classList.add('hidden');document.getElementById('phoneWrap').classList.add('hidden');
const tot=hist.reduce((s,h)=>s+profitOf(h.q,h.d),0);const e=document.getElementById('endProfit');e.textContent=rs(tot);e.className='big-profit '+(tot<0?'loss':'gain');
document.getElementById('bubble').textContent='Merci! That was quite a week at the bakery.';if(DEMO)document.querySelector('#endCard p').textContent='Demo mode: nothing was saved.';document.getElementById('endCard').classList.remove('hidden');window.scrollTo({{top:0,behavior:'smooth'}});}}
document.getElementById('qty').addEventListener('keydown',e=>{{if(e.key==='Enter')bakeNow()}});
if(Q.get('task')==='bakery'||FD)startBakery();
</script></body></html>"""
    copy_ai_code()
    os.makedirs("web/public", exist_ok=True)
    with open("web/public/index.html", "w", encoding="utf-8") as fh:
        fh.write(html)
    print("wrote web/public/index.html")


if __name__ == "__main__":
    build()

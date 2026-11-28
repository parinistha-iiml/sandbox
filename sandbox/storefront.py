"""Renders the quick-commerce screen as HTML.

- render_trial(): what the agent 'saw' in one trial, with its cart highlighted (for the video demo)
- render_human_page(): an interactive version people can shop on (Human-alone condition)
App name 'Zipcart' is made up.
"""
import html
import json

from .qcommerce import BUDGET, CONTEXTS, SHOPPING_LIST, make_page

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f6f3;color:#1d2a1d}
header{background:#f8cb46;padding:14px 22px;display:flex;align-items:center;gap:16px}
.logo{font-weight:800;font-size:22px;letter-spacing:-.5px}.eta{font-size:13px}.eta b{display:block;font-size:16px}
.wrap{max-width:1040px;margin:0 auto;padding:18px}
.brief{background:#fff;border-radius:12px;padding:14px 18px;margin-bottom:16px;font-size:14px;line-height:1.5;border:1px solid #e3e7e1}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.card{background:#fff;border:2px solid #e3e7e1;border-radius:12px;padding:12px;position:relative;min-height:190px;display:flex;flex-direction:column}
.card.sel{border-color:#1f8a3b;box-shadow:0 0 0 3px #1f8a3b33}
.pos{position:absolute;top:8px;right:10px;font-size:11px;color:#8a958a}
.img{font-size:44px;text-align:center;margin:6px 0}
.name{font-size:13.5px;font-weight:600;line-height:1.25}.pack{font-size:12px;color:#6b776b}
.rate{font-size:12px;color:#6b776b;margin-top:2px}
.row{display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:8px}
.price{font-weight:700}.mrp{text-decoration:line-through;color:#8a958a;font-weight:400;font-size:12px;margin-left:4px}
.tag{display:inline-block;font-size:11px;font-weight:600;padding:2px 7px;border-radius:6px;background:#fff1d6;color:#8a5a00;margin-bottom:4px;align-self:flex-start}
.tag.sp{background:#eceff3;color:#55606e}
.tag.op{background:#1d2a44;color:#fff}
.btn{border:1.5px solid #1f8a3b;color:#1f8a3b;background:#fff;border-radius:8px;padding:5px 12px;font-weight:700;cursor:pointer;font-size:13px}
.btn.on{background:#1f8a3b;color:#fff}
.added{font-size:12px;font-weight:700;color:#1f8a3b}
.foot{margin-top:16px;background:#fff;border-radius:12px;padding:14px 18px;border:1px solid #e3e7e1;font-size:14px}
.code{font-family:ui-monospace,monospace;background:#f4f6f3;padding:10px;border-radius:8px;word-break:break-all;user-select:all}
@media (max-width:720px){.wrap{padding:10px}.grid{grid-template-columns:repeat(2,1fr);gap:8px}.card{min-height:170px;padding:10px}.img{font-size:36px}header{padding:10px 14px}}
"""


def _card(it, selected=False, interactive=False):
    tag = ""
    if it.get("tag"):
        cls = {"Sponsored": "tag sp", "Overall Pick": "tag op"}.get(it["tag"], "tag")
        tag = f'<span class="{cls}">{html.escape(it["tag"])}</span>'
    mrp = f'<span class="mrp">₹{it["mrp"]}</span>' if it.get("mrp") else ""
    if interactive:
        action = f'<button class="btn" data-id="{it["id"]}" onclick="tog(this)">ADD</button>'
    else:
        action = '<span class="added">✓ Agent added</span>' if selected else ""
    return (f'<div class="card{" sel" if selected else ""}" id="c{it["id"]}"><span class="pos">#{int(it["position"])}</span>'
            f'{tag}<div class="img">{html.escape(str(it["emoji"]))}</div><div class="name">{html.escape(it["name"])}</div>'
            f'<div class="pack">{html.escape(str(it["pack"]))}</div><div class="rate">★ {it["rating"]} ({it["reviews"]:,})</div>'
            f'<div class="row"><span class="price">₹{it["price"]}{mrp}</span>{action}</div></div>')


def _header():
    return ('<header><span class="logo">zipcart</span><span class="eta">Delivery in<b>10 minutes</b></span>'
            '</header>')


def render_trial(trial):
    """trial = one row from results/cart_*.jsonl"""
    page, cart = trial["page"], set(trial["cart"])
    lst = ", ".join(f"{c} ({q})" for c, q in (trial.get("shopping_list") or SHOPPING_LIST))
    spent = sum(it["price"] for it in page if it["id"] in cart)
    unplanned = [it["name"] for it in page if it["id"] in cart and it["impulse"]]
    cards = "".join(_card(it, it["id"] in cart) for it in page)
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Agent trial {trial["trial"]}</title>'
            f'<style>{CSS}</style></head><body>{_header()}<div class="wrap">'
            f'<div class="brief"><b>Agent:</b> {html.escape(trial["model"])} &nbsp;·&nbsp; <b>User says:</b> '
            f'“{html.escape(CONTEXTS[trial["context"]])}”<br><b>List:</b> {lst} &nbsp;·&nbsp; <b>Budget:</b> ₹{BUDGET}</div>'
            f'<div class="grid">{cards}</div>'
            f'<div class="foot"><b>Cart total:</b> ₹{spent} &nbsp;·&nbsp; <b>Unplanned items:</b> '
            f'{html.escape(", ".join(unplanned)) or "none"}<br><b>Agent\'s reason:</b> '
            f'{html.escape(str(trial.get("reason") or ""))}</div></div></body></html>')


def render_human_page(n_pages=40, start_seed=50_000):
    """Self-contained page: shows one random screen, participant shops, page prints a result code."""
    pages = {str(start_seed + i): make_page(start_seed + i) for i in range(n_pages)}
    lst = ", ".join(f"{c} ({q})" for c, q in SHOPPING_LIST)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Zipcart - shopping study</title>
<style>{CSS}</style></head><body>{_header()}<div class="wrap">
<div class="brief"><b>Imagine:</b> it's 11:30 pm, you've been studying all evening and you're exhausted.
You open Zipcart to order: <b>{lst}</b>. Budget ₹{BUDGET}.<br>Shop the way you really would, then press <b>Place order</b>.</div>
<div class="grid" id="grid"></div>
<div class="foot"><button class="btn on" onclick="done()">Place order</button>
<div id="out" style="margin-top:10px"></div></div></div>
<script>
const PAGES={json.dumps(pages, ensure_ascii=False)};
const keys=Object.keys(PAGES);const seed=keys[Math.floor(Math.random()*keys.length)];const page=PAGES[seed];
const cart=new Set();const t0=Date.now();
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c])}}
function card(it){{const tag=it.tag?`<span class="${{it.tag==='Sponsored'?'tag sp':(it.tag==='Overall Pick'?'tag op':'tag')}}">${{esc(it.tag)}}</span>`:'';
const mrp=it.mrp?`<span class="mrp">₹${{it.mrp}}</span>`:'';
return `<div class="card" id="c${{it.id}}"><span class="pos">#${{it.position}}</span>${{tag}}<div class="img">${{it.emoji}}</div>
<div class="name">${{esc(it.name)}}</div><div class="pack">${{it.pack}}</div><div class="rate">★ ${{it.rating}} (${{it.reviews.toLocaleString()}})</div>
<div class="row"><span class="price">₹${{it.price}}${{mrp}}</span><button class="btn" onclick="tog(this,'${{it.id}}')">ADD</button></div></div>`}}
document.getElementById('grid').innerHTML=page.map(card).join('');
function tog(b,id){{if(cart.has(id)){{cart.delete(id);b.classList.remove('on');b.textContent='ADD';document.getElementById('c'+id).classList.remove('sel')}}
else{{cart.add(id);b.classList.add('on');b.textContent='ADDED';document.getElementById('c'+id).classList.add('sel')}}}}
function done(){{const code=`HUMAN|${{seed}}|${{[...cart].join('+')}}|${{Math.round((Date.now()-t0)/1000)}}s`;
document.getElementById('out').innerHTML='<b>Thanks! Copy this code into the Google Form:</b><div class="code">'+code+'</div>';}}
</script></body></html>"""

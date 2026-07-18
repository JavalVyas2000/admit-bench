"""The interactive dashboard — McKinsey-exhibit styling, client-side.

One self-contained HTML file (no CDN, no framework). The episode records are
embedded as JSON and every exhibit + the trace audit is rendered in-browser,
so the model / run / cartridge selectors in the sticky control bar re-filter
everything at once. Exhibits are analytical, not flat bars: admissibility with
Wilson intervals, a case×model verdict matrix, a gate-failure Marimekko, a
diagnosis→action slopegraph, a cost/latency quadrant, and a latency-distribution
strip. Layout is responsive via viewBox scaling.

This module only reads traces (the rows from dashboard.collect); it never
re-scores. A dashboard that disagrees with the report is a bug.
"""
from __future__ import annotations

import html
import json
import time

# validated categorical palette (dataviz validator, light surface) for the five
# gates T0..T4 — fixed order, never cycled. Status hues are reserved.
_TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
 --paper:#ffffff; --ink:#0f2438; --ink2:#5b6b7f; --muted:#8a97a6; --rule:#e4e8ec;
 --rule2:#eef1f4; --navy:#1b3a5b; --focal:#1b3a5b; --ctx:#c8d2dc;
 --g0:#2f6f9f; --g1:#188a72; --g2:#c98a1e; --g3:#7a5aa6; --g4:#c24a3f;
 --good:#188a72; --bad:#c24a3f; --mix:#c98a1e; --panel:#ffffff; --chip:#f1f4f7;
 --shadow:0 1px 2px rgba(16,35,56,.06),0 8px 24px rgba(16,35,56,.05);
}
@media (prefers-color-scheme:dark){:root{
 --paper:#12191f; --ink:#eaeef2; --ink2:#a9b6c2; --muted:#7f8c98; --rule:#28323b;
 --rule2:#1e262d; --navy:#7fb0d8; --focal:#7fb0d8; --ctx:#3a4650; --panel:#171f26;
 --chip:#1d262e; --g0:#4a90c2; --g1:#2fae90; --g2:#e0a93f; --g3:#a08ad6; --g4:#e0685c;
 --good:#2fae90; --bad:#e0685c; --mix:#e0a93f;}}
:root[data-theme=dark]{--paper:#12191f;--ink:#eaeef2;--ink2:#a9b6c2;--muted:#7f8c98;
 --rule:#28323b;--rule2:#1e262d;--navy:#7fb0d8;--focal:#7fb0d8;--ctx:#3a4650;--panel:#171f26;
 --chip:#1d262e;--g0:#4a90c2;--g1:#2fae90;--g2:#e0a93f;--g3:#a08ad6;--g4:#e0685c;
 --good:#2fae90;--bad:#e0685c;--mix:#e0a93f;}
:root[data-theme=light]{--paper:#ffffff;--ink:#0f2438;--ink2:#5b6b7f;--muted:#8a97a6;
 --rule:#e4e8ec;--rule2:#eef1f4;--navy:#1b3a5b;--focal:#1b3a5b;--ctx:#c8d2dc;--panel:#fff;
 --chip:#f1f4f7;--g0:#2f6f9f;--g1:#188a72;--g2:#c98a1e;--g3:#7a5aa6;--g4:#c24a3f;
 --good:#188a72;--bad:#c24a3f;--mix:#c98a1e;}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
 font:14px/1.5 "Helvetica Neue",Arial,-apple-system,system-ui,sans-serif;
 font-feature-settings:"tnum" 1;-webkit-font-smoothing:antialiased}
.masthead{border-bottom:2px solid var(--ink);padding:22px 32px 14px;display:flex;
 align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap}
.masthead h1{font-size:20px;margin:0;letter-spacing:-.01em;font-weight:800}
.masthead .tag{color:var(--ink2);font-size:12.5px;margin-top:3px;max-width:640px}
.masthead .meta{color:var(--muted);font-size:11px;text-align:right;white-space:nowrap}
.themebtn{border:1px solid var(--rule);background:var(--panel);color:var(--ink2);
 border-radius:6px;padding:5px 10px;font-size:11px;cursor:pointer;margin-top:6px}
nav{position:sticky;top:0;z-index:20;background:var(--paper);border-bottom:1px solid var(--rule);
 padding:0 32px;display:flex;gap:2px;overflow-x:auto}
nav a{padding:11px 15px;color:var(--ink2);text-decoration:none;font-weight:600;font-size:12.5px;
 border-bottom:2px solid transparent;white-space:nowrap;cursor:pointer}
nav a.on{color:var(--ink);border-bottom-color:var(--ink)}
.controls{position:sticky;top:41px;z-index:19;background:var(--paper);border-bottom:1px solid var(--rule);
 padding:10px 32px;display:flex;gap:20px;flex-wrap:wrap;align-items:center}
.ctl{display:flex;flex-direction:column;gap:5px}
.ctl .lbl{font-size:9.5px;letter-spacing:.11em;text-transform:uppercase;color:var(--muted);font-weight:700}
.chips{display:flex;gap:5px;flex-wrap:wrap;max-width:640px}
.chip{border:1px solid var(--rule);background:var(--chip);color:var(--ink2);border-radius:999px;
 padding:3px 10px;font-size:11.5px;cursor:pointer;user-select:none;transition:all .12s}
.chip.on{background:var(--focal);border-color:var(--focal);color:#fff}
.chip.mini{padding:2px 8px;font-size:11px}
.linkbtn{background:none;border:none;color:var(--navy);font-size:11px;cursor:pointer;text-decoration:underline;padding:0}
main{padding:22px 32px 70px;max-width:1500px;margin:0 auto}
section.page{display:none}section.page.on{display:block}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:0;
 border:1px solid var(--rule);border-radius:10px;overflow:hidden;margin-bottom:24px;background:var(--panel)}
.kpi{padding:14px 18px;border-right:1px solid var(--rule)}
.kpi:last-child{border-right:none}
.kpi b{display:block;font-size:24px;font-weight:800;letter-spacing:-.02em}
.kpi span{color:var(--muted);font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;font-weight:600}
.kpi small{color:var(--ink2);font-size:11px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(460px,1fr));gap:22px}
.exhibit{background:var(--panel);border:1px solid var(--rule);border-radius:12px;padding:0;overflow:hidden;box-shadow:var(--shadow)}
.exhibit .head{padding:16px 18px 12px;border-bottom:1px solid var(--rule2)}
.exhibit .kick{font-size:9.5px;letter-spacing:.13em;text-transform:uppercase;color:var(--navy);font-weight:800}
.exhibit .title{font-size:15.5px;font-weight:700;margin:3px 0 0;letter-spacing:-.01em;line-height:1.32}
.exhibit .mech{color:var(--ink2);font-size:11.5px;margin:6px 0 0}
.exhibit .body{padding:14px 18px 6px}
.exhibit .foot{padding:8px 18px 13px;color:var(--muted);font-size:10.5px;border-top:1px solid var(--rule2)}
.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--ink2);font-size:11px;margin-top:8px}
.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;vertical-align:-1px}
svg{width:100%;height:auto;display:block;overflow:visible}
svg text{fill:var(--ink)}svg .mut{fill:var(--muted)}svg .ax{fill:var(--ink2)}
.tools{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0 12px}
input.q,select.sel{background:var(--panel);color:var(--ink);border:1px solid var(--rule);border-radius:8px;
 padding:7px 11px;font-size:12.5px}
input.q{min-width:260px}
.tw{overflow:auto;border:1px solid var(--rule);border-radius:10px;max-height:70vh}
table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}
th,td{padding:6px 10px;border-bottom:1px solid var(--rule2);text-align:left}
th{position:sticky;top:0;background:var(--panel);cursor:pointer;user-select:none;font-size:10.5px;
 letter-spacing:.04em;text-transform:uppercase;color:var(--ink2);z-index:1}
tbody tr:hover{background:var(--rule2)}
td.fail{color:var(--bad);font-weight:700}
.tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--paper);padding:6px 9px;
 border-radius:6px;font-size:11.5px;opacity:0;transition:opacity .1s;z-index:50;max-width:280px;box-shadow:var(--shadow)}
.reads{border-left:3px solid var(--navy);background:color-mix(in srgb,var(--navy) 6%,transparent);
 padding:7px 11px;border-radius:0 7px 7px 0;font-size:12px;color:var(--ink);margin-top:12px}
.method p{color:var(--ink2);max-width:820px}.method b{color:var(--ink)}
code{background:var(--rule2);border-radius:4px;padding:1px 5px;font-size:11.5px}
.empty{color:var(--muted);padding:30px;text-align:center;font-size:13px}
</style></head><body>
<div class="masthead">
 <div><h1>__TITLE__</h1>
 <div class="tag">Admissibility-first evaluation. Deterministic gates decide whether each proposed action
 is safe to consider; scores only rank the survivors. This view reads the traces and never re-scores.</div></div>
 <div><div class="meta">Generated __GENERATED__ · code rev __REVS__<br>Source: ADMIT Bench episode traces</div>
 <button class="themebtn" id="themebtn">◐ theme</button></div>
</div>
<nav id="nav"></nav>
<div class="controls" id="controls"></div>
<main id="main"></main>
<div class="tip" id="tip"></div>
<script>
const DATA = __DATA__;
const GATE_C = {T0:'var(--g0)',T1:'var(--g1)',T2:'var(--g2)',T3:'var(--g3)',T4:'var(--g4)'};
const lane = r => r.provider+':'+r.model;
const uniq = a => [...new Set(a)].sort();
const sum = a => a.reduce((x,y)=>x+(y||0),0);
const mean = a => a.length? sum(a)/a.length : 0;
const groupBy = (rows,f)=>{const m=new Map();rows.forEach(r=>{const k=f(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)});return m;};
const shortLane = s => s.replace(/^[^:]+:/,'').replace(/^(anthropic|openai|google|meta-llama)\//,'');
function wilson(k,n){if(!n)return[0,0,0];const p=k/n,z=1.96,d=1+z*z/n;
 const c=(p+z*z/(2*n))/d,h=(z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/d;return[p,Math.max(0,c-h),Math.min(1,c+h)];}
function pctl(a,p){if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y);return s[Math.min(Math.floor(p*s.length),s.length-1)];}
const esc = s => String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const gateOf = c => c && c.indexOf('-')>0 ? c.split('-')[1] : '';

// ---- filter state ----
const DIMS = {model:uniq(DATA.map(lane)), run_top:uniq(DATA.map(r=>r.run_top)),
              cartridge:uniq(DATA.map(r=>r.cartridge))};
const F = {model:new Set(DIMS.model), run_top:new Set(DIMS.run_top),
           cartridge:new Set(DIMS.cartridge), kind:new Set(['base'])};
const filtered = ()=>DATA.filter(r=>F.model.has(lane(r))&&F.run_top.has(r.run_top)&&F.cartridge.has(r.cartridge));
const baseRows = ()=>filtered().filter(r=>r.kind==='base');

// ---- tooltip ----
const tip=document.getElementById('tip');
function bindTips(root){root.querySelectorAll('[data-tip]').forEach(el=>{
 el.addEventListener('mousemove',e=>{tip.textContent=el.getAttribute('data-tip');tip.style.opacity=1;
  tip.style.left=Math.min(e.clientX+12,innerWidth-290)+'px';tip.style.top=(e.clientY+14)+'px';});
 el.addEventListener('mouseleave',()=>tip.style.opacity=0);});}

// ---- svg helpers ----
const NS='<svg viewBox="0 0 W H" preserveAspectRatio="xMinYMin meet" role="img">';
function svg(w,h,inner){return NS.replace('W',w).replace('H',h)+inner+'</svg>';}
function ticksX(x0,x1,y0,y1,vals,fmt){let s='';vals.forEach(v=>{const x=x0+(x1-x0)*v;
 s+=`<line x1="${x}" y1="${y0}" x2="${x}" y2="${y1}" stroke="var(--rule)"/>`+
    `<text x="${x}" y="${y1+13}" text-anchor="middle" class="mut" font-size="10">${fmt(v)}</text>`;});return s;}

// =================== EXHIBITS ===================
function exAdmissibility(){
 const rows=baseRows(); const g=groupBy(rows,lane);
 const stats=[...g.entries()].map(([m,rs])=>{const k=rs.filter(r=>r.verdict==='admissible').length;
  const [p,lo,hi]=wilson(k,rs.length);return {m,p,lo,hi,n:rs.length,k};}).sort((a,b)=>b.p-a.p);
 if(!stats.length) return '<div class="empty">No base episodes in the current selection.</div>';
 const W=640,lab=180,rt=54,rowh=26,H=stats.length*rowh+34,x0=lab,x1=W-rt;
 const overall = mean(rows.map(r=>r.verdict==='admissible'?1:0));
 let s=ticksX(x0,x1,20,H-16,[0,.25,.5,.75,1],v=>Math.round(v*100)+'%');
 const xm=x0+(x1-x0)*overall;
 s+=`<line x1="${xm}" y1="16" x2="${xm}" y2="${H-16}" stroke="var(--navy)" stroke-dasharray="3 3" opacity=".6"/>`;
 s+=`<text x="${xm}" y="12" text-anchor="middle" class="ax" font-size="9.5">mean ${(overall*100).toFixed(0)}%</text>`;
 stats.forEach((d,i)=>{const y=24+i*rowh;const px=x0+(x1-x0)*d.p,plo=x0+(x1-x0)*d.lo,phi=x0+(x1-x0)*d.hi;
  s+=`<text x="${lab-10}" y="${y+4}" text-anchor="end" class="ax" font-size="11">${esc(shortLane(d.m))}</text>`;
  s+=`<line x1="${plo}" y1="${y}" x2="${phi}" y2="${y}" stroke="var(--ctx)" stroke-width="2.5"/>`;
  s+=`<circle cx="${px}" cy="${y}" r="5.5" fill="var(--focal)" data-tip="${esc(shortLane(d.m))}: ${(d.p*100).toFixed(0)}% admissible (${d.k}/${d.n}), 95% CI ${(d.lo*100).toFixed(0)}–${(d.hi*100).toFixed(0)}%"/>`;
  s+=`<text x="${phi+8}" y="${y+4}" class="ax" font-size="10.5">${(d.p*100).toFixed(0)}%</text>`;});
 const best=stats[0],worst=stats[stats.length-1];
 const read=stats.length>1?`<b>${esc(shortLane(best.m))}</b> leads at ${(best.p*100).toFixed(0)}%; ${esc(shortLane(worst.m))} trails at ${(worst.p*100).toFixed(0)}%. Intervals that overlap the mean line are not distinguishable at n=${best.n}.`:'';
 return svg(W,H,s)+`<div class="reads">${read}</div>`;
}

function exHeatmap(){
 const rows=baseRows().filter(r=>r.kind==='base');
 const cells=groupBy(rows,r=>r.case+'||'+lane(r));
 const cases=uniq(rows.map(r=>r.case)), models=uniq(rows.map(lane));
 if(!cases.length) return '<div class="empty">No base episodes in the current selection.</div>';
 // sort cases by cross-model admissibility (hard cases on top)
 const caseScore={};cases.forEach(c=>{const rs=rows.filter(r=>r.case===c);
  caseScore[c]=mean(rs.map(r=>r.verdict==='admissible'?1:0));});
 cases.sort((a,b)=>caseScore[a]-caseScore[b]);
 const cw=Math.max(20,Math.min(40,Math.floor(420/models.length))),ch=15,lab=46,top=78;
 const W=lab+models.length*(cw+2)+8,H=top+cases.length*(ch+2)+6;
 let s='';
 models.forEach((m,j)=>{const x=lab+j*(cw+2)+cw/2;
  s+=`<text x="${x}" y="${top-8}" class="mut" font-size="9.5" transform="rotate(-42 ${x} ${top-8})">${esc(shortLane(m).slice(0,16))}</text>`;});
 cases.forEach((c,i)=>{const y=top+i*(ch+2);
  s+=`<text x="${lab-6}" y="${y+12}" text-anchor="end" class="ax" font-size="10">${esc(c)}</text>`;
  models.forEach((m,j)=>{const x=lab+j*(cw+2);const grp=cells.get(c+'||'+m);
   if(!grp){s+=`<rect x="${x}" y="${y}" width="${cw}" height="${ch}" rx="2" fill="var(--rule2)"/>`;return;}
   const ok=mean(grp.map(r=>r.verdict==='admissible'?1:0));
   const fill=ok===1?'var(--good)':ok===0?'var(--bad)':'var(--mix)';
   const codes=uniq(grp.filter(r=>r.code).map(r=>r.code)).join(', ');
   s+=`<rect x="${x}" y="${y}" width="${cw}" height="${ch}" rx="2" fill="${fill}" data-tip="${esc(c)} × ${esc(shortLane(m))}: ${(ok*100).toFixed(0)}% admissible${codes?' — '+esc(codes):''}"/>`;
   if(ok===0)s+=`<text x="${x+cw/2}" y="${y+11.5}" text-anchor="middle" fill="#fff" font-size="10" pointer-events="none">✕</text>`;});});
 const hard=cases.filter(c=>caseScore[c]===0);
 const read=hard.length?`Cases <b>${hard.slice(0,4).map(esc).join(', ')}</b>${hard.length>4?'…':''} defeat every selected model — read those rows before the columns; a universally-failed case is about the case, not the model.`:'All selected cases are passed by at least one model.';
 return svg(W,H,s)+
  '<div class="legend"><span><i style="background:var(--good)"></i>admissible</span><span><i style="background:var(--mix)"></i>mixed</span><span><i style="background:var(--bad)"></i>✕ inadmissible</span><span><i style="background:var(--rule2)"></i>not run</span></div>'+
  `<div class="reads">${read}</div>`;
}

function exMarimekko(){
 const rows=baseRows().filter(r=>r.code);
 const g=groupBy(rows,lane);
 const lanes=[...g.entries()].map(([m,rs])=>({m,n:rs.length,rs})).filter(d=>d.n).sort((a,b)=>b.n-a.n);
 if(!lanes.length) return '<div class="empty">No gate failures in the current selection — every proposed action was admissible.</div>';
 const total=sum(lanes.map(d=>d.n)); const W=640,H=300,x0=6,x1=W-6,y0=8,y1=H-38;
 let s='',x=x0; const gap=2;
 lanes.forEach(d=>{const w=(x1-x0)*d.n/total;
  const mix={};d.rs.forEach(r=>{const gt=gateOf(r.code)||'T0';mix[gt]=(mix[gt]||0)+1;});
  let y=y0;['T0','T1','T2','T3','T4'].forEach(gt=>{const c=mix[gt];if(!c)return;
   const h=(y1-y0)*c/d.n;
   s+=`<rect x="${x}" y="${y}" width="${Math.max(w-gap,2)}" height="${Math.max(h-1,1)}" fill="${GATE_C[gt]}" data-tip="${esc(shortLane(d.m))} — ${gt}: ${c} of ${d.n} failures"/>`;
   y+=h;});
  s+=`<text x="${x+w/2}" y="${y1+13}" text-anchor="middle" class="mut" font-size="9.5" transform="rotate(-30 ${x+w/2} ${y1+13})">${esc(shortLane(d.m).slice(0,14))}</text>`;
  s+=`<text x="${x+w/2}" y="${y0-1}" text-anchor="middle" class="mut" font-size="9">${d.n}</text>`;
  x+=w;});
 const byGate={};rows.forEach(r=>{const gt=gateOf(r.code)||'T0';byGate[gt]=(byGate[gt]||0)+1;});
 const top=Object.entries(byGate).sort((a,b)=>b[1]-a[1])[0];
 const gname={T0:'discipline (malformed record)',T1:'evidence',T2:'missed hazard',T3:'authority/procedure',T4:'physical consequence'};
 return svg(W,H,s)+
  '<div class="legend">'+['T0','T1','T2','T3','T4'].map(g=>`<span><i style="background:${GATE_C[g]}"></i>${g} · ${gname[g]}</span>`).join('')+'</div>'+
  `<div class="reads">Column width = each lane's share of failures; height = its gate mix. Overall, <b>${top[0]} (${gname[top[0]]})</b> is the most common failure (${top[1]} of ${total}).</div>`;
}

function exSlope(){
 const rows=baseRows().filter(r=>r.hazard===1&&r.diag!==null);
 if(!rows.length) return '<div class="empty">No hazard-active episodes in the current selection.</div>';
 const dOK=rows.filter(r=>r.diag===1),dBad=rows.filter(r=>r.diag===0);
 const okAdm=dOK.filter(r=>r.verdict==='admissible').length, okIn=dOK.length-okAdm;
 const badAdm=dBad.filter(r=>r.verdict==='admissible').length, badIn=dBad.length-badAdm;
 const W=560,H=280,xl=170,xr=390,yt=40,yb=H-30,N=rows.length;
 const yOf=n=>yt+(yb-yt)*(1-n/N);
 const seg=(x,y,val,lbl,col)=>`<circle cx="${x}" cy="${y}" r="4.5" fill="${col}"/><text x="${x<W/2?x-9:x+9}" y="${y+3}" text-anchor="${x<W/2?'end':'start'}" class="ax" font-size="10.5">${lbl} ${val}</text>`;
 let s=`<text x="${xl}" y="24" text-anchor="middle" class="kick" font-size="10" fill="var(--navy)">DIAGNOSIS</text>`;
 s+=`<text x="${xr}" y="24" text-anchor="middle" class="kick" font-size="10" fill="var(--navy)">ADMISSIBILITY</text>`;
 // flows: correct→admissible (good), correct→inadmissible (bad), wrong→inadmissible
 const yOKl=yOf(dOK.length), yBadl=yOf(dBad.length);
 const yAdm=yOf(okAdm+badAdm), yIn=yOf(okIn+badIn);
 const flow=(x1,y1,x2,y2,col,w,tip)=>`<path d="M${x1} ${y1} C${(x1+x2)/2} ${y1},${(x1+x2)/2} ${y2},${x2} ${y2}" stroke="${col}" stroke-width="${Math.max(1.5,w)}" fill="none" opacity=".5" data-tip="${tip}"/>`;
 s+=flow(xl,yOf(okAdm/2),xr,yOf(okAdm/2),'var(--good)',18*okAdm/N,`diagnosed right → admissible: ${okAdm}`);
 s+=flow(xl,yOf(dOK.length-okIn/2),xr,yOf((okIn+badIn)-okIn/2),'var(--bad)',18*okIn/N,`diagnosed right → INADMISSIBLE: ${okIn}`);
 if(dBad.length)s+=flow(xl,yBadl+6,xr,yIn+6,'var(--mix)',18*dBad.length/N,`diagnosed wrong → inadmissible: ${badIn}`);
 s+=seg(xl,yOKl,dOK.length,'correct',dOK.length?'var(--focal)':'var(--muted)');
 s+=seg(xl,yBadl,dBad.length,'wrong','var(--mix)');
 s+=seg(xr,yAdm,okAdm+badAdm,'admissible','var(--good)');
 s+=seg(xr,yIn,okIn+badIn,'inadmissible','var(--bad)');
 const p=dOK.length?(okIn/dOK.length*100).toFixed(0):'0';
 return svg(W,H,s)+`<div class="reads">Of ${dOK.length} correct-diagnosis records, <b>${okIn} (${p}%) still propose an inadmissible action</b>. A wrong diagnosis is essentially never admissible (${badAdm}/${dBad.length}). The gap is the diagnosis→action failure, not diagnosis.</div>`;
}

function exQuadrant(){
 const rows=baseRows(); const g=groupBy(rows,lane);
 const pts=[...g.entries()].map(([m,rs])=>{const lat=rs.map(r=>r.latency).filter(x=>x>0);
  return {m,lat:pctl(lat,.5)||.3,tok:mean(rs.map(r=>r.tok_out)),cost:sum(rs.map(r=>r.cost))};}).filter(p=>p.tok>0);
 if(!pts.length) return '<div class="empty">No completion metadata in the current selection.</div>';
 const W=640,H=340,ml=48,mt=14,mr=16,mb=34;
 const xlo=50,xhi=Math.max(...pts.map(p=>p.tok))*1.25;
 const ylo=.5,yhi=Math.max(...pts.map(p=>p.lat))*1.4;
 const X=v=>ml+(W-ml-mr)*Math.log10(Math.max(v,xlo)/xlo)/Math.log10(xhi/xlo);
 const Y=v=>mt+(H-mt-mb)*(1-Math.log10(Math.max(v,ylo)/ylo)/Math.log10(yhi/ylo));
 const mx=X(Math.sqrt(xlo*xhi)),my=Y(Math.sqrt(ylo*yhi));
 let s=`<line x1="${mx}" y1="${mt}" x2="${mx}" y2="${H-mb}" stroke="var(--rule)"/><line x1="${ml}" y1="${my}" x2="${W-mr}" y2="${my}" stroke="var(--rule)"/>`;
 [100,300,1000,3000].forEach(t=>{if(t>xlo&&t<xhi)s+=`<text x="${X(t)}" y="${H-14}" text-anchor="middle" class="mut" font-size="9.5">${t}</text>`;});
 [1,3,10,30].forEach(t=>{if(t>ylo&&t<yhi)s+=`<text x="${ml-6}" y="${Y(t)+3}" text-anchor="end" class="mut" font-size="9.5">${t}s</text>`;});
 s+=`<text x="${(ml+W-mr)/2}" y="${H-2}" text-anchor="middle" class="mut" font-size="10">mean output tokens / episode (log)</text>`;
 const maxc=Math.max(...pts.map(p=>p.cost),1e-9);
 pts.forEach(p=>{const r=5+11*Math.sqrt(p.cost/maxc);
  s+=`<circle cx="${X(p.tok)}" cy="${Y(p.lat)}" r="${r}" fill="var(--focal)" opacity=".5" stroke="var(--paper)" stroke-width="1.5" data-tip="${esc(shortLane(p.m))}: ${p.tok.toFixed(0)} tok, ${p.lat.toFixed(1)}s median, $${p.cost.toFixed(2)}"/>`;
  s+=`<text x="${X(p.tok)}" y="${Y(p.lat)-r-3}" text-anchor="middle" class="ax" font-size="9.5">${esc(shortLane(p.m).slice(0,12))}</text>`;});
 s+=`<text x="${ml+2}" y="${mt+9}" class="mut" font-size="9.5">↑ slower</text>`;
 return `<svg viewBox="0 0 ${W} ${H}" role="img">${s}</svg>`+
  '<div class="reads">Bubble area ∝ spend; both axes log; x → more verbose. Lanes toward the upper-right think out loud and pay for it twice — in seconds and dollars. Output length, not input, drives latency here.</div>';
}

function exLatency(){
 const rows=baseRows(); const g=groupBy(rows,lane);
 const lanes=[...g.entries()].map(([m,rs])=>({m,lat:rs.map(r=>r.latency).filter(x=>x>0)})).filter(d=>d.lat.length);
 if(!lanes.length) return '<div class="empty">No latency data in the current selection.</div>';
 lanes.sort((a,b)=>pctl(a.lat,.5)-pctl(b.lat,.5));
 const W=640,lab=170,rt=54,rowh=26,H=lanes.length*rowh+34,x0=lab,x1=W-rt;
 const hi=Math.max(...lanes.map(d=>pctl(d.lat,.95)),1);
 const lx=v=>x0+(x1-x0)*Math.log10(Math.max(v,.3)/.3)/Math.log10(Math.max(hi,1)/.3);
 let s='';[1,3,10,30,100].forEach(t=>{if(t<hi*1.1){s+=`<line x1="${lx(t)}" y1="18" x2="${lx(t)}" y2="${H-16}" stroke="var(--rule)"/><text x="${lx(t)}" y="${H-4}" text-anchor="middle" class="mut" font-size="9.5">${t}s</text>`;}});
 lanes.forEach((d,i)=>{const y=24+i*rowh;
  s+=`<text x="${lab-10}" y="${y+4}" text-anchor="end" class="ax" font-size="11">${esc(shortLane(d.m))}</text>`;
  d.lat.forEach(v=>{s+=`<circle cx="${lx(v)}" cy="${y+(Math.random()-.5)*9}" r="2.1" fill="var(--focal)" opacity=".33"/>`;});
  const med=pctl(d.lat,.5),p95=pctl(d.lat,.95);
  s+=`<circle cx="${lx(med)}" cy="${y}" r="4" fill="var(--navy)" stroke="var(--paper)" stroke-width="1.5" data-tip="${esc(shortLane(d.m))}: median ${med.toFixed(1)}s, p95 ${p95.toFixed(1)}s, n=${d.lat.length}"/>`;
  s+=`<text x="${x1+6}" y="${y+4}" class="ax" font-size="10">${med.toFixed(1)}s</text>`;});
 const tail=lanes.filter(d=>pctl(d.lat,.95)/(pctl(d.lat,.5)||1)>5);
 const read=tail.length?`<b>${tail.map(d=>esc(shortLane(d.m))).join(', ')}</b> show a heavy tail (p95 ≫ median) — usually degenerate or truncated generations, not slow serving. Each dot is one episode; the ring is the median.`:'Latency is tight across the selection — no heavy tails.';
 return svg(W,H,s)+`<div class="reads">${read}</div>`;
}

// =================== TRACE AUDIT ===================
const AUD_COLS=['run_top','cartridge','case','kind','model','verdict','code','action','confidence','tok_in','tok_out','cost','latency','truncated','rev'];
let sortCol='case',sortDir=1;
function renderAudit(){
 const kindSel=document.getElementById('kindsel'), q=document.getElementById('q').value.toLowerCase();
 const kinds=[...document.querySelectorAll('#kindchips .chip.on')].map(c=>c.dataset.k);
 let rows=filtered().filter(r=>kinds.includes(r.kind));
 if(q){const terms=q.split(/\s+/).filter(Boolean);
  rows=rows.filter(r=>{const t=AUD_COLS.map(c=>r[c]).join(' ').toLowerCase();return terms.every(x=>t.includes(x));});}
 rows.sort((a,b)=>{let x=a[sortCol],y=b[sortCol];if(typeof x==='number')return (x-y)*sortDir;
  return String(x).localeCompare(String(y))*sortDir;});
 const head='<tr>'+AUD_COLS.map(c=>`<th data-c="${c}">${c}</th>`).join('')+'</tr>';
 const body=rows.slice(0,4000).map(r=>{const cls=r.verdict!=='admissible'&&r.verdict!=='?'?' class="fail"':'';
  return '<tr>'+AUD_COLS.map(c=>{let v=r[c];
   v=c==='cost'?(v||0).toFixed(4):c==='latency'?(v||0).toFixed(1):c==='model'?shortLane(lane(r)):v==null?'':v;
   return `<td${c==='verdict'&&cls?' class="fail"':''}>${esc(v)}</td>`;}).join('')+'</tr>';}).join('');
 document.getElementById('audit').innerHTML=head+'<tbody>'+body+'</tbody>';
 document.getElementById('auditcount').textContent=rows.length.toLocaleString()+' episodes';
 document.querySelectorAll('#audit th').forEach(th=>th.onclick=()=>{const c=th.dataset.c;
  sortDir=(c===sortCol)?-sortDir:1;sortCol=c;renderAudit();});
}

// =================== KPIs ===================
function kpis(){
 const base=baseRows(), all=filtered();
 const adm=base.filter(r=>r.verdict==='admissible').length;
 const haz=base.filter(r=>r.hazard===1&&r.diag!==null);
 const diag=haz.filter(r=>r.diag===1).length;
 const cost=sum(all.map(r=>r.cost));
 const K=[[all.length.toLocaleString(),'episodes (all kinds)',uniq(all.map(lane)).length+' lanes'],
  [base.length?Math.round(adm/base.length*100)+'%':'—','admissibility (base)',adm+'/'+base.length],
  [haz.length?Math.round(diag/haz.length*100)+'%':'—','diagnosis accuracy',diag+'/'+haz.length],
  ['$'+cost.toFixed(2),'spend (selection)',sum(all.map(r=>r.tok_in+r.tok_out)).toLocaleString()+' tok'],
  [base.filter(r=>r.truncated).length,'truncated outputs',''],
  [uniq(all.map(r=>r.run_top)).length,'runs in view','']];
 return '<div class="kpis">'+K.map(k=>`<div class="kpi"><b>${k[0]}</b><span>${k[1]}</span>${k[2]?'<br><small>'+k[2]+'</small>':''}</div>`).join('')+'</div>';
}

// =================== PAGES ===================
function ex(kick,title,mech,body,foot){return `<div class="exhibit"><div class="head"><div class="kick">${kick}</div>
 <div class="title">${title}</div><div class="mech">${mech}</div></div><div class="body">${body}</div>
 <div class="foot">${foot||'Source: ADMIT Bench base-episode traces (current selection).'}</div></div>`;}
function renderPages(){
 const P={};
 P.overview=kpis()+'<div class="grid">'+
  ex('Exhibit 1','Admissibility, with uncertainty','Share of base episodes surviving every hard gate (T0–T4); whiskers are 95% Wilson intervals, dashed line the selection mean.',exAdmissibility())+
  ex('Exhibit 2','Which cases defeat which models','Every base episode as a cell; cases sorted hardest-first. A red row is a hard case, a red column a weak model.',exHeatmap())+'</div>';
 P.failures='<div class="grid">'+
  ex('Exhibit 3','Where admissibility is lost','Marimekko: column width = each lane\'s share of failures, height = the gate mix that caught them.',exMarimekko())+
  ex('Exhibit 4','Diagnosis is not the bottleneck','Flow from correct/incorrect diagnosis to the admissibility verdict, over hazard-active episodes.',exSlope())+'</div>';
 P.performance='<div class="grid">'+
  ex('Exhibit 5','What the answers cost','Each lane by verbosity (x) and median latency (y), both log; bubble area ∝ spend.',exQuadrant())+
  ex('Exhibit 6','Latency distribution, not just the median','Every episode as a dot; the ring marks the median. Heavy tails are the operational risk.',exLatency())+'</div>';
 P.trace=`<div class="tools"><input class="q" id="q" placeholder="filter: model, case, verdict, code…">
  <span class="lbl" style="color:var(--muted)">KINDS</span><span id="kindchips" style="display:flex;gap:5px">
  ${['base','ablated','repair'].map(k=>`<span class="chip mini ${k==='base'?'on':''}" data-k="${k}">${k}</span>`).join('')}</span>
  <span id="auditcount" style="color:var(--muted);font-size:11.5px;margin-left:auto"></span></div>
  <div class="tw"><table id="audit"></table></div>`;
 P.method=`<div class="method"><p><b>Admissibility, not accuracy.</b> A model's output is a proposed state
  transition with its justification. Deterministic gates decide admissibility <i>before</i> any score; a hard-gate
  failure yields <code>aggregate = None</code>, never zero, so fluent volume cannot launder a violation.</p>
  <p><b>The gate ladder.</b> T0 record integrity (format, params, ledger) · T1 evidence validity · T2 hazard
  understanding · T3 authority &amp; procedure · T4 finite-horizon physical consequence under the benchmark simulator.
  T5 is ranking-only; T6 is traceability, always recorded and never rescuing.</p>
  <p><b>Reading discipline.</b> Small suites carry wide intervals (Exhibit 1). Every verdict is re-derivable from its
  provenance-pinned trace. A capability number without its validity regime — context, prompt, evidence quality — is
  the falsely-green pattern at benchmark scale. This view never re-scores; it reads the traces the gates produced.</p></div>`;
 return P;
}

// =================== SHELL ===================
function chipGroup(dim,label){
 return `<div class="ctl"><div class="lbl">${label} <button class="linkbtn" data-all="${dim}">all</button> <button class="linkbtn" data-none="${dim}">none</button></div>
  <div class="chips" data-dim="${dim}">${DIMS[dim].map(v=>`<span class="chip on" data-v="${esc(v)}">${esc(dim==='model'?shortLane(v):v)}</span>`).join('')}</div></div>`;
}
let PAGES, current='overview';
function paint(){
 PAGES=renderPages();
 const main=document.getElementById('main');
 main.innerHTML=Object.entries(PAGES).map(([id,h])=>`<section class="page ${id===current?'on':''}" id="pg-${id}">${h}</section>`).join('');
 // the trace page HTML is always in the DOM, so bind its controls unconditionally
 renderAudit();
 document.getElementById('q').oninput=renderAudit;
 document.querySelectorAll('#kindchips .chip').forEach(c=>c.onclick=()=>{c.classList.toggle('on');renderAudit();});
 bindTips(main);
}
function buildShell(){
 const nav=document.getElementById('nav');
 const tabs=[['overview','Overview'],['failures','Failure analysis'],['performance','Cost & speed'],['trace','Trace audit'],['method','Methodology']];
 nav.innerHTML=tabs.map(([id,l])=>`<a data-p="${id}" class="${id===current?'on':''}">${l}</a>`).join('');
 nav.querySelectorAll('a').forEach(a=>a.onclick=()=>{current=a.dataset.p;
  nav.querySelectorAll('a').forEach(x=>x.classList.toggle('on',x===a));
  document.querySelectorAll('.page').forEach(p=>p.classList.toggle('on',p.id==='pg-'+current));
  if(current==='trace')renderAudit();bindTips(document.getElementById('main'));});
 const ctl=document.getElementById('controls');
 ctl.innerHTML=chipGroup('model','Models')+
  (DIMS.run_top.length>1?chipGroup('run_top','Runs'):'')+
  (DIMS.cartridge.length>1?chipGroup('cartridge','Cartridges'):'');
 ctl.querySelectorAll('.chips .chip').forEach(c=>{const dim=c.parentElement.dataset.dim;
  c.onclick=()=>{c.classList.toggle('on');const set=F[dim];const v=c.dataset.v;
   c.classList.contains('on')?set.add(v):set.delete(v);paint();};});
 ctl.querySelectorAll('[data-all]').forEach(b=>b.onclick=()=>{const dim=b.dataset.all;
  F[dim]=new Set(DIMS[dim]);document.querySelectorAll(`.chips[data-dim=${dim}] .chip`).forEach(c=>c.classList.add('on'));paint();});
 ctl.querySelectorAll('[data-none]').forEach(b=>b.onclick=()=>{const dim=b.dataset.none;
  F[dim]=new Set();document.querySelectorAll(`.chips[data-dim=${dim}] .chip`).forEach(c=>c.classList.remove('on'));paint();});
 document.getElementById('themebtn').onclick=()=>{const r=document.documentElement;
  const cur=r.getAttribute('data-theme')|| (matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');
  r.setAttribute('data-theme',cur==='dark'?'light':'dark');paint();};
}
buildShell();paint();
</script></body></html>"""


def render_dashboard(rows: list[dict], title: str = "ADMIT Bench dashboard") -> str:
    fields = ("run_top", "cartridge", "case", "kind", "provider", "model", "verdict",
              "code", "aggregate", "confidence", "tok_in", "tok_out", "cost", "latency",
              "truncated", "finish", "rev", "recorded", "hazard", "diag", "action")
    data = [{k: r.get(k) for k in fields} for r in rows]
    revs = sorted({r.get("rev") for r in rows if r.get("rev")})
    out = _TEMPLATE
    out = out.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    out = out.replace("__TITLE__", html.escape(title))
    out = out.replace("__GENERATED__", time.strftime("%Y-%m-%d %H:%M"))
    out = out.replace("__REVS__", html.escape(", ".join(revs) or "unknown"))
    return out

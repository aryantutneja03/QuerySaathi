"""Produce two offline HTML demos after running python querysaathi.py."""
from querysaathi import ROOT, World, evaluate, json

LIVE = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>QuerySaathi • Try the model</title>
<style>
*{box-sizing:border-box}body{background:#f5f5ec;color:#162f2b;font:16px/1.55 system-ui,sans-serif;margin:0}main{width:min(1080px,92vw);margin:0 auto 50px}
header,.flex{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px}header{padding:25px 0;border-bottom:1px solid #ced5c7;font-size:21px;letter-spacing:-.8px;font-weight:700}header b:before{content:"";display:inline-block;background:linear-gradient(140deg,#18ad87 50%,#153c38 50%);width:21px;height:21px;border-radius:50% 50% 0;margin-right:10px;vertical-align:-3px}
small,label,.cap{font:700 12px/1.6 monospace;letter-spacing:.7px;text-transform:uppercase}header small{color:#13644e}h1{font-size:clamp(32px,5vw,56px);letter-spacing:-.045em;line-height:1.09;margin:36px 0 12px}p{color:#50615a;margin:0 0 20px}.split{display:grid;grid-template-columns:1fr 1.12fr;gap:18px}section{min-width:0;border-radius:18px;padding:24px;background:white;border:1px solid #dfe3d6}
textarea{font:500 19px/1.5 system-ui,sans-serif;border:1px solid #bdcfc3;border-radius:10px;display:block;width:100%;min-height:128px;resize:vertical;margin:10px 0 12px;background:#fbfcf8;color:#18352e;padding:13px}
textarea:focus-visible,button:focus-visible{outline:3px solid #f9b85a}button{border:1px solid #ccdacf;padding:9px 13px;font:500 14px system-ui,sans-serif;background:transparent;color:inherit;border-radius:9px;cursor:pointer}button:hover{background:#e3f3e8}button.primary{background:#11634e;color:white;display:block;width:100%;font-size:16px;font-weight:650;padding:13px;margin:6px 0 22px}button.primary:hover{background:#13493b}
#samples{display:flex;flex-wrap:wrap;gap:7px;margin:10px 0 18px}#output{background:#0e302a;color:#e6f2e9;border-color:#0e302a}#output button{color:#e0ffeb;border-color:#537970}#output button:hover{background:#235347}
pre{padding:18px 0;margin:0;border-bottom:1px solid #42655d;white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.65 ui-monospace,monospace;color:#a5f1c3;min-height:150px}
dl{display:grid;grid-template-columns:92px 1fr;gap:8px 10px;font-size:14px}dd{margin:0}dt{color:#a1bdb6}#notice{color:#fee4a5;font-size:14px;margin-bottom:0}
details{margin:10px 0;font-size:14px}summary{font-weight:600;cursor:pointer}details p{margin:8px 0 0}.bottom{margin-top:18px;font-size:14px;max-width:850px}
@media(max-width:760px){.split{grid-template-columns:1fr}section{padding:17px}header{font-size:18px}header small{font-size:10px}h1{margin-top:24px}}
</style>
<main><header><b>QuerySaathi</b><small>● On-device inference</small></header>
<h1>Ask a retail question.</h1>
<p>Try Hinglish, Hindi or English. A local classifier reads your question and a SQL compiler builds the query.</p>
<div class="split">
<section><form id="ask"><label for="q">Your question</label>
<textarea id="q" maxlength="380" required>Punjab pichle mahine net sales kitni hui</textarea>
<button class="primary">Generate SQL →</button></form>
<div class="cap">Try a different question</div><div id="samples"></div>
<details open><summary>Scope of the demo</summary><p>Choose Punjab, Haryana, Delhi, Gujarat or Kerala. Use last month, last 30 days or all dates. The reference day is 16 December 2026. Amounts are whole INR. Only delivered orders count.</p></details>
<details><summary>SQLite tables</summary><p>orders(id, customer_id, state, ordered_on, status, amount)</p><p>refunds(order_id, amount)</p><p>One order may have several refunds. Net sales subtract all of them exactly once.</p></details></section>
<section id="output" aria-live="polite"><div class="flex"><div class="cap" id="action">SQL prediction</div><button id="copy">Copy SQL</button></div><pre id="sql"></pre>
<dl><dt>Intent</dt><dd id="intent"></dd><dt>Region</dt><dd id="region"></dd><dt>Period</dt><dd id="window"></dd><dt>Parameter</dt><dd id="parameter"></dd></dl>
<p id="notice"></p></section></div>
<p class="bottom">This offline demo uses the local model trained on 1,188 synthetic examples. It generates SQL without executing it. Unfamiliar words can drop filters or change the meaning. Check the region, period and metric before using any query.</p></main>
<script>
const weights=/*WEIGHTS*/;
const regions={Punjab:'punjab|panjab|पंजाब',Delhi:'delhi|dilli|दिल्ली',Haryana:'haryana|हरियाणा',Gujarat:'gujarat|gujrat|गुजरात',Kerala:'kerala|keral|केरल'};
const dates={rolling:'(?:30|tees|तीस|thirty)\\s*(?:days?|din|दिन)',month:'\\bnov(?:ember)?\\b|नवंबर|months?|mahin\\w*|maheen\\w*|महीन\\S*'};
const units={one:'1',ek:'1','एक':'1',two:'2','दो':'2',three:'3',teen:'3','तीन':'3',five:'5','पांच':'5','डेढ़':'1.5',dedh:'1.5',fifty:'50',pachaas:'50'};
function amount(t) {
 const s=t.replace(/[?!।]/g,' ').split(/\s+/).map(w=>Object.hasOwn(units,w)?units[w]:w).join(' ');
 const m=s.match(/(\d+(?:\.\d+)?)\s*(crores?|cr\b|करोड़|lakhs?|lacs?|लाख|k\b|thousand|haza+r|हजार|हज़ार)?/);
 if(!m)return 0;const u=m[2]||'';
 return Math.floor(Number(m[1])*(!u?1:/^(cr|करोड़)/.test(u)?1e7:/^(l|लाख)/.test(u)?1e5:1000))
}
function predict(q){
 let t=q.normalize("NFC").toLowerCase().replace(/(\d),(?=\d)/g,'$1'),state='',period='all';
 for(const [s,r] of Object.entries(regions)){if(new RegExp(r).test(t)){state=s;t=t.replace(new RegExp(r,'g'),' ');break}}
 for(const [s,r] of Object.entries(dates)){if(new RegExp(r).test(t)){period=s;t=t.replace(new RegExp(r,'g'),' ');break}}
 t=t.trim().replace(/\s+/g,' ');
 const tokens=t.match(/[a-z0-9]+|[\u0900-\u097F]+/g)||[],counts=new Map();
 const add=f=>counts.set(f,(counts.get(f)||0)+1);
 tokens.forEach(w=>add('w:'+w));const line=' '+tokens.join(' ')+' ';
 for(let n of [3,4,5])for(let j=0;j<=line.length-n;j++) add('c:'+line.slice(j,j+n));
 tokens.slice(1).forEach((w,i)=>add('b:'+tokens[i]+' '+w));
 let norm=0;let score=weights.bias.map(()=>0);
 for(const [f,c] of counts){const v=weights.terms[f];if(!v)continue;
 const x=(1+Math.log(c))*v[0];norm+=x*x;score=score.map((a,j)=>a+x*v[j+1])}
 score=score.map((a,j)=>weights.bias[j]+a/(Math.sqrt(norm)||1));
 let intent=weights.classes[score.indexOf(Math.max(...score))];
 const n=['top','above'].includes(intent)?amount(t):0;
 if(!norm||(intent==='top'&&(n<1||n>100))||(intent==='above'&&(n<=0||n>1e12)))intent='unsupported';
 const delta=score.slice().sort((x,y)=>y-x);return {intent,state,period,n,gap:delta[0]-delta[1],sql:query(intent,state,period,n)}
}
function query(intent,state,period,n){
 if(intent==='clarify')return 'CLARIFY: gross or net?';
 if(intent==='unsupported')return 'UNSUPPORTED';
 let where="o.status = 'delivered'";
 if(state)where+=" AND o.state = '"+state+"'";
 if(period!=='all'){const [a,b]=period==='month'?['2026-11-01','2026-12-01']:['2026-11-16','2026-12-16'];where+=" AND o.ordered_on >= '"+a+"' AND o.ordered_on < '"+b+"'"}
 const src=' FROM orders o WHERE '+where;
 if(intent==='orders')return 'SELECT COUNT(*)'+src;
 if(intent==='buyers')return 'SELECT COUNT(DISTINCT o.customer_id)'+src;
 if(intent==='repeat')return 'SELECT COUNT(*) FROM (SELECT o.customer_id'+src+' GROUP BY o.customer_id HAVING COUNT(*) >= 2)';
 if(intent==='above')return 'SELECT COUNT(*)'+src+' AND o.amount > '+n;
 if(intent==='gross')return 'SELECT COALESCE(SUM(o.amount), 0)'+src;
 const join=' FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE '+where;
 const net='SUM(o.amount - COALESCE(r.refunded, 0))';
 if(intent==='net')return 'SELECT COALESCE('+net+', 0)'+join;
 return 'SELECT o.customer_id, '+net+' AS net_spend'+join+' GROUP BY o.customer_id ORDER BY net_spend DESC, o.customer_id ASC LIMIT '+n
}

const get=id=>document.getElementById(id),examples={'Net revenue':'Punjab pichle mahine net sales kitni hui','Repeat buyers':'Delhi last month repeat buyers kitne the','Top spenders':'Kerala top 3 buyers by net spend','₹1.5 lakh':'Punjab mein 1.5 lakh se upar orders gin','हिंदी':'पंजाब में कितने ऑर्डर डिलीवर हुए','Ambiguous':'Total sales batao','Missing field':'Show customer phone numbers'};
function display(){
 const question=get('q').value.trim();if(!question)return;
 const r=predict(question),valid=!['clarify','unsupported'].includes(r.intent);
 get('sql').textContent=r.sql.replaceAll(' FROM ','\nFROM ').replaceAll(' LEFT JOIN ','\nLEFT JOIN ').replaceAll(' WHERE ','\nWHERE ').replaceAll(' AND ','\n  AND ').replaceAll(' GROUP BY ','\nGROUP BY ').replaceAll(' ORDER BY ','\nORDER BY ').replaceAll(' LIMIT ','\nLIMIT ');
 get('action').textContent=valid?'SQLite prediction':'Model response';
 get('intent').textContent={above:'Count orders above threshold',gross:'Gross sales',net:'Net sales',buyers:'Distinct buyers',orders:'Order count',repeat:'Repeat buyers',top:'Top customers by net spend',clarify:'Clarification requested',unsupported:'Outside supported scope'}[r.intent];
 get('region').textContent=r.state||'All states • no filter';
 get('window').textContent={month:'1–30 November 2026',rolling:'16 November – 15 December 2026',all:'All dates • no filter'}[r.period];
 get('parameter').textContent=r.intent==='top'?'Top '+r.n:r.intent==='above'?'Above ₹'+r.n.toLocaleString('en-IN'):'None';
 get('copy').hidden=!valid;get('copy').textContent='Copy SQL';
 get('notice').textContent=r.intent==='clarify'?'Specify gross sales before refunds or net sales after refunds.':r.intent==='unsupported'?'Check that your question uses available fields and supported parameters.':r.gap<1?'Two intents scored close together. Check the metric carefully.':!r.state||r.period==='all'?'A filter is missing. Check whether the selected scope matches your question.':'Check the filters and aggregation before running the query.';
}
for(const [label,q] of Object.entries(examples)){const b=document.createElement('button');b.textContent=label;b.onclick=()=>{get('q').value=q;display()};get('samples').append(b)}
get('ask').onsubmit=e=>{e.preventDefault();display()};get('q').oninput=()=>{get('copy').hidden=true;get('sql').textContent='Generate SQL to update the result.';for(const s of ['intent','region','window','parameter','notice'])get(s).textContent=''};
get('copy').onclick=async()=>{try{await navigator.clipboard.writeText(get('sql').textContent);get('copy').textContent='Copied'}catch{const sel=window.getSelection();sel.selectAllChildren(get('sql'));get('copy').textContent='Press Ctrl/Cmd + C'}};display()
</script></html>
"""

REPORT = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>QuerySaathi • Evaluation lab</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#132b2b;background:#f6f6ef;font:15px/1.5 system-ui,sans-serif}main,header{max-width:1140px;margin:auto;padding:0 28px}header,nav,.line{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{padding-top:24px;padding-bottom:20px;border-bottom:1px solid #ccd6cf}header strong{font-size:21px;letter-spacing:-.8px}header span,.tag{font:700 11px/1.5 monospace;letter-spacing:1px;text-transform:uppercase}header strong:before{content:"";display:inline-block;background:linear-gradient(140deg,#18ad87 50%,#153c38 50%);width:21px;height:21px;border-radius:50% 50% 0;margin-right:10px;vertical-align:-3px}
h1{font-size:clamp(33px,5vw,60px);max-width:840px;line-height:1.08;letter-spacing:-.055em;margin:36px 0 12px}h2{font-size:24px;line-height:1.3;letter-spacing:-.7px;margin:10px 0}p{margin:8px 0 18px;color:#465d57;max-width:780px}section{padding:23px 0}button,select,input{border:1px solid #c5d4cc;background:white;border-radius:8px;color:#16322f;padding:10px 13px;font:inherit;max-width:100%}button,select{cursor:pointer}button:hover,button:focus-visible{border-color:#008365}button[aria-pressed=true]{background:#173d37;color:white;border-color:#173d37}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:26px}article,.pad{padding:20px;background:white;border:1px solid #d8dfd6;border-radius:14px}article{cursor:pointer}article.sel{border:2px solid #0e8063;padding:19px}article strong{font-size:34px;display:block;letter-spacing:-1.5px}small{color:#496259}progress{appearance:none;width:100%;height:7px;margin:9px 0 12px;border:none;background:#e5eae6;border-radius:5px}progress::-webkit-progress-bar{background:#e5eae6;border-radius:5px}progress::-webkit-progress-value{background:#108768;border-radius:5px}nav{justify-content:flex-start;margin-top:28px;gap:8px}#columns{display:grid;grid-template-columns:minmax(240px,35%) minmax(0,1fr);gap:14px}.stack{display:flex;flex-direction:column;gap:10px;min-width:0}#list{overflow:auto;height:490px;display:grid;align-content:start;gap:6px}#list button{text-align:left;font-size:14px;display:grid;gap:4px}#list span{font:700 11px monospace}.pass{color:#05785b}.fail{color:#ae3c18}#list button[aria-pressed=true] span{color:#f1eaaa}pre{font:13px/1.65 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#102f2b;color:#dbf4df;border-radius:9px;padding:15px;margin:8px 0 18px}.results{display:grid;grid-template-columns:1fr 1fr;gap:10px}.results div{background:#f1f4ee;border-radius:8px;padding:12px;overflow-wrap:anywhere}.results b{display:block;font-size:18px;margin-top:5px}details{margin-top:17px}summary{cursor:pointer;font-weight:600}#trap{background:#163932;color:#fff;padding:24px;border-radius:15px}#trap p,#trap small{color:#d6e6de}#trap .results div{background:#234c43}#trap .results b{font-size:32px}.muted{font-size:13px;color:#536960}footer{padding:15px 0 35px;border-top:1px solid #c5d4cc}button{text-wrap:pretty}[hidden]{display:none!important}@media(max-width:710px){.grid,#columns{grid-template-columns:1fr}header,main{padding-left:15px;padding-right:15px}#list{height:185px}.grid{gap:7px}article,article.sel{padding:11px 14px}article strong{font-size:24px;display:inline;margin-left:10px}progress{margin:5px 0;display:block}h2{font-size:19px}.pad{padding:14px}.results{grid-template-columns:1fr}}
</style>
<header><strong>QuerySaathi</strong><span>Retail SQL &nbsp; / &nbsp; Local benchmark</span></header>
<main><h1>Does the SQL answer the right question?</h1>
<p>Explore 48 retail questions in Hinglish, Hindi and English. Each SQL answer has to match an independent calculation on five databases. Ten questions call for clarification or a refusal.</p>
<div class="grid" id="cards"></div>
<nav><button id="cases" aria-pressed="true">Explore predictions</button><button id="refund" aria-pressed="false">See the refund error</button></nav>
<section id="columns"><div class="stack"><input id="search" type="search" placeholder="Search questions or SQL…" aria-label="Search questions or SQL"><select id="filter" aria-label="Filter predictions"><option value="all">All predictions</option><option value="fail">Misses only</option><option value="correct">Matches only</option><option value="guard">Clarify or decline</option><option value="change">Different from English baseline</option></select><small id="count"></small><div id="list"></div></div>
<div id="detail" class="pad"></div></section>
<section id="example" hidden><div id="trap"><div class="tag">Database 01 / Punjab / Order-level arithmetic</div><h2>Two refunds can double the sale.</h2><p>Joining each refund separately repeats the order amount. Select an order to compare the two calculations before applying date or status filters.</p><select id="pick" aria-label="Choose an example order"></select><p id="calc"></p><div class="results"><div><small>Direct join</small><b id="wrong"></b></div><div><small>Aggregate refunds first</small><b id="right" style="color:#9ff4c9"></b></div></div><p id="note"></p></div><h2>One refund total per order</h2><pre>SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0)
FROM orders o
LEFT JOIN (
    SELECT order_id, SUM(amount) AS refunded
    FROM refunds GROUP BY order_id
) r ON r.order_id = o.id
WHERE o.status = 'delivered'</pre></section>
<footer><details><summary>How to read these results</summary><p>These are recorded local predictions. Three TF–IDF logistic regression classifiers share a date, amount and state parser and a fixed SQL compiler. The English model uses 432 examples. Both multilingual models use 1,188 examples. The hybrid adds character n-grams and word pairs. All training data is synthetic.</p><p>A pair passes only if both neighboring questions pass. SQL results must match ordered rows across an empty database, a hand-built edge case and three seeded stores. The displayed result uses seed 42. Date anchor is 16 December 2026. This is a small, author-designed diagnostic and does not measure Adaption training or general database performance.</p></details></footer>
</main>
<script>
const [reports,trap]=/*DATA*/;
const $=id=>document.getElementById(id),keys=Object.keys(reports),labels=['English only','Multilingual · words','Multilingual · hybrid'];
let key=keys[2],chosen='Q02';
function el(tag,t){const e=document.createElement(tag);e.textContent=t;return e}
function cards(){$('cards').replaceChildren();keys.forEach((k,i)=>{let a=el('article',''),m=reports[k].metrics;a.className=k===key?'sel':'';a.setAttribute('role','button');a.tabIndex=0;a.setAttribute('aria-pressed',String(k===key));a.append(el('span',labels[i]),el('strong',m.overall.join(' / ')));let bar=el('progress','');bar.value=m.overall[0];bar.max=m.overall[1];a.append(bar,el('small',m.sql.join('/')+' SQL  ·  '+m.fallback.join('/')+' responses  ·  '+m.pairs.join('/')+' pairs'));a.onclick=()=>{key=k;cards();render()};a.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();a.click();$('cards').children[i].focus()}};$('cards').append(a)})}
function result(v){if(typeof v==='string')return v;if(!v?.length)return 'No rows';if(v[0].length===1)return v[0][0].toLocaleString('en-IN');return v.map(r=>'#'+r[0]+' · ₹'+r[1].toLocaleString('en-IN')).join(' / ')}
function show(r){const d=$('detail');d.replaceChildren();if(!r){d.append(el('p','No matching cases. Try another filter.'));return}
let tag=el('span',r.id+' / '+(r.passed?'PASS':'MISS')+' / '+r.spec[0]);tag.className='tag '+(r.passed?'pass':'fail');d.append(tag,el('h2',r.question));
let pair=reports[key].details[(Number(r.id.slice(1))-1)^1],btn=el('button','Compare with '+pair.id+' →');btn.onclick=()=>{chosen=pair.id;$('filter').value='all';$('search').value='';render();$('list').querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest'})};d.append(btn,el('p',r.passed?'Matches on all five fixtures or gives the required response.':'Mismatch across the benchmark. Compare the expected answer below.'));let div=el('div','');div.className='results';for(let [label,value] of [['Predicted · seed 42',r.example],['Expected · seed 42',r.expected]]){let v=el('div','');v.append(el('small',label),el('b',result(value)));div.append(v)}d.append(div,el('p','Model output'),el('pre',r.predicted));let info=el('details','');info.open=!r.passed;info.append(el('summary','Reference answer'),el('pre',r.answer));d.append(info)}
function render(){const f=$('filter').value,term=$('search').value.toLowerCase();const items=reports[key].details.filter((r,i)=>[r.question,r.predicted,r.id].join(' ').toLowerCase().includes(term)&&(f==='all'||f==='fail'&&!r.passed||f==='correct'&&r.passed||f==='guard'&&['unsupported','clarify'].includes(r.spec[0])||f==='change'&&r.passed!==reports.english.details[i].passed));$('count').textContent=items.length+' cases · '+labels[keys.indexOf(key)];if(!items.some(r=>r.id===chosen))chosen=items[0]?.id;$('list').replaceChildren();for(const r of items){let b=el('button','');let t=el('span',r.id+' / '+(r.passed?'PASS':'MISS'));t.className=r.passed?'pass':'fail';b.append(t,document.createTextNode(r.question));b.setAttribute('aria-pressed',String(r.id===chosen));b.onclick=()=>{chosen=r.id;for(const v of $('list').children)v.setAttribute('aria-pressed',String(v===b));show(r)};$('list').append(b)}show(items.find(r=>r.id===chosen))}
function mode(on){$('columns').hidden=on;$('example').hidden=!on;$('cases').setAttribute('aria-pressed',String(!on));$('refund').setAttribute('aria-pressed',String(on))}
$('cases').onclick=()=>mode(false);$('refund').onclick=()=>mode(true);$('filter').onchange=render;$('search').oninput=render;
for(const [id] of trap)$('pick').add(new Option('Order #'+id,id));
const money=n=>'₹'+n.toLocaleString('en-IN');
function example(){let [id,gross,parts,wrong,right]=trap[$('pick').selectedIndex];$('calc').textContent='Order amount '+money(gross)+' · Refunds '+(parts.map(money).join(' + ')||'none');$('wrong').textContent=money(wrong);$('right').textContent=money(right);$('note').textContent=wrong===right?'No duplicate refund rows here. Both methods agree.':'The direct join overstates revenue by '+money(wrong-right)+'. Each refund needs to be subtracted, but the order value should appear just once.'}
$('pick').onchange=example;cards();render();example()
</script></html>
"""

def build_demos():
    weights = (ROOT/'weights.json').read_text(encoding='utf8')
    (ROOT/'QuerySaathi_Live.html').write_text(LIVE.replace('/*WEIGHTS*/', weights), encoding='utf8')
    reports={k:evaluate('results/'+k+'.jsonl') for k in ['english','word','multilingual']}
    d=World(1)
    trap=[]
    for oid in [1,6,11,16,21,26,31]:
        parts=[a for k,a in d.refunds if k==oid]
        gross=d.orders[oid-1][-1]
        trap.append([oid,gross,parts,gross*max(len(parts),1)-sum(parts),gross-sum(parts)])
    data=json.dumps([reports,trap],ensure_ascii=False).replace('</','<\\/')
    (ROOT/'QuerySaathi.html').write_text(REPORT.replace('/*DATA*/',data))

if __name__ == "__main__":
    build_demos()

{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const COST = {1:'var(--c1)',2:'var(--c2)',3:'var(--c3)',4:'var(--c4)',5:'var(--c5)',7:'var(--c7)'};
const TIER_ORDER = ['S+','S','A','B','C','D'];
const TIER_COL = {'S+':'var(--tS)',S:'var(--tS)',A:'var(--tA)',B:'var(--tB)',C:'var(--tC)',D:'var(--tD)'};
const TIER_TXT = {'S+':'Overpowered',S:'Bedst lige nu',A:'Stærk',B:'Solid',C:'OK',D:'Svag'};
const fmt = n => n == null ? '–' : Number(n).toFixed(2).replace('.', ',');
const pct = s => s ? String(s).replace('.', ',') : '–';
const games = n => n == null ? '–' : n >= 1e6 ? (n/1e6).toFixed(1).replace('.', ',') + ' mio.' : n >= 1e3 ? Math.round(n/1e3) + 'k' : n;
const avpCls = v => v == null ? '' : v <= 4.0 ? 'good' : v >= 4.6 ? 'bad' : '';
const store = {get(k){try{return localStorage.getItem(k)}catch{return null}}, set(k,v){try{localStorage.setItem(k,v)}catch{}}};

let D = null, ICON = {}, COSTOF = {}, IMGOF = {};
const portrait = (src, name) => src
  ? `<img class="pt" src="${esc(src)}" alt="" loading="lazy" width="128" height="128">`
  : `<span class="pt pt-x" aria-hidden="true">${esc((name||'?').slice(0,2))}</span>`;
const itemImg = (name, cls='it') => ICON[name]
  ? `<img class="${cls}" src="${esc(ICON[name])}" alt="${esc(name)}" title="${esc(name)}" loading="lazy" width="32" height="32">`
  : `<span class="${cls === 'it' ? 'it' : 'ph'}" title="${esc(name)}"></span>`;

function toast(msg){const t=$('#toast');t.textContent=msg;t.hidden=false;clearTimeout(toast.h);toast.h=setTimeout(()=>t.hidden=true,2200)}

/* ---------- comps ---------- */
let tierSel = new Set(), diffSel = new Set();
const DIFF = {1:'Let',2:'Mellem',3:'Svær'};
const diffBadge = g => g ? `<span class="diff d${g.difficulty.level}" title="Sværhedsgrad"><i></i><i></i><i></i>${esc(g.difficulty.label)}</span>` : '';
function styleOf(c){
  if (c.guide?.style) return c.guide.style;
  const n = c.name.toLowerCase();
  if (n.includes('reroll')) return 'Reroll';
  if (n.includes('vertical')) return 'Vertical';
  return 'Level op';
}
function renderComps(){
  const q = $('#cq').value.trim().toLowerCase();
  const list = D.comps.filter(c => (!tierSel.size || tierSel.has(c.tier)) &&
    (!diffSel.size || diffSel.has(c.guide?.difficulty?.label)) &&
    (!q || [c.name, ...c.units.map(u=>u.name), ...c.traits.map(t=>t.name)].join(' ').toLowerCase().includes(q)));
  const tiers = [...new Set(D.comps.map(c=>c.tier))].sort((a,b)=>TIER_ORDER.indexOf(a)-TIER_ORDER.indexOf(b));
  const html = tiers.map(t => {
    const cs = list.filter(c=>c.tier===t).sort((a,b)=>(a.avp??9)-(b.avp??9));
    if (!cs.length) return '';
    return `<section class="tier tier-${esc(t.replace('+','p'))}" style="--t:${TIER_COL[t]||'var(--tD)'}" aria-label="${esc(t)}-tier">
      <div class="tl-wrap"><div class="tl">${esc(t)}<small>${esc(TIER_TXT[t]||'')}</small></div></div>
      <div class="cards">${cs.map(compCard).join('')}</div></section>`;
  }).join('');
  $('#tiers').innerHTML = html || `<p class="empty">Ingen comps matcher “${esc(q)}”. Prøv et andet navn eller ryd søgningen.</p>`;
}
function compCard(c){
  const units = [...c.units].sort((a,b)=>(a.priority??99)-(b.priority??99) || (COSTOF[b.name]??b.cost)-(COSTOF[a.name]??a.cost));
  return `<article class="comp">
    <div class="comp-h"><div><h3>${esc(c.name)}</h3>
      <div class="tags">${diffBadge(c.guide)}<span class="tag style">${esc(styleOf(c))}</span>${c.tags.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div></div>
      ${c.code ? `<button class="copy" type="button" data-code="${esc(c.code)}" title="Kopiér til Team Planner i spillet">Kopiér kode</button>` : ''}</div>
    <div class="stats">
      <div class="stat"><b class="${avpCls(c.avp)}">${fmt(c.avp)}</b><span>Avg</span></div>
      <div class="stat"><b>${pct(c.top4)}</b><span>Top 4</span></div>
      <div class="stat"><b>${pct(c.win)}</b><span>Win</span></div>
      <div class="stat"><b>${pct(c.play)}</b><span>Spilles</span></div>
    </div>
    <div class="board">${units.map(u=>`<div class="unit${u.priority===1?' carry':''}" style="--c:${COST[COSTOF[u.name]??u.cost]||'var(--c1)'}">
      ${u.priority?`<span class="pr" title="Giv items i denne rækkefølge">${u.priority}</span>`:''}
      ${portrait(u.img || IMGOF[u.name], u.name)}
      <span class="un">${esc(u.name)}</span>
      ${u.items.length?`<span class="its">${u.items.map(i=>itemImg(i)).join('')}</span>`:''}</div>`).join('')}</div>
    <div class="traits">${c.traits.filter(t=>t.count>1).map(t=>`<span class="tr"><b>${t.count}</b> ${esc(t.name)}</span>`).join('')}</div>
    ${c.guide ? `<a class="go" href="#comp-${esc(c.id)}">Se guide <span aria-hidden="true">→</span></a>` : ''}
  </article>`;
}

/* ---------- comp guide ---------- */
const chip = (name, extra='') => `<span class="mini" style="--c:${COST[COSTOF[name]]||'var(--c1)'}">${portrait(IMGOF[name], name)}<span>${esc(name)}</span>${extra}</span>`;
function boardRow(units, prev){
  const p = new Set(prev||[]);
  return `<div class="row">${units.map(n=>chip(n, prev && !p.has(n) ? '<em class="new">ny</em>' : '')).join('')}</div>`;
}
function renderGuide(id){
  const c = D.comps.find(x=>x.id===id), g = c?.guide;
  const el = $('#compguide');
  if (!c){ el.innerHTML = `<p class="empty">Comp'en findes ikke længere i tier-listen. <a href="#comps">Tilbage til tier list</a></p>`; return; }
  document.title = `${c.name} · TFT Meta Tour`;
  const units = [...c.units].sort((a,b)=>(a.priority??99)-(b.priority??99) || (COSTOF[b.name]??b.cost)-(COSTOF[a.name]??a.cost));
  const early = g ? [...new Set((g.boards[0]?.units||units.map(u=>u.name)).filter(n=>(COSTOF[n]??9)<=2))] : [];
  let prev = null;
  const levels = (g?.boards||[]).map(b=>{ const r = `<div class="lv"><div class="lv-h"><b>Level ${b.level}</b><span>${Math.round(b.share*100)} % af spillene · avg <b class="${avpCls(b.avp)}">${fmt(b.avp)}</b></span></div>${boardRow(b.units, prev)}</div>`; prev = b.units; return r; }).join('');
  const itemList = (arr, core) => arr.map(i=>`<span class="ib${core?' core':''}">${itemImg(i.name,'ii')}<span>${esc(i.name)}</span>${core?'<em>Vigtig</em>':''}</span>`).join('');
  el.innerHTML = `
    <a class="back" href="#comps">← Tier list</a>
    <header class="g-head" style="--t:${TIER_COL[c.tier]||'var(--tD)'}">
      <div class="g-tier">${esc(c.tier)}</div>
      <div class="g-title"><h2>${esc(c.name)}</h2>
        <div class="tags">${diffBadge(g)}<span class="tag style">${esc(styleOf(c))}</span>${c.tags.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div></div>
      ${c.code ? `<button class="copy" type="button" data-code="${esc(c.code)}">Kopiér kode</button>` : ''}
    </header>
    <div class="stats g-stats">
      <div class="stat"><b class="${avpCls(c.avp)}">${fmt(c.avp)}</b><span>Avg</span></div>
      <div class="stat"><b>${pct(c.top4)}</b><span>Top 4</span></div>
      <div class="stat"><b>${pct(c.win)}</b><span>Win</span></div>
      <div class="stat"><b>${pct(c.play)}</b><span>Spilles</span></div>
    </div>
    ${!g ? '<p class="empty">Der er ingen guide til denne comp endnu. Den kommer med næste opdatering.</p>' : `
    <div class="g-grid">
      <section class="panel g-diff d${g.difficulty.level}">
        <h3>Sværhedsgrad: ${esc(g.difficulty.label)}</h3>
        <ul>${g.difficulty.reasons.map(r=>`<li>${esc(r)}</li>`).join('')}</ul>
      </section>
      <section class="panel">
        <h3>Tips</h3>
        <ul class="tips">${g.tips.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>
      </section>
    </div>

    <section class="panel">
      <h3>Slutboard</h3>
      <p class="sub">Tallene viser hvem der skal have items først.</p>
      <div class="board big">${units.map(u=>`<div class="unit${u.priority===1?' carry':''}" style="--c:${COST[COSTOF[u.name]??u.cost]||'var(--c1)'}">
        ${u.priority?`<span class="pr">${u.priority}</span>`:''}${portrait(u.img || IMGOF[u.name], u.name)}
        <span class="un">${esc(u.name)}</span>${u.items.length?`<span class="its">${u.items.map(i=>itemImg(i)).join('')}</span>`:''}</div>`).join('')}</div>
      <div class="traits">${c.traits.map(t=>`<span class="tr"><b>${t.count}</b> ${esc(t.name)}</span>`).join('')}</div>
    </section>

    <section class="panel">
      <h3>Spilleplan: team composition på hvert level</h3>
      <div class="plan">
        <div class="lv"><div class="lv-h"><b>Tidligt (stage 2–3)</b><span>Spil de stærkeste units du finder</span></div>
          ${early.length ? `<p class="sub">Kig især efter ${early.map(esc).join(', ')}${g.rerollUnit?`. Saml ${esc(g.rerollUnit)}-kopier til din reroll.`:'.'}</p><div class="row">${early.map(n=>chip(n)).join('')}</div>` : '<p class="sub">Brug stærke 1- og 2-costs og en stærk tidlig item, indtil du finder dine units.</p>'}</div>
        ${levels}
      </div>
    </section>

    <section class="panel">
      <h3>Items</h3>
      ${g.firstItem ? `<div class="first">Byg først: ${itemImg(g.firstItem.item,'ii')}<b>${esc(g.firstItem.item)}</b> = ${g.firstItem.components.map(x=>`${itemImg(x,'ii')}${esc(x)}`).join(' + ')} <span>på ${esc(g.firstItem.unit)}</span></div>` : ''}
      ${g.components.length ? `<h4>Saml disse komponenter</h4><div class="comps-grid">${g.components.map(x=>`<div class="cmp">${itemImg(x.name,'ii')}<div><b>${x.count}× ${esc(x.name)}</b><span>til ${x.forItems.map(esc).join(', ')}</span></div></div>`).join('')}</div>` : ''}
      <h4>Items pr. champion</h4>
      <div class="carries">${g.carries.map(k=>`<div class="carry-row">${chip(k.unit)}<div class="ibs">${itemList(k.core,true)}${itemList(k.optional,false)}</div></div>`).join('')}</div>
      ${g.artifacts.length ? `<h4>Gode artifacts hvis du får dem tilbudt</h4><div class="ibs">${g.artifacts.map(a=>`<span class="ib">${itemImg(a.item,'ii')}<span>${esc(a.item)} <small>på ${esc(a.unit)}</small></span></span>`).join('')}</div>` : ''}
    </section>

    ${(g.variants.length || g.pivots.length) ? `<div class="g-grid">
      ${g.variants.length ? `<section class="panel"><h3>Varianter</h3><p class="sub">Andre måder at bygge comp'en på, der også klarer sig godt.</p>
        <ul class="vars">${g.variants.map(v=>`<li><div>${v.add.length?`<span class="add">+ ${v.add.map(esc).join(', ')}</span>`:''}${v.drop.length?`<span class="drop">− ${v.drop.map(esc).join(', ')}</span>`:''}</div><em>avg <b class="${avpCls(v.avp)}">${fmt(v.avp)}</b></em></li>`).join('')}</ul></section>` : ''}
      ${g.pivots.length ? `<section class="panel"><h3>Kan skifte til</h3><p class="sub">Hvis comp'en er contested, eller du ikke finder dine units, deler disse comps mange items med den.</p>
        <ul class="vars">${g.pivots.map(p=>{const pc=D.comps.find(x=>x.id===p.slug);return `<li>${pc?`<a href="#comp-${esc(p.slug)}">${esc(p.name)}</a>`:esc(p.name)}<em>${p.shared} fælles items${pc?` · ${esc(pc.tier)}-tier`:''}</em></li>`}).join('')}</ul></section>` : ''}
    </div>` : ''}
    `}`;
  scrollTo(0,0);
}

/* ---------- champions ---------- */
let costSel = new Set();
function renderChamps(){
  const q = $('#q').value.trim().toLowerCase();
  const tr = $('#trait').value, sort = $('#sort').value;
  store.set('tft-sort', sort);
  let list = D.champions.filter(c => (!costSel.size || costSel.has(c.cost)) && (!tr || c.traits.includes(tr)) &&
    (!q || [c.name, ...c.traits, ...(c.best?.items||[])].join(' ').toLowerCase().includes(q)));
  $('#ccount').textContent = `${list.length} af ${D.champions.length} champions`;
  if (!list.length){ $('#champs').innerHTML = `<p class="empty">Ingen champions matcher. Ryd søgningen eller filtrene.</p>`; return; }
  if (sort === 'cost'){
    const costs = [...new Set(list.map(c=>c.cost))].sort((a,b)=>a-b);
    $('#champs').innerHTML = costs.map(k => {
      const cs = list.filter(c=>c.cost===k).sort((a,b)=>a.name.localeCompare(b.name,'da'));
      return `<h2 class="cost-h" style="--c:${COST[k]}"><i></i>${k}-cost <span>${cs.length} champions</span></h2><div class="grid">${cs.map(champCard).join('')}</div>`;
    }).join('');
  } else {
    const key = {avp:c=>c.best?.avp??9, unit:c=>c.avp??9, name:c=>c.name}[sort];
    list = [...list].sort((a,b)=> sort==='name' ? a.name.localeCompare(b.name,'da') : key(a)-key(b));
    $('#champs').innerHTML = `<div class="grid">${list.map(champCard).join('')}</div>`;
  }
}
function champCard(c){
  const b = c.best, pop = c.builds?.[0];
  const popDiff = pop && b && pop.items.join() !== b.items.join();
  return `<article class="ch" style="--c:${COST[c.cost]||'var(--c1)'}">
    <div class="ch-art${c.splash?'':' no-art'}">
      ${c.splash?`<img src="${esc(c.splash)}" alt="" loading="lazy" width="256" height="152">`:''}
      <div class="ch-h"><div><h3>${esc(c.name)}</h3><div class="tt">${esc(c.traits.join(' · '))}${c.role?` · ${esc(c.role)}`:''}</div></div>
        <span class="badge">${c.cost}</span></div></div>
    ${c.unlock?`<div class="lock">Låses op: ${esc(c.unlock)}</div>`:''}
    ${b ? `<div class="items3">${b.items.map(i=>`<div class="item">${itemImg(i,'ii')}${esc(i)}</div>`).join('')}</div>
      <div class="ch-s"><span>Build avg <b class="${avpCls(b.avp)}">${fmt(b.avp)}</b></span><span>Top 4 <b>${pct(b.top4)}</b></span><span><b>${games(b.games)}</b> spil</span></div>`
      : `<p class="stale">Ingen build-data endnu for denne champion.</p>`}
    ${c.builds?.length > 1 ? `<details class="more"><summary>${popDiff?'Mest spillet + flere builds':'Flere builds'}</summary>
      <ul class="bl">${c.builds.map(x=>`<li><span class="its">${x.items.map(i=>itemImg(i)).join('')}</span><em><b class="${avpCls(x.avp)}">${fmt(x.avp)}</b> · ${games(x.games)} spil</em></li>`).join('')}</ul></details>` : ''}
    <div class="ch-s"><span>Champion avg <b class="${avpCls(c.avp)}">${fmt(c.avp)}</b></span>${c.play?`<span>Spilles ${pct(c.play)}</span>`:''}${c.stale?'<span class="stale">Data fra tidligere opdatering</span>':''}</div>
  </article>`;
}

/* ---------- routing & boot ---------- */
const VIEWS = ['comps','champions','guide','comp','profil'];
function route(){
  const h = location.hash.slice(1);
  const v = h.startsWith('comp-') ? 'comp' : VIEWS.includes(h) ? h : 'comps';
  VIEWS.forEach(x => $('#view-'+x).hidden = x !== v);
  document.querySelector('.hero').hidden = v === 'comp' || v === 'profil';
  const nv = v === 'comp' ? 'comps' : v;
  document.querySelectorAll('.nav a').forEach(a => a.dataset.v === nv ? a.setAttribute('aria-current','page') : a.removeAttribute('aria-current'));
  if (v === 'comp' && D) { renderGuide(h.slice(5)); return; }
  if (v === 'profil') { document.title = 'Min profil · TFT Meta Tour'; window.renderProfile?.(); return; }
  document.title = 'TFT Meta Tour';
  const t = {comps:'Hvad skal jeg spille i dag?', champions:'Bedste items til hver champion', guide:'Sådan læses siden'}[v];
  $('#title').textContent = t;
}

function chips(el, values, label, sel, onChange, colors){
  el.innerHTML = values.map(v=>`<button type="button" class="chip" aria-pressed="false" data-v="${esc(v)}">${colors?`<span class="dot" style="--c:${colors[v]}"></span>`:''}${esc(label(v))}</button>`).join('');
  el.addEventListener('click', e => {
    const b = e.target.closest('.chip'); if (!b) return;
    const v = isNaN(+b.dataset.v) ? b.dataset.v : +b.dataset.v;
    sel.has(v) ? sel.delete(v) : sel.add(v);
    b.setAttribute('aria-pressed', sel.has(v)); onChange();
  });
}

async function boot(){
  try{
    const r = await fetch('data/meta.json', {cache:'no-cache'});
    if (!r.ok) throw new Error(r.status);
    D = await r.json();
  }catch(e){
    $('#setline').textContent = 'Kunne ikke hente data. Prøv at genindlæse siden.';
    return;
  }
  ICON = D.icons || {};
  window.TFTMETA = D;
  D.champions.forEach(c => { COSTOF[c.name] = c.cost; if (c.img) IMGOF[c.name] = c.img; });
  const upd = new Date(D.updated.replace('Z',':00Z'));
  const when = isNaN(upd) ? D.updated : upd.toLocaleString('da-DK',{day:'numeric',month:'long',hour:'2-digit',minute:'2-digit'});
  $('#setline').textContent = `Set ${D.set}${D.setName?` · ${D.setName}`:''} · Patch ${D.patch||'?'}`;
  const sTier = D.comps.filter(c=>c.tier==='S'||c.tier==='S+').length;
  $('#pills').innerHTML = `<span class="pill">Opdateret <b>${esc(when)}</b></span><span class="pill"><b>${D.comps.length}</b> comps · <b>${sTier}</b> i S-tier</span><span class="pill"><b>${D.champions.length}</b> champions</span>`;
  $('#foot').innerHTML = `Data fra <a href="${esc(D.source)}" target="_blank" rel="noopener">tft.ninja</a> · Sidst opdateret ${esc(when)} · Opdateres automatisk hver nat`;

  const tiers = [...new Set(D.comps.map(c=>c.tier))].sort((a,b)=>TIER_ORDER.indexOf(a)-TIER_ORDER.indexOf(b));
  chips($('#tierchips'), tiers, t=>t+'-tier', tierSel, renderComps, TIER_COL);
  if (D.comps.some(c=>c.guide)) chips($('#diffchips'), ['Let','Mellem','Svær'], d=>d, diffSel, renderComps, {Let:'var(--good)',Mellem:'var(--gold)','Svær':'var(--bad)'});
  const costs = [...new Set(D.champions.map(c=>c.cost))].sort((a,b)=>a-b);
  chips($('#costchips'), costs, c=>c+'-cost', costSel, renderChamps, COST);
  const traits = [...new Set(D.champions.flatMap(c=>c.traits))].sort((a,b)=>a.localeCompare(b,'da'));
  $('#trait').insertAdjacentHTML('beforeend', traits.map(t=>`<option>${esc(t)}</option>`).join(''));
  const s = store.get('tft-sort'); if (s && [...$('#sort').options].some(o=>o.value===s)) $('#sort').value = s;

  $('#cq').addEventListener('input', renderComps);
  ['#q','#trait','#sort'].forEach(id => $(id).addEventListener('input', renderChamps));
  document.addEventListener('click', async e => {
    const b = e.target.closest('.copy'); if (!b) return;
    try { await navigator.clipboard.writeText(b.dataset.code); toast('Kopieret: indsæt i Team Planner'); }
    catch { toast('Kunne ikke kopiere. Koden er: ' + b.dataset.code); }
  });
  renderComps(); renderChamps(); route();
}
addEventListener('hashchange', route);
boot();
}

{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pc = x => x == null ? '–' : Math.round(x * 100) + ' %';
const dec = (x, n=2) => x == null ? '–' : Number(x).toFixed(n).replace('.', ',');
const store = {get(k){try{return localStorage.getItem(k)}catch{return null}}, set(k,v){try{localStorage.setItem(k,v)}catch{}}};
const COST = {1:'var(--c1)',2:'var(--c2)',3:'var(--c3)',4:'var(--c4)',5:'var(--c5)',7:'var(--c7)'};
const TIER_DA = {IRON:'Iron',BRONZE:'Bronze',SILVER:'Silver',GOLD:'Gold',PLATINUM:'Platinum',EMERALD:'Emerald',DIAMOND:'Diamond',MASTER:'Master',GRANDMASTER:'Grandmaster',CHALLENGER:'Challenger'};
const QUEUE_DA = {RANKED_SOLO_5x5:'Ranked Solo/Duo', RANKED_FLEX_SR:'Ranked Flex', RANKED_TFT:'TFT Ranked', RANKED_TFT_DOUBLE_UP:'Double Up', RANKED_TFT_TURBO:'Hyper Roll'};
const wrCls = w => w == null ? '' : w >= 0.55 ? 'good' : w <= 0.45 ? 'bad' : '';
const avgCls = a => a == null ? '' : a <= 4.0 ? 'good' : a >= 4.8 ? 'bad' : '';
const ago = t => { if (!t) return ''; const m = Math.round((Date.now() - t) / 60000); return m < 60 ? `${m} min siden` : m < 1440 ? `${Math.round(m/60)} t siden` : `${Math.round(m/1440)} d siden`; };

let P = null, loaded = false, game = store.get('tft-profile-game') || 'lol', roleSel = null;

async function load(){
  if (loaded) return; loaded = true;
  try { const r = await fetch('data/player.json', {cache:'no-cache'}); if (r.ok) P = await r.json(); } catch {}
}

function champImg(name, info, cls='cimg'){
  const c = (info || {})[name] || {};
  return c.img ? `<img class="${cls}" src="${esc(c.img)}" alt="" loading="lazy" width="48" height="48">` : `<span class="${cls} cimg-x">${esc((name||'?').slice(0,2))}</span>`;
}
const cname = (name, info) => ((info || {})[name] || {}).name || name;

function rankCard(r){
  const g = r.wins + r.losses;
  if ((r.queueType || '').includes('TFT'))
    return `<div class="rank"><span class="rq">${esc(QUEUE_DA[r.queueType] || r.queueType)}</span>
      <b>${esc(TIER_DA[r.tier] || r.tier || 'Unranked')} ${esc(r.rank || '')}</b><span>${r.leaguePoints ?? 0} LP · ${g} spil i sæsonen</span></div>`;
  return `<div class="rank"><span class="rq">${esc(QUEUE_DA[r.queueType] || r.queueType)}</span>
    <b>${esc(TIER_DA[r.tier] || r.tier || 'Unranked')} ${esc(r.rank || '')}</b>
    <span>${r.leaguePoints ?? 0} LP · ${r.wins}-${r.losses} · <b class="${wrCls(g ? r.wins/g : null)}">${pc(g ? r.wins/g : null)}</b></span></div>`;
}

/* ---------------- League of Legends ---------------- */
function lolView(L){
  if (!L || !L.games) return `<p class="empty">Ingen League of Legends-kampe fundet endnu.</p>`;
  const I = L.champInfo || {};
  const roles = L.roles || [];
  if (!roleSel || !roles.some(r => r.role === roleSel)) roleSel = roles[0]?.role;
  const role = roles.find(r => r.role === roleSel);
  const card = (c, sub) => `<div class="pick">${champImg(c.champ, I)}<div><b>${esc(cname(c.champ, I))}</b><span>${sub}</span></div></div>`;
  const stat = c => `${c.wins}-${c.games - c.wins} · <b class="${wrCls(c.wr)}">${pc(c.wr)}</b> · KDA ${dec(c.kda)}`;
  return `
  <div class="p-ranks">${(L.ranks || []).filter(r => r.queueType?.includes('5x5') || r.queueType?.includes('SR')).map(rankCard).join('') || '<div class="rank"><span class="rq">Ranked</span><b>Unranked</b><span>Ingen ranked-kampe i år</span></div>'}</div>
  <div class="stats p-stats">
    <div class="stat"><b>${L.games}</b><span>Kampe analyseret</span></div>
    <div class="stat"><b class="${wrCls(L.overall?.wr)}">${pc(L.overall?.wr)}</b><span>Winrate</span></div>
    <div class="stat"><b>${dec(L.overall?.kda)}</b><span>KDA</span></div>
    <div class="stat"><b>${dec(L.overall?.k,1)}/${dec(L.overall?.d,1)}/${dec(L.overall?.a,1)}</b><span>K/D/A pr. spil</span></div>
  </div>
  <div class="form"><span>Seneste ${L.recent.length}:</span>${L.recent.slice().reverse().map(m => `<i class="${m.win ? 'w' : 'l'}" title="${m.win ? 'Sejr' : 'Tab'} · ${esc(cname(m.champ, I))}"></i>`).join('')}
    <em>${L.streak.n} ${L.streak.win ? 'sejre' : 'tab'} i træk</em></div>

  ${L.tips?.length ? `<section class="panel tipsbox"><h3>Anbefalinger til dig</h3><ul class="tips">${L.tips.map(t => `<li>${esc(t)}</li>`).join('')}</ul></section>` : ''}

  <section class="panel">
    <h3>Dine roller</h3>
    <div class="seg roletabs" role="tablist">${roles.map(r => `<button type="button" class="chip" role="tab" data-role="${r.role}" aria-pressed="${r.role === roleSel}">${esc(r.name)} <small>${r.games}</small>${r.role === L.bestRole ? '<em class="star" title="Din bedste rolle">★</em>' : ''}</button>`).join('')}</div>
    ${role ? `
    <div class="stats p-stats">
      <div class="stat"><b>${role.games}</b><span>Spil (${pc(role.share)})</span></div>
      <div class="stat"><b class="${wrCls(role.wr)}">${pc(role.wr)}</b><span>Winrate</span></div>
      <div class="stat"><b>${dec(role.kda)}</b><span>KDA</span></div>
      <div class="stat"><b>${dec(role.csm,1)}</b><span>CS/min</span></div>
    </div>
    <div class="recs">
      <div class="rec good"><h4>Spil mere</h4>${role.more.length ? role.more.map(c => card(c, stat(c))).join('') : '<p class="sub">Ingen oplagte endnu. Spil flere kampe i rollen.</p>'}</div>
      <div class="rec"><h4>Dine bedste</h4>${role.best.map(c => card(c, stat(c))).join('') || '<p class="sub">For få kampe.</p>'}</div>
      <div class="rec bad"><h4>Overvej at droppe</h4>${role.drop.length ? role.drop.map(c => card(c, stat(c))).join('') : '<p class="sub">Ingen champions går decideret dårligt. Godt gået.</p>'}</div>
      <div class="rec new"><h4>Prøv noget nyt</h4>${role.tries.length ? role.tries.map(c => card(c, `Mastery ${Number(c.points||0).toLocaleString('da-DK')} · samme type som dine bedste`)).join('') : '<p class="sub">Ingen forslag endnu.</p>'}</div>
    </div>
    ${(role.hard.length || role.easy.length) ? `<div class="mu">
      <div><h4>Svære matchups</h4>${role.hard.map(m => `<span class="mchip">${champImg(m.champ, I, 'cimg sm')}${esc(cname(m.champ, I))} <b class="${wrCls(m.wr)}">${pc(m.wr)}</b> <small>${m.games} spil</small></span>`).join('') || '<p class="sub">–</p>'}</div>
      <div><h4>Lette matchups</h4>${role.easy.map(m => `<span class="mchip">${champImg(m.champ, I, 'cimg sm')}${esc(cname(m.champ, I))} <b class="${wrCls(m.wr)}">${pc(m.wr)}</b> <small>${m.games} spil</small></span>`).join('') || '<p class="sub">–</p>'}</div>
    </div>` : ''}
    <div class="scroll"><table class="ptable">
      <thead><tr><th>Champion</th><th>Spil</th><th>W-L</th><th>Winrate</th><th>KDA</th><th>CS/min</th><th>Skade</th><th>KP</th></tr></thead>
      <tbody>${role.champs.map(c => `<tr><td><span class="tc">${champImg(c.champ, I, 'cimg sm')}${esc(cname(c.champ, I))}</span></td><td>${c.games}</td><td>${c.wins}-${c.games-c.wins}</td>
        <td class="${wrCls(c.wr)}">${pc(c.wr)}</td><td>${dec(c.kda)}</td><td>${dec(c.csm,1)}</td><td>${pc(c.dmg)}</td><td>${pc(c.kp)}</td></tr>`).join('')}</tbody>
    </table></div>` : '<p class="sub">Ingen kampe med en fast rolle endnu (fx kun ARAM).</p>'}
  </section>

  ${L.masteryTop?.length ? `<section class="panel"><h3>Højeste mastery</h3><div class="row">${L.masteryTop.map(m => `<span class="mchip">${champImg(m.champ, I, 'cimg sm')}${esc(cname(m.champ, I))} <small>${Number(m.points).toLocaleString('da-DK')}</small></span>`).join('')}</div></section>` : ''}

  <section class="panel"><h3>Seneste kampe</h3>
    <ul class="mlist">${L.recent.map(m => `<li class="${m.win ? 'w' : 'l'}">${champImg(m.champ, I)}
      <div><b>${esc(cname(m.champ, I))}</b> <span>${esc(m.role || '')}${m.opp ? ` mod ${esc(cname(m.opp, I))}` : ''}</span><small>${esc(m.queue)} · ${Math.round((m.dur||0)/60)} min · ${ago(m.t)}</small></div>
      <div class="kda"><b>${m.k}/${m.d}/${m.a}</b><small>${m.cs} CS</small></div><em>${m.win ? 'Sejr' : 'Tab'}</em></li>`).join('')}</ul>
  </section>`;
}

/* ---------------- TFT ---------------- */
function tftView(T){
  if (!T || !T.games) return `<p class="empty">Ingen TFT-kampe fundet endnu.</p>`;
  const ICON = window.TFTMETA?.icons || {};
  const item = n => ICON[n] ? `<img class="it" src="${esc(ICON[n])}" alt="${esc(n)}" title="${esc(n)}" loading="lazy" width="24" height="24">` : '';
  const placeCls = p => p === 1 ? 'p1' : p <= 4 ? 'p4' : 'p8';
  const max = 8;
  return `
  <div class="p-ranks">${(T.ranks || []).map(rankCard).join('') || '<div class="rank"><span class="rq">TFT Ranked</span><b>Unranked</b><span>Ingen ranked-kampe endnu</span></div>'}</div>
  <div class="stats p-stats">
    <div class="stat"><b>${T.games}</b><span>Kampe analyseret</span></div>
    <div class="stat"><b class="${avgCls(T.overall?.avg)}">${dec(T.overall?.avg)}</b><span>Snit-placering</span></div>
    <div class="stat"><b>${pc(T.overall?.top4)}</b><span>Top 4</span></div>
    <div class="stat"><b>${T.overall?.wins ?? 0}</b><span>Sejre</span></div>
  </div>
  <div class="places" aria-label="Seneste placeringer, nyeste til højre">${T.placements.slice().reverse().map(p => `<span class="${placeCls(p)}" style="--h:${(max + 1 - p) / max}" title="${p}. plads"><b>${p}</b></span>`).join('')}</div>

  ${T.tips?.length ? `<section class="panel tipsbox"><h3>Anbefalinger til dig</h3><ul class="tips">${T.tips.map(t => `<li>${esc(t)}</li>`).join('')}</ul></section>` : ''}

  ${T.suggestions?.length ? `<section class="panel"><h3>Comps du bør prøve</h3><p class="sub">Stærke i metaen lige nu og passer til måden, du spiller på.</p>
    <div class="sugg">${T.suggestions.map(s => `<a class="sg" href="#comp-${esc(s.id)}"><span class="tb t${esc(s.tier)}">${esc(s.tier)}</span><div><b>${esc(s.name)}</b><span>${s.why.map(esc).join(' · ')}</span><small>${esc(s.style || '')}${s.difficulty ? ' · ' + esc(s.difficulty) : ''}</small></div><em>Se guide →</em></a>`).join('')}</div></section>` : ''}

  <div class="g-grid">
    <section class="panel"><h3>Dine comps</h3><p class="sub">Dine boards i sæt ${T.curSet ?? ''} matchet med dagens meta-comps (${T.setGames} kampe i sættet).</p>
      ${T.comps?.length ? `<div class="scroll"><table class="ptable"><thead><tr><th>Comp</th><th>Spil</th><th>Dit snit</th><th>Top 4</th><th>Meta</th></tr></thead><tbody>
      ${T.comps.map(c => `<tr><td><a href="#comp-${esc(c.id)}">${esc(c.name)}</a> <span class="tb t${esc(c.tier)}">${esc(c.tier)}</span></td><td>${c.games}</td><td class="${avgCls(c.avg)}">${dec(c.avg)}</td><td>${pc(c.top4)}</td><td>${dec(c.metaAvg)}</td></tr>`).join('')}
      </tbody></table></div>` : '<p class="sub">Ingen af dine boards ligner en af dagens meta-comps endnu.</p>'}
    </section>
    <section class="panel"><h3>Din spillestil</h3><p class="sub">Hvor godt du klarer dig med hver type comp. Lavere snit er bedre.</p>
      ${T.styles?.length ? `<div class="bars">${T.styles.map(s => `<div class="bar-row"><span>${esc(s.style)}</span><div class="sbar"><i style="width:${Math.max(6, (8 - s.avg) / 7 * 100)}%"></i></div><b class="${avgCls(s.avg)}">${dec(s.avg)}</b><small>${s.games} spil</small></div>`).join('')}</div>` : '<p class="sub">For få kampe endnu.</p>'}
      ${T.carries?.length ? `<h4>Dine carries (3 items, alle sæt)</h4><div class="row">${T.carries.slice(0,8).map(c => `<span class="mchip"><b>${esc(c.name)}</b> <b class="${avgCls(c.avg)}">${dec(c.avg)}</b> <small>${c.games} spil</small></span>`).join('')}</div>` : ''}
      ${T.traits?.length ? `<h4>Mest spillede traits</h4><div class="row">${T.traits.slice(0,8).map(t => `<span class="mchip">${esc(t.name)} <small>${t.games} spil · ${dec(t.avg)}</small></span>`).join('')}</div>` : ''}
    </section>
  </div>

  <section class="panel"><h3>Seneste kampe</h3>
    <ul class="tlist">${T.recent.map(m => `<li><span class="place ${placeCls(m.place)}">${m.place}</span>
      <div class="tl-info"><b>${m.compId ? `<a href="#comp-${esc(m.compId)}">${esc(m.comp)}</a>` : 'Eget board'}</b><small>${m.set && m.set !== T.curSet ? `Sæt ${m.set} · ` : ''}${esc(m.queue)} · level ${m.level} · ${ago(m.t)}</small></div>
      <div class="tl-units">${m.units.map(u => `<span class="tu" style="--c:${COST[u.cost] || 'var(--c1)'}" title="${esc(u.name)}${u.star ? ' ' + '★'.repeat(u.star) : ''}">${u.img ? `<img src="${esc(u.img)}" alt="${esc(u.name)}" loading="lazy" width="40" height="40">` : `<i>${esc(u.name.slice(0,2))}</i>`}${u.star >= 2 ? `<em>${'★'.repeat(u.star)}</em>` : ''}<span class="its">${u.items.map(item).join('')}</span></span>`).join('')}</div></li>`).join('')}</ul>
  </section>`;
}

function setupView(){
  return `<section class="panel setup"><h3>Forbind din Riot-konto</h3>
    <p>Profilen bliver lavet automatisk hver nat ud fra din match history, men den mangler en API-nøgle fra Riot.</p>
    <ol>
      <li>Gå til <a href="https://developer.riotgames.com" target="_blank" rel="noopener">developer.riotgames.com</a> og log ind.</li>
      <li>Opret en <b>Personal API Key</b> under Register Product. Den udløber ikke. Den daglige Development Key virker også til at teste, men den udløber efter 24 timer.</li>
      <li>Læg nøglen ind på GitHub under <b>Settings → Secrets and variables → Actions</b> med navnet <code>RIOT_API_KEY</code>.</li>
      <li>Start <b>Actions → Opdatér meta og udgiv siden → Run workflow</b>, eller vent til i nat.</li>
    </ol></section>`;
}

async function renderProfile(){
  await load();
  const el = $('#profile');
  if (!P){ el.innerHTML = setupView(); return; }
  const upd = new Date((P.updated || '').replace('Z', ':00Z'));
  el.innerHTML = `
    <header class="p-head">
      ${P.lol?.icon ? `<img class="p-icon" src="${esc(P.lol.icon)}" alt="" width="72" height="72">` : ''}
      <div><h2>${esc(P.riotId)}</h2><span class="sub">${esc(P.region)} · Level ${P.lol?.level ?? '–'} · Opdateret ${isNaN(upd) ? '' : upd.toLocaleString('da-DK', {day:'numeric', month:'long', hour:'2-digit', minute:'2-digit'})}</span></div>
      <div class="seg gametabs" role="tablist" aria-label="Spil">
        <button type="button" class="chip" data-game="lol" aria-pressed="${game === 'lol'}">League of Legends</button>
        <button type="button" class="chip" data-game="tft" aria-pressed="${game === 'tft'}">TFT</button>
      </div>
    </header>
    ${P.demo ? '<p class="banner">Eksempeldata til test. Din rigtige profil vises, når API-nøglen er lagt ind.</p>' : ''}
    ${P.error ? `<p class="banner">Seneste opdatering fejlede: ${esc(P.error)}. Tallene herunder er fra sidste vellykkede opdatering.</p>` : ''}
    <div id="pbody">${game === 'tft' ? tftView(P.tft) : lolView(P.lol)}</div>`;
}

document.addEventListener('click', e => {
  const g = e.target.closest('[data-game]');
  if (g && $('#profile').contains(g)) { game = g.dataset.game; store.set('tft-profile-game', game); renderProfile(); return; }
  const r = e.target.closest('[data-role]');
  if (r && $('#profile').contains(r)) { roleSel = r.dataset.role; $('#pbody').innerHTML = lolView(P.lol); }
});
window.renderProfile = renderProfile;
}

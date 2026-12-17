// Nouveau projet Apps Script privé. Aucun accès Drive, aucun appel réseau externe.
const METRICS = ['views','likes','comments','shares','saves','follows','duration','watch','retention','drop'];
const WINDOWS = ['24h','72h','10j','inconnu'];
const TRAFFIC = ['organique','payant','mixte','inconnu'];

function check_(ok, message) {
  if (!ok) throw new Error(message);
}

function text_(v, max) {
  if (v == null || v === '') return null;
  check_(typeof v === 'string' && v.trim().length && v.length <= max, 'Texte invalide ou trop long');
  return v.trim();
}

function number_(v, whole) {
  if (v == null || v === '') return null;
  if (typeof v === 'string') {
    check_(/^\d+([.,]\d+)?$/.test(v.trim()), 'Nombre invalide');
    v = Number(v.trim().replace(',','.'));
  }
  check_(Number.isFinite(v) && v >= 0 && v <= Number.MAX_SAFE_INTEGER &&
    (!whole || Number.isSafeInteger(v)), 'Valeur négative ou compteur non entier');
  return v;
}

function row_(v) {
  check_(v && typeof v === 'object' && !Array.isArray(v), 'Objet attendu');
  const account = v.type === 'compte';
  const fields = account ? ['type','at','followers'] :
    ['type','id','at','window','traffic','topic','structure','hook','experiment','notes','source',...METRICS];
  check_(Object.keys(v).every(k => fields.includes(k)), 'Colonne inconnue');
  const at = text_(v.at, 35);
  if (at) {
    check_(/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,3})?)?(Z|[+-]\d\d:\d\d)$/.test(at)
      && Number.isFinite(Date.parse(at)) && Date.parse(at) <= Date.now() &&
      new Date(at.slice(0,10)+'T00:00:00Z').toISOString().slice(0,10) === at.slice(0,10),
      'Date de mesure invalide ou future');
  }
  const time = at ? new Date(at).toISOString() : null;
  if (account) {
    const followers = number_(v.followers,true);
    check_(time && followers !== null, 'Indiquer la date et le total du compte');
    return {type:'compte', at:time, followers};
  }
  const id = text_(v.id,64);
  check_((!v.type || v.type === 'video') && id && /^[a-z0-9][a-z0-9_-]*$/.test(id), 'ID vidéo invalide');
  const row = {type:'video', id, at:time, window:v.window || 'inconnu',
    traffic:v.traffic || 'inconnu', source:v.source || 'manuel'};
  check_(WINDOWS.includes(row.window) && TRAFFIC.includes(row.traffic)
    && ['manuel','metricool'].includes(row.source), 'Origine ou échéance invalide');
  for (const k of ['topic','structure','hook','experiment','notes']) row[k] = text_(v[k],k==='notes'?500:150);
  for (const k of METRICS) row[k] = number_(v[k], !['duration','watch','retention','drop'].includes(k));
  check_(row.duration !== 0 && (row.duration == null || row.drop == null || row.drop <= row.duration),
    'Durée ou point de chute invalide');
  check_(METRICS.some(k => k !== 'duration' && row[k] !== null) || row.experiment || row.notes,
    'Ajouter un relevé ou une expérience');
  return row;
}

function rates_(r) {
  const ratio = (x,y) => x == null || !y ? null : x * 100 / y;
  const actions = [r.likes,r.comments,r.shares,r.saves];
  return {
    retention:r.retention == null ? ratio(r.watch,r.duration) : r.retention,
    engagement:actions.every(x=>x!=null) ? ratio(actions.reduce((a,b)=>a+b,0),r.views) : null,
    sharing:ratio(r.shares,r.views), conversion:ratio(r.follows,r.views)
  };
}

function key_(r) {
  if (r.type === 'compte') return 'compte.' + r.at;
  return ['video',r.id,r.traffic,r.window,r.window === 'inconnu' ? r.at || 'sans-date' : ''].join('.');
}

function resume_(rows) {
  const account = rows.filter(r=>r.type==='compte').sort((a,b)=>a.at.localeCompare(b.at));
  const videos = rows.filter(r=>r.type==='video').map(r=>Object.assign({},r,{rates:rates_(r)}));
  const last = account.length ? account[account.length-1].followers : null;
  return {rows, videos, account, remaining:last==null?null:Math.max(0,10000-last),
    growth:account.length<2?null:last-account[0].followers};
}

// Un transfert par fichier normalisé, sans API ni clé Metricool.
// Les champs absents du rapport restent inconnus.
function metricool_(input) {
  const map = input.columns;
  check_(map && Array.isArray(input.records) && ['id','window','traffic'].every(k=>map[k]),
    'Correspondance ID, échéance et trafic requise');
  check_(new Set(Object.values(map)).size===Object.keys(map).length &&
    Object.keys(map).every(k=>['id','at','window','traffic',...METRICS,'topic','structure','experiment','hook','notes'].includes(k)
      && typeof map[k]==='string' && map[k]), 'Correspondance de colonnes invalide');
  return input.records.map(record=>{
    const row={source:'metricool'};
    for (const k of Object.keys(map)) {
      if (Object.prototype.hasOwnProperty.call(record,map[k])) row[k]=record[map[k]];
    }
    check_(METRICS.some(k=>k!=='duration' && row[k]!=null && row[k]!==''), 'Aucune métrique exploitable');
    return row;
  });
}

function charger() {
  const data = PropertiesService.getUserProperties().getProperties();
  return resume_(Object.keys(data).filter(k=>k.startsWith('p3.')).sort().map(k=>JSON.parse(data[k])));
}

function importer(input) {
  const raw = input && input.format === 'metricool' ? metricool_(input) : input;
  check_(Array.isArray(raw) && raw.length>0 && raw.length<=500, 'Liste de 1 à 500 relevés attendue');
  const lock=LockService.getUserLock();
  check_(lock.tryLock(5000),'Enregistrement déjà en cours');
  try {
    const stock=PropertiesService.getUserProperties();
    const anciens=stock.getProperties(), ajouts={};
    for (const item of raw) {
      const row=row_(item), key='p3.'+key_(row), value=JSON.stringify(row);
      const old=anciens[key] || ajouts[key];
      check_(!old || old===value, 'Relevé différent déjà enregistré pour cette échéance et ce trafic');
      if (!old) ajouts[key]=value;
    }
    if (Object.keys(ajouts).length) stock.setProperties(ajouts);
    return charger();
  } finally {lock.releaseLock()}
}

function doGet() {
  return HtmlService.createHtmlOutput(page_()).setTitle('Les Marges · Road to 10K')
    .addMetaTag('viewport','width=device-width, initial-scale=1');
}

function page_() {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<style>
*{box-sizing:border-box}body{margin:auto;max-width:880px;background:#111416;color:#f8f6f1;font:16px/1.45 system-ui;padding:20px 14px 80px}
header{font-weight:800;font-size:12px;letter-spacing:1.6px;text-transform:uppercase}
b,header,summary{color:#ffda50}h1{font-size:32px;letter-spacing:-1.3px;margin:12px 0 0}
h2{font-size:20px;margin:0 0 12px}h3{font-size:16px;margin:18px 0 6px}
small,p,label{color:#bbcad0;font-size:14px}p{margin:8px 0}
section,details{padding:16px;margin-top:14px;border:1px solid #373d40;background:#1a1e21;border-radius:14px;overflow-wrap:anywhere}
summary{cursor:pointer;font-weight:650}summary+*{margin-top:16px}
input,select,textarea,button{display:block;width:100%;padding:11px 8px;font:inherit;font-size:16px;border:1px solid #4b5459;border-radius:8px;background:#101316;color:white;margin-top:5px;min-width:0}
button{color:#121515;background:#ffda50;font-weight:bold;cursor:pointer;margin-top:14px;border:none}
button:disabled{opacity:.55}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
@media(max-width:500px){#filters{grid-template-columns:1fr}}
progress{width:100%;height:12px;accent-color:#ffda50}strong{font-size:26px}
.scroll{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;border-collapse:collapse}
th,td{text-align:right;border-bottom:1px solid #34393d;padding:9px 5px;white-space:nowrap}th{font-weight:500;color:#bbcad0}
td:first-child,th:first-child{text-align:left;white-space:normal;min-width:78px}td{vertical-align:top}
#msg{position:sticky;top:0;background:#111416;color:#ffda50;padding:8px 0;z-index:2}
@media(min-width:660px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
</style></head><body>
<header>/// Les Marges de l’Histoire</header>
<h1>Road to 10K</h1>
<div id="msg" role="status">Lecture du suivi…</div>
<section><strong id="total">—</strong> / 10 000 abonnés
<progress id="progress" max="10000" hidden></progress><p id="goal"></p>
<div id="history"></div></section>
<details><summary>Ajouter un relevé du compte</summary>
<form id="account"><div class="grid"><label>Mesuré le<input type="datetime-local" name="at" required></label>
<label>Abonnés au total<input name="followers" required inputmode="numeric"></label></div>
<button>Enregistrer le total</button></form></details>
<details><summary>Ajouter un relevé vidéo</summary>
<form id="video"><label>Préremplir depuis le fichier -qa.json (facultatif)<input type="file" id="qa" accept=".json,application/json"></label>
<p>Seuls les champs éditoriaux sont repris. Le fichier reste sur l’appareil.</p><div class="grid">
<label>ID de l’épisode<input name="id" required autocapitalize="off" list="ids" pattern="[a-z0-9][a-z0-9_\\-]{0,63}"></label>
<datalist id="ids"></datalist>
<label>Échéance<select name="window" id="win"></select></label>
<label>Trafic<select name="traffic" id="kind"></select></label>
<label>Date si connue<input type="datetime-local" name="at"></label></div>
<p>Compteurs cumulés depuis la publication. Laisser vide si inconnu. Saisir 0 uniquement si mesuré.</p>
<div class="grid" id="fields"></div>
<h3>Expérience éditoriale</h3><div class="grid" id="labels"></div>
<label>Observations<textarea name="notes" rows="2"></textarea></label>
<button>Enregistrer la vidéo</button></form></details>
<details><summary>Importer ou sauvegarder le journal</summary>
<p>Coller une liste JSON ou un export Metricool avec correspondance de colonnes. Les doublons identiques sont ignorés.</p>
<textarea id="json" rows="5" aria-label="Relevés JSON" spellcheck="false"></textarea>
<button id="import">Importer</button><button id="backup">Afficher le JSON à copier</button></details>
<section><h2>Comparaison par vidéo</h2>
<div class="grid" id="filters"><label>Épisode<select id="pick"></select></label><label>Trafic<select id="traffic"></select></label></div>
<div id="compare"></div><div id="observations"></div></section>
<section><h2>Classements</h2><p id="scope"></p>
<div class="grid"><label>Échéance<select id="period"></select></label>
<label>Indicateur<select id="indicator"></select></label></div><div id="ranks"></div>
<p>Moyenne par vidéo, à échéance et trafic identiques. Les valeurs manquantes sont exclues. N indique le nombre de vidéos mesurées.</p></section>
<section><h2>Journal éditorial</h2><div id="log"></div></section>
<script>
const el=id=>document.getElementById(id);
const periods=['24h','72h','10j'], origins=['organique','payant','mixte','inconnu'];
const measures={retention:'Rétention',engagement:'Engagement',sharing:'Partage',conversion:'Conversion'};
const labels={topic:'Sujet',structure:'Structure',hook:'Accroche',experiment:'Expérience'};
let data;
function add(node,tag,value){
 const item=document.createElement(tag);item.textContent=value;node.append(item);return item;
}
function options(id,values){
 const s=el(id),last=s.value;s.replaceChildren();
 for(const v of values) add(s,'option',v);
 if(values.includes(last))s.value=last;
}
options('win',['inconnu',...periods]);options('period',periods);
options('kind',['inconnu',...origins.slice(0,3)]);options('traffic',origins);
for(const [k,v] of Object.entries(measures))add(el('indicator'),'option',v).value=k;
for(const [k,v] of Object.entries({views:'Vues',likes:'J’aime',comments:'Commentaires',shares:'Partages',saves:'Favoris',follows:'Abonnés gagnés',duration:'Durée (s)',watch:'Vue moyenne (s)',retention:'Rétention (%)',drop:'Décrochage (s)',...labels})){
 const field=add(add(el(k in labels?'labels':'fields'),'label',v),'input','');
 field.name=k;if(!(k in labels)) field.inputMode='decimal';
}
const format=(v,u='')=>v==null?'—':v.toLocaleString('fr-FR',{maximumFractionDigits:2})+u;
const date=s=>s?new Date(s).toLocaleString('fr-FR'):'Date inconnue';
function table(node,headers,rows){
 const wrap=add(node,'div','');wrap.className='scroll';
 const t=add(wrap,'table','');
 for(const line of [headers,...rows]){
   const tr=add(t,'tr','');
   for(const v of line)add(tr,line===headers?'th':'td',v);
 }
}
function classer(videos,group,traffic,period,metric){
  const groups=new Map();
  for(const r of videos){
   const value=r.rates[metric];
   if(r.traffic!==traffic||r.window!==period||value==null||!r[group])continue;
   const name=r[group].trim().toLocaleLowerCase('fr');
   if(!groups.has(name))groups.set(name,{label:r[group],sum:0,n:0});
   const g=groups.get(name);g.n++;g.sum+=value;
  }
  return Array.from(groups.values()).sort((a,b)=>b.sum/b.n-a.sum/a.n);
}
function draw(){
 if(!data)return;
 const selected=data.videos.filter(r=>r.id===el('pick').value);
 const traffic=el('traffic').value;
 const subset=selected.filter(r=>r.traffic===traffic);
 const rows=periods.map(p=>subset.find(r=>r.window===p));
 const c=el('compare');c.replaceChildren();
 table(c,['Indicateur','24 h','72 h','10 j'],[
  ['Vues',...rows.map(r=>format(r?.views))],
  ['Vue moy.',...rows.map(r=>format(r?.watch,' s'))],
  ...Object.entries(measures).map(([k,v])=>[v,...rows.map(r=>format(r?.rates[k],' %'))]),
  ['Partages',...rows.map(r=>format(r?.shares))],['Abonnés +',...rows.map(r=>format(r?.follows))],
  ['Chute',...rows.map(r=>format(r?.drop,' s'))]
 ]);
 const obs=el('observations');obs.replaceChildren();
 if(!subset.length)add(obs,'p','Aucun relevé pour ce trafic.');
 for(const r of subset){
  add(obs,'h3',(r.window==='inconnu'?'Échéance inconnue':r.window)+' · '+r.source);
  add(obs,'p',date(r.at)+' · '+format(r.views)+' vues · '+format(r.watch,' s')+' en moyenne · rétention '+format(r.rates.retention,' %')+' · décrochage '+format(r.drop,' s'));
  add(obs,'p','J’aime '+format(r.likes)+' · commentaires '+format(r.comments)+' · favoris '+format(r.saves)+' · partages '+format(r.shares)+' · abonnés gagnés '+format(r.follows));
  if(r.notes)add(obs,'p',r.notes);
 }
 const ranks=el('ranks');ranks.replaceChildren();
 el('scope').textContent='Trafic '+traffic+' · modifier le filtre dans Comparaison.';
 if(traffic==='inconnu'){add(ranks,'p','Trafic inconnu exclu du classement.');return}
 for(const group of ['topic','structure','experiment']){
  const groups=classer(data.videos,group,traffic,el('period').value,el('indicator').value);
  add(ranks,'h3',labels[group]);
  if(!groups.length){add(ranks,'p','Aucune mesure comparable.');continue}
  table(ranks,[labels[group],'N','Moyenne'],groups.map(g=>[g.label,g.n,format(g.sum/g.n,' %')]));
 }
}
function show(d){
 data=d;const a=d.account,last=a[a.length-1];
 el('total').textContent=format(last?.followers);
 el('progress').hidden=!last;el('progress').value=last?.followers||0;
 el('goal').textContent=last?format(last.followers/100,' %')+' · '+format(d.remaining)+' restants · variation depuis le premier relevé '+format(d.growth):'Premier total du compte à renseigner.';
 el('history').replaceChildren();
 if(last)table(el('history'),['Date','Abonnés'],a.slice().reverse().map(r=>[date(r.at),format(r.followers)]));
 const ids=Array.from(new Set(d.videos.map(r=>r.id)));
 options('pick',ids);options('ids',ids);
 const log=el('log');log.replaceChildren();
 const journal=d.videos.filter(r=>Object.keys(labels).some(k=>r[k])||r.notes).sort((a,b)=>(b.at||'').localeCompare(a.at||''));
 if(!journal.length)add(log,'p','Aucune expérience saisie.');
 for(const r of journal){
  add(log,'h3',r.id+' · '+r.window+' · '+r.traffic);
  add(log,'p',date(r.at));
  for(const [k,v] of Object.entries(labels))if(r[k])add(log,'p',v+' · '+r[k]);
  if(r.notes)add(log,'p',r.notes);
 }
 choose();afficherEtat(d.rows.length+(d.rows.length>1?' relevés enregistrés':' relevé enregistré'));
}
function choose(){
 const r=data?.videos.find(r=>r.id===el('pick').value);
 if(r)el('traffic').value=r.traffic;draw();
}
el('pick').onchange=choose;
for(const id of ['traffic','period','indicator'])el(id).onchange=draw;
function afficherEtat(s,busy=false){
 el('msg').textContent=s;
 document.querySelectorAll('button').forEach(b=>b.disabled=busy);
}
function send(rows,form){
 afficherEtat('Enregistrement…',true);
 google.script.run.withFailureHandler(e=>afficherEtat(e.message)).withSuccessHandler(d=>{
  if(form)form.reset();else el('json').value='';
  show(d);
  const last=rows[rows.length-1];
  if(last?.id){el('pick').value=last.id;el('traffic').value=last.traffic||'inconnu';draw()}
 }).importer(rows);
}
function remplir(meta){
 const form=el('video').elements;
 for(const k of Object.keys(labels))form[k].value=meta[k]||'';
 form.duration.value=meta.duration||'';
}
el('video').elements.id.onchange=e=>{
 const earlier=data?.videos.find(r=>r.id===e.target.value && (r.topic||r.structure||r.duration));
 if(earlier)remplir(earlier);
};
el('qa').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;
 try{
  if(file.size>4000000)throw Error();
  const q=JSON.parse(await file.text());
  if(!q.id||q.manifest.id!==q.id||!Number.isFinite(q.quality.duration))throw Error();
  el('video').elements.id.value=q.id;
  remplir({...q.manifest.editorial,duration:q.quality.duration});
  afficherEtat('Vérifier les champs avant enregistrement.');
 }catch(err){afficherEtat('Rapport QA invalide.')}
};
for(const id of ['account','video'])el(id).onsubmit=e=>{
 e.preventDefault();const row=Object.fromEntries(new FormData(e.target));
 if(row.at)row.at=new Date(row.at).toISOString();
 if(id==='account')row.type='compte';
 send([row],e.target);
};
el('import').onclick=()=>{try{send(JSON.parse(el('json').value))}catch(e){afficherEtat('JSON illisible.')}};
el('backup').onclick=()=>{el('json').value=JSON.stringify(data.rows,null,2);el('json').select()};
afficherEtat('Lecture du suivi…',true);
google.script.run.withFailureHandler(e=>afficherEtat(e.message)).withSuccessHandler(show).charger();
</script></body></html>`;
}

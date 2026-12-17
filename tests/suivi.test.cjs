// Données arithmétiques de test isolées, jamais chargées dans le journal.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');

function app(){
  const store={};
  const ctx={
    PropertiesService:{getUserProperties:()=>({
      getProperties:()=>({...store}),setProperties:v=>Object.assign(store,v)
    })},
    LockService:{getUserLock:()=>({tryLock:()=>true,releaseLock(){}})}
  };
  vm.runInNewContext(fs.readFileSync('suivi/Code.gs','utf8'),ctx);
  return ctx;
}

test('journal vide, aucun compteur inventé',()=>{
  const a=app();
  assert.equal(a.charger().remaining,null);
  assert.equal(a.charger().videos.length,0);
  const x=a.importer([{id:'test',shares:0}]).videos[0];
  assert.equal(x.window,'inconnu');
  assert.equal(x.traffic,'inconnu');
  assert.equal(x.shares,0);
  assert.equal(x.views,null);
  for(const v of Object.values(x.rates))assert.equal(v,null);
});

test('pourcentages, champs absents, relectures et division par zéro',()=>{
  const a=app();
  const r={views:200,watch:3,duration:12,likes:7,shares:2,comments:0,saves:1,follows:1};
  const rates=a.rates_(r);
  assert.equal(rates.retention,25);
  assert.equal(rates.engagement,5);
  assert.equal(rates.sharing,1);
  assert.equal(rates.conversion,0.5);
  assert.equal(a.rates_({...r,saves:null}).engagement,null);
  assert.equal(a.rates_({...r,views:0}).conversion,null);
  assert.equal(a.rates_({...r,retention:0}).retention,0);
  assert.equal(a.rates_({...r,watch:15}).retention,125);
});

test('trois fenêtres et quatre trafics sans doublons ou écrasement',()=>{
  const a=app();
  const rows=['24h','72h','10j'].flatMap(window=>
    ['payant','organique','mixte','inconnu'].map(traffic=>({id:'test',window,traffic,watch:'1,5'})));
  assert.equal(a.importer(rows).videos.length,12);
  assert.equal(a.importer(a.charger().rows).videos.length,12);
  assert.throws(()=>a.importer([{id:'nouveau',likes:1},{...rows[0],watch:3}]));
  assert.equal(a.charger().videos.length,12);
  for(const change of [{window:'7j'},{traffic:'autre'},{duration:0},{likes:0.1},{views:-1},{drop:-1},{watch:'NaN'}]){
    assert.throws(()=>a.importer([{...rows[0],id:'autre',...change}]));
  }
});

test('Road to 10K fondé sur les totaux datés et non la somme des vidéos',()=>{
  const a=app();
  const rows=[{type:'compte',at:'2020-01-03T02:00:00+02:00',followers:10001},
    {type:'compte',at:'2020-01-01T00:00:00Z',followers:9990},{id:'test',follows:1}];
  const d=a.importer(rows);
  assert.equal(d.growth,11);
  assert.equal(d.remaining,0);
  assert.equal(d.account.length,2);
  assert.throws(()=>a.importer([{...rows[0],at:'2020-01-03T00:00:00Z',followers:10}]));
});

test('adaptateur sur fichier sans identifiants, colonnes partielles et contrôles',()=>{
  const a=app();
  const raw={format:'metricool',columns:{id:'a',window:'b',traffic:'c',shares:'d'},
    records:[{a:'test',b:'72h',c:'payant',d:0}]};
  const row=a.importer(raw).videos[0];
  assert.equal(row.source,'metricool');
  assert.equal(row.rates.sharing,null);
  assert.equal(row.shares,0);
  assert.throws(()=>a.importer({...raw,columns:{...raw.columns,shares:'absent'}}));
  assert.throws(()=>a.importer({...raw,columns:{...raw.columns,shares:'c'}}));
});

test('le classement exclut les autres trafics et les valeurs manquantes',()=>{
  const a=app();
  const page=a.page_();
  const js=page.split('<script>')[1].split('</script>')[0];
  new vm.Script(js);
  const rank=js.slice(js.indexOf('function classer('),js.indexOf('function draw('));
  vm.runInNewContext(rank,a);
  const r={topic:'Test',traffic:'organique',window:'24h',rates:{sharing:2}};
  const all=[r,{...r,topic:'test',rates:{sharing:4}},{...r,window:'72h'},
    {...r,traffic:'payant'},{...r,rates:{sharing:null}},{...r,topic:'Autre',rates:{sharing:10}}];
  const result=a.classer(all,'topic','organique','24h','sharing');
  assert.equal(result.length,2);
  assert.equal(result[0].label,'Autre');
  assert.equal(result[1].n,2);
  assert.equal(result[1].sum,6);
});

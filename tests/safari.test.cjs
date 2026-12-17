// node --test tests/safari.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto');
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const blob = (name, data) => ({
  getBytes: () => Buffer.from(data), getDataAsString: () => String(data),
  getName: () => name, setName() {return this}, setContentType() {return this}
});
const script = fs.readFileSync('safari/Code.gs', 'utf8');
function app() {
  const store = {GH_READ:'github_pat_dummy'};
  const docs = [];
  const artifact = {id: 42, name:'film-test-12-1', size_in_bytes:100,
    expires_at:new Date(Date.now()+86400000).toISOString(), digest:'sha256:'+hash('zip'),
    workflow_run:{id:12,head_branch:'v3-factory',repository_id:1499090928,head_repository_id:1499090928,head_sha:'ok'}};
  const run = {path:'.github/workflows/build.yml',head_sha:'ok',event:'push'};
  const ctx = {
    PropertiesService:{getScriptProperties:()=>({
      getProperty:k=>store[k], setProperty:(k,v)=>store[k]=v,
      getProperties:()=>({...store}),deleteProperty:k=>delete store[k]})},
    LockService:{getScriptLock:()=>({tryLock:()=>true,releaseLock(){}})},
    Drive:{Files:{
      list:({q})=>({files:docs.filter(x=>q.includes("'" + x.parent + "' in parents") && q.includes("name='"+x.name+"'"))}),
      create:(data,b)=>{
        const id=String(docs.length);
        const item={...data,id,parent:data.parents[0],ownedByMe:true,shared:false,trashed:false,
          permissions:[{role:'owner',type:'user'}],sha256Checksum:b && hash(b.getBytes())};
        docs.push(item);
        return item;
      },
      get:id=>docs[id]
    }},
    Utilities:{newBlob:t=>blob('',t),DigestAlgorithm:{SHA_256:'sha256'},
      computeDigest:(algo,b)=>Array.from(crypto.createHash(algo).update(b).digest()),
      unzip:()=>ctx.files},
    UrlFetchApp:{fetch:(url,opt)=>{
      assert.equal(opt.followRedirects,false);
      if (url.startsWith('https://api.github.com/')) {
        assert.equal(opt.headers.Authorization,'Bearer '+store.GH_READ);
        return {getResponseCode:()=>url.endsWith('/zip')?302:200,
          getContentText:()=>JSON.stringify(url.includes('artifacts?')?{artifacts:[artifact]}:run),
          getHeaders:()=>({Location:ctx.link})};
      }
      assert.equal(opt.headers,undefined);
      return {getResponseCode:()=>200,getBlob:()=>blob('','zip')};
    }},
    link:'https://test.blob.core.windows.net/zip?sig=dummy'
  };
  vm.runInNewContext(script,ctx);
  const files = {};
  for (const [dir,ends] of Object.entries(vm.runInNewContext('LAYOUT',ctx))) {
    for (const end of ends) files[dir+'/test'+end]='test';
  }
  files['rapports/test-qa.json']=JSON.stringify({id:'test',quality:{sha256:hash('test')},
    manifest:{paragraphs:[{text:'Exemple'}]}});
  files['checksums.json']=JSON.stringify({manifest:hash('manifest'),
    files:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,hash(v)]))});
  ctx.files=Object.entries(files).map(([k,v])=>blob('test/'+k,v));
  return {ctx,store,docs,artifact,run};
}

test('export, reçu en dernier et reprise sans doublon',()=>{
  const {ctx,store,docs}=app();
  ctx.synchroniser();
  assert.equal(docs.length,14);
  assert.equal(docs.at(-1).name,'checksums.json');
  delete store.film_42;
  ctx.synchroniser();
  assert.equal(docs.length,14);
  docs[0].shared=true;
  assert.throws(()=>ctx.synchroniser(),/PRIVE/);
});
test('refus des PR, branches externes et gros ZIP',()=>{
  const {ctx,store,docs,artifact,run}=app();
  run.event='pull_request';
  ctx.synchroniser();
  run.event='push';
  artifact.workflow_run.head_branch='main';
  ctx.synchroniser();
  artifact.workflow_run.head_branch='v3-factory';
  artifact.size_in_bytes=50000000;
  ctx.synchroniser();
  assert.equal(store.ETAT,'TAILLE');
  assert.equal(docs.length,1);
});
test('URL, empreinte et exceptions expurgées',()=>{
  const {ctx,artifact}=app();
  artifact.digest='wrong';
  assert.throws(()=>ctx.synchroniser(),/SHA256/);
  const next=app().ctx;
  next.link='https://test.blob.core.windows.net.invalid/file';
  assert.throws(()=>next.synchroniser(),/ORIGINE/);
  const bad=app().ctx;
  bad.UrlFetchApp.fetch=()=>{throw new Error('confidentiel')};
  assert.throws(()=>bad.synchroniser(),/^Error: TRANSFERT$/);
});
if (process.env.PILOT_DIR) test('dossier réel du pilote',()=>{
  const {ctx,docs}=app();
  const root=process.env.PILOT_DIR;
  const receipt=fs.readFileSync(root+'/checksums.json');
  const files=new Map([['checksums.json',blob('',receipt)]]);
  for(const name of Object.keys(JSON.parse(receipt).files)){
    files.set(name,blob(name,fs.readFileSync(root+'/'+name)));
  }
  ctx.exporter('root','chile-miners-2010',files);
  assert.equal(docs.at(-1).name,'checksums.json');
});

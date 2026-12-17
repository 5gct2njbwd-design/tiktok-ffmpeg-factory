// Script autonome privé. Ne jamais le déployer comme application web.
const API = 'https://api.github.com/repos/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/';
const REPO = 1499090928;
const FOLDER = 'application/vnd.google-apps.folder';
const FIELDS = 'id,name,mimeType,parents,ownedByMe,shared,trashed,permissions(type,role),sha256Checksum,appProperties';
const MATCH = /^film-([a-z0-9][a-z0-9_-]{0,63})-([0-9]+)-([0-9]+)$/;
const LAYOUT = {
  video: ['.mp4'], miniatures: ['-cover.jpg', '-profile.jpg'],
  textes: ['-description.txt', '-sources.txt'], rapports: ['.jpg', '-qa.json']
};

function installer() {
  // Aucun secret dans les arguments ou les journaux.
  if (!ScriptApp.getProjectTriggers().some(t => t.getHandlerFunction() === 'synchroniser')) {
    ScriptApp.newTrigger('synchroniser').timeBased().everyMinutes(10).create();
  }
  synchroniser();
}

function verifier(ok, code) {
  if (!ok) throw new Error(code);
}

function empreinte(bytes) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, bytes)
    .map(x => ('0' + (x & 255).toString(16)).slice(-2)).join('');
}

function github(route, jeton, status) {
  const reponse = UrlFetchApp.fetch(API + route, {
    headers: {Authorization: 'Bearer ' + jeton, Accept: 'application/vnd.github+json'},
    followRedirects: false, muteHttpExceptions: true
  });
  verifier(reponse.getResponseCode() === status, 'GITHUB');
  return status === 302 ? reponse.getHeaders() : JSON.parse(reponse.getContentText());
}

function extraire(a, jeton, id) {
  const h = github('artifacts/' + a.id + '/zip', jeton, 302);
  const lien = h.Location || h.location;
  // URL signée éphémère, sans transmettre le jeton à Azure.
  verifier(/^https:\/\/[a-z0-9-]+\.(blob\.core\.windows\.net|actions\.githubusercontent\.com)\//i.test(lien), 'ORIGINE');
  const rep = UrlFetchApp.fetch(lien, {followRedirects:false, muteHttpExceptions:true, escaping:false});
  verifier(rep.getResponseCode() === 200, 'ARCHIVE');
  const zip = rep.getBlob().setContentType('application/zip');
  verifier('sha256:' + empreinte(zip.getBytes()) === a.digest, 'SHA256');
  const fichiers = new Map();
  for (const blob of Utilities.unzip(zip)) {
    const nom = blob.getName();
    verifier(nom.startsWith(id + '/') && !fichiers.has(nom.slice(id.length + 1)), 'CONTENU');
    fichiers.set(nom.slice(id.length + 1), blob);
  }
  return fichiers;
}

function prive(obj, parent) {
  const p = obj.permissions || [];
  verifier(obj.ownedByMe === true && obj.shared === false && obj.trashed === false &&
    p.length === 1 && p[0].role === 'owner' && p[0].type === 'user' &&
    (!parent || (obj.parents || []).join() === parent) && /^[a-zA-Z0-9_-]+$/.test(obj.id), 'PRIVE');
  return obj.id;
}

function element(parent, nom, props, blob, sha) {
  // Les noms proviennent de constantes ou de MATCH, les propriétés de SHA-256.
  const critere = props.script ?
    "(name='" + nom + "' or appProperties has { key='script' and value='" + props.script + "' })" :
    "name='" + nom + "'";
  const r = Drive.Files.list({
    q: "trashed=false and '" + parent + "' in parents and " + critere,
    fields:'nextPageToken,incompleteSearch,files(id)', pageSize:2, spaces:'drive'
  });
  const liste = r.files || [];
  verifier(!r.nextPageToken && !r.incompleteSearch && liste.length <= 1, 'CONFLIT');
  let ref = liste[0];
  if (!ref) {
    const meta = {name:nom, parents:[parent], appProperties:props};
    if (!blob) meta.mimeType = FOLDER;
    ref = Drive.Files.create(meta, blob || null, {fields:'id'});
  }
  const obj = Drive.Files.get(ref.id, {fields:FIELDS});
  const cle = prive(obj, parent === 'root' ? null : parent);
  verifier(obj.name === nom && Object.keys(props).every(k => (obj.appProperties || {})[k] === props[k]), 'CONFLIT');
  verifier(blob ? obj.sha256Checksum === sha : obj.mimeType === FOLDER, 'CONFLIT');
  return cle;
}

function exporter(racine, id, fichiers) {
  const recu = fichiers.get('checksums.json');
  const doc = JSON.parse(recu.getDataAsString());
  const qa = JSON.parse(fichiers.get('rapports/' + id + '-qa.json').getDataAsString());
  const chemins = [];
  for (const groupe of Object.keys(LAYOUT)) {
    for (const fin of LAYOUT[groupe]) chemins.push(groupe + '/' + id + fin);
  }
  verifier(qa.id === id && qa.quality.sha256 === doc.files['video/' + id + '.mp4'] &&
    /^[a-f0-9]{64}$/.test(doc.manifest) && fichiers.size === chemins.length + 1 &&
    Object.keys(doc.files).length === chemins.length &&
    chemins.every(n => fichiers.has(n) && /^[a-f0-9]{64}$/.test(doc.files[n])), 'CONTENU');
  const texte = qa.manifest.paragraphs.map(p => p.text).join(' ').toLowerCase().trim().replace(/\s+/g,' ');
  const script = empreinte(Utilities.newBlob(texte).getBytes());
  const cible = element(racine, id, {script:script, manifest:doc.manifest});
  const dossiers = {};
  for (const chemin of chemins) {
    const [groupe, nom] = chemin.split('/');
    if (!dossiers[groupe]) dossiers[groupe] = element(cible, groupe, {});
    element(dossiers[groupe], nom, {}, fichiers.get(chemin).setName(nom), doc.files[chemin]);
  }
  element(cible, 'checksums.json', {}, recu.setName('checksums.json'), empreinte(recu.getBytes()));
}

function passage(stock) {
  const jeton = stock.getProperty('GH_READ');
  verifier(jeton && jeton.startsWith('github_pat_'), 'JETON');
  const racine = element('root', 'Les Marges de l’Histoire — V3', {factory:'lmdh-v3-safari'});
  const memo = stock.getProperties();
  const maintenant = Date.now();
  for (const k of Object.keys(memo)) {
    if (/^film_\d+$/.test(k) && Number(memo[k]) < maintenant) stock.deleteProperty(k);
  }
  let incident = '';
  for (let page = 1; page <= 10; page++) {
    const lot = github('artifacts?per_page=100&page=' + page, jeton, 200).artifacts;
    for (const a of lot) {
      const match = MATCH.exec(a.name);
      const w = a.workflow_run;
      if (!match || a.expired || !w || w.head_branch !== 'v3-factory' ||
          w.repository_id !== REPO || w.head_repository_id !== REPO ||
          String(w.id) !== match[2] || !Number.isSafeInteger(a.id)) continue;
      const cle = 'film_' + a.id;
      if (Number(memo[cle]) > maintenant) {
        if (memo[cle].startsWith('+')) incident = 'REPRISE';
        continue;
      }
      if (a.size_in_bytes > 49000000) {
        incident = 'TAILLE';
        continue;
      }
      const run = github('runs/' + w.id, jeton, 200);
      if (run.path !== '.github/workflows/build.yml' || run.head_sha !== w.head_sha ||
          !['workflow_dispatch','push'].includes(run.event)) continue;
      try {
        exporter(racine, match[1], extraire(a, jeton, match[1]));
        stock.setProperty(cle, String(Date.parse(a.expires_at)));
      } catch (e) {
        // Un conflit ne doit pas bloquer les autres épisodes.
        stock.setProperty(cle, '+' + String(maintenant + 3600000));
        throw e;
      }
      return;
    }
    if (lot.length < 100 || lot.every(a => Date.parse(a.created_at) < maintenant - 7*86400000)) break;
  }
  return incident || 'OK';
}

function synchroniser() {
  const verrou = LockService.getScriptLock();
  if (!verrou.tryLock(1000)) return;
  const stock = PropertiesService.getScriptProperties();
  try {
    stock.setProperty('ETAT', passage(stock));
  } catch (e) {
    // Aucune exception HTTP brute, URL signée ou valeur de propriété dans les journaux.
    const code = ['GITHUB','JETON','TAILLE','ORIGINE','CONTENU','ARCHIVE','SHA256','PRIVE','CONFLIT']
      .includes(e.message) ? e.message : 'TRANSFERT';
    stock.setProperty('ETAT', code);
    throw new Error(code);
  } finally {
    verrou.releaseLock();
  }
}

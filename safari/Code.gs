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

// Ne journaliser que des étapes définies ici. Conserver la dernière étape même
// si Apps Script interrompt brutalement l'exécution (durée ou mémoire).
let etape = 'INITIALISATION';
let suivi;
function tracer(nom) {
  etape = nom;
  if (suivi) suivi.setProperty('ETAPE', nom);
}

function http(rep, attendu, code) {
  const statut = rep.getResponseCode();
  if (statut !== attendu) {
    if (Number.isInteger(statut) && statut >= 100 && statut < 600) tracer(etape + '_HTTP_' + statut);
    throw new Error(code);
  }
}

function github(route, jeton, status) {
  tracer(status === 302 ? 'GITHUB_LIEN_ZIP' : route.startsWith('runs/') ? 'GITHUB_RUN' : 'GITHUB_LISTE');
  const reponse = UrlFetchApp.fetch(API + route, {
    headers: {Authorization:'Bearer ' + jeton, Accept:'application/vnd.github+json'},
    followRedirects:false, muteHttpExceptions:true
  });
  http(reponse, status, 'GITHUB');
  if (status === 302) return reponse.getHeaders();
  tracer(etape + '_JSON');
  return JSON.parse(reponse.getContentText());
}

function cheminsAttendus(id) {
  const chemins = [];
  for (const groupe of Object.keys(LAYOUT)) {
    for (const fin of LAYOUT[groupe]) chemins.push(groupe + '/' + id + fin);
  }
  return chemins;
}

const TYPES = {mp4:'video/mp4', jpg:'image/jpeg', txt:'text/plain', json:'application/json'};

// Actions écrit les entrées STORE en flux, avec les tailles après les données
// (bit 3). Les lecteurs ZIP séquentiels peuvent refuser ces descripteurs.
// Lire les positions dans le répertoire central du ZIP déjà authentifié.
function lireStore(b, id) {
  tracer('ZIP_REPERTOIRE');
  const u16 = i => (b[i] & 255) + (b[i+1] & 255) * 256;
  const u32 = i => u16(i) + 65536 * u16(i+2);
  const fin = b.length - 22;
  const attendus = new Set(cheminsAttendus(id).concat('checksums.json'));
  verifier(fin >= 0 && u32(fin) === 0x06054b50 && !u16(fin+20) && !u32(fin+4) &&
    u16(fin+8) === attendus.size && u16(fin+10) === attendus.size, 'CONTENU');
  const debut = u32(fin+16);
  verifier(debut + u32(fin+12) === fin, 'CONTENU');
  const fichiers = new Map();
  let pos = debut, precedent = 0;
  while (pos < fin) {
    verifier(pos+46 <= fin && u32(pos) === 0x02014b50 && !u16(pos+10) &&
      !(u16(pos+8) & ~0x808) && !u16(pos+34), 'CONTENU');
    const taille = u32(pos+20), n = u16(pos+28), local = u32(pos+42);
    verifier(taille > 0 && taille === u32(pos+24) && n <= 200 && pos+46+n <= fin &&
      local === precedent && local+30+n <= debut && u32(local) === 0x04034b50 &&
      u16(local+6) === u16(pos+8) && !u16(local+8) && u16(local+26) === n, 'CONTENU');
    let nom = '';
    for (let j=0; j<n; j++) {
      verifier(b[local+30+j] === b[pos+46+j], 'CONTENU');
      nom += String.fromCharCode(b[pos+46+j] & 255);
    }
    const chemin = nom.slice(id.length+1);
    verifier(nom.startsWith(id + '/') && attendus.delete(chemin), 'CONTENU');
    const start = local + 30 + n + u16(local+28), stop = start + taille;
    verifier(stop <= debut && (!chemin.endsWith('.json') || taille <= 4000000), 'CONTENU');
    precedent = stop;
    if (u16(pos+8) & 8) {
      const d = stop + (u32(stop) === 0x08074b50 ? 4 : 0);
      verifier(d+12 <= debut && u32(d) === u32(pos+16) &&
        u32(d+4) === taille && u32(d+8) === taille, 'CONTENU');
      precedent = d+12;
    }
    fichiers.set(chemin, {start, stop});
    pos += 46 + n + u16(pos+30) + u16(pos+32);
  }
  verifier(pos === fin && precedent === debut && !attendus.size, 'CONTENU');
  for (const [chemin, plage] of fichiers) {
    const ext = chemin.split('.').pop();
    tracer('ZIP_EXTRACTION_' + ext.toUpperCase());
    fichiers.set(chemin, Utilities.newBlob(b.slice(plage.start, plage.stop), TYPES[ext], chemin));
  }
  return fichiers;
}

function extraire(a, jeton, id) {
  const h = github('artifacts/' + a.id + '/zip', jeton, 302);
  const lien = h.Location || h.location;
  verifier(/^https:\/\/[a-z0-9-]+\.(blob\.core\.windows\.net|actions\.githubusercontent\.com)\//i.test(lien), 'ORIGINE');
  tracer('ZIP_TELECHARGEMENT');
  const rep = UrlFetchApp.fetch(lien, {followRedirects:false, muteHttpExceptions:true, escaping:false});
  http(rep, 200, 'ARCHIVE');
  tracer('ZIP_LECTURE');
  const zip = rep.getBlob().setContentType('application/zip');
  const bytes = zip.getBytes();
  tracer('ZIP_SHA256');
  verifier('sha256:' + empreinte(bytes) === a.digest, 'SHA256');
  if (bytes.length >= 30 && bytes[8] === 0 && bytes[9] === 0) return lireStore(bytes, id);
  tracer('ZIP_DECOMPRESSION');
  const fichiers = new Map();
  const attendus = new Set(cheminsAttendus(id).concat('checksums.json'));
  for (const blob of Utilities.unzip(zip)) {
    const nom = blob.getName(), chemin = nom.slice(id.length+1);
    verifier(nom.startsWith(id + '/') && attendus.delete(chemin), 'CONTENU');
    fichiers.set(chemin, blob);
  }
  verifier(!attendus.size, 'CONTENU');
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
  const type = props.factory ? 'RACINE' : props.script ? 'EPISODE' :
    !blob ? 'DOSSIER' : nom === 'checksums.json' ? 'RECU' : nom.split('.').pop().toUpperCase();
  tracer('DRIVE_LISTE_' + type);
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
    tracer('DRIVE_CREATION_' + type);
    if (blob) meta.mimeType = TYPES[nom.split('.').pop()];
    ref = Drive.Files.create(meta, blob || null, {fields:'id'});
  }
  tracer('DRIVE_LECTURE_' + type);
  const obj = Drive.Files.get(ref.id, {fields:FIELDS});
  tracer('DRIVE_PRIVE_' + type);
  const cle = prive(obj, parent === 'root' ? null : parent);
  tracer('DRIVE_IDENTITE_' + type);
  verifier(obj.name === nom && Object.keys(props).every(k => (obj.appProperties || {})[k] === props[k]), 'CONFLIT');
  if (blob) tracer('DRIVE_SHA256_' + type);
  verifier(blob ? obj.sha256Checksum === sha : obj.mimeType === FOLDER, 'CONFLIT');
  return cle;
}

function lireJson(blob, type) {
  tracer(type + '_LECTURE');
  verifier(blob, 'CONTENU');
  const texte = blob.getDataAsString('UTF-8').replace(/^\uFEFF/, '');
  tracer(type + '_JSON');
  const objet = JSON.parse(texte);
  verifier(objet && typeof objet === 'object' && !Array.isArray(objet), 'CONTENU');
  return objet;
}

function exporter(racine, id, fichiers) {
  const recu = fichiers.get('checksums.json');
  const doc = lireJson(recu, 'RECU');
  const chemins = cheminsAttendus(id);
  tracer('RECU_STRUCTURE');
  verifier(doc.files && /^[a-f0-9]{64}$/.test(doc.manifest) && fichiers.size === chemins.length + 1 &&
    Object.keys(doc.files).length === chemins.length &&
    chemins.every(n => fichiers.has(n) && /^[a-f0-9]{64}$/.test(doc.files[n])), 'CONTENU');
  const cheminQA = 'rapports/' + id + '-qa.json';
  const rapport = fichiers.get(cheminQA);
  tracer('QA_SHA256');
  verifier(empreinte(rapport.getBytes()) === doc.files[cheminQA], 'SHA256');
  const qa = lireJson(rapport, 'QA');
  tracer('QA_IDENTITE_VIDEO');
  verifier(qa.id === id && qa.quality && qa.quality.sha256 === doc.files['video/' + id + '.mp4'], 'CONTENU');
  tracer('QA_PARAGRAPHES');
  const paragraphes = qa.manifest && qa.manifest.paragraphs;
  verifier(Array.isArray(paragraphes) && paragraphes.length &&
    paragraphes.every(p => p && typeof p.text === 'string' && p.text.trim()), 'CONTENU');
  const texte = paragraphes.map(p => p.text).join(' ').toLowerCase().trim().replace(/\s+/g,' ');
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

function passage(stock, manuel) {
  tracer('CONFIGURATION');
  const jeton = stock.getProperty('GH_READ');
  verifier(jeton && jeton.startsWith('github_pat_'), 'JETON');
  const racine = element('root', 'Les Marges de l’Histoire — V3', {factory:'lmdh-v3-safari'});
  const memo = stock.getProperties();
  const maintenant = Date.now();
  const echecs = [];
  for (const k of Object.keys(memo)) {
    if (!/^film_\d+$/.test(k)) continue;
    const echec = memo[k].startsWith('+');
    const limite = Number(memo[k]) + (echec ? 90*86400000 : 0);
    if (limite < maintenant) stock.deleteProperty(k);
    else if (echec) echecs.push(k);
  }
  let incident = manuel && echecs.length ? 'ECHEC_INTROUVABLE' : '';
  for (let page = 1; page <= 10; page++) {
    const lot = github('artifacts?per_page=100&page=' + page, jeton, 200).artifacts;
    for (const a of lot) {
      const match = MATCH.exec(a.name);
      const w = a.workflow_run;
      if (!match || a.expired || !w || w.head_branch !== 'v3-factory' ||
          w.repository_id !== REPO || w.head_repository_id !== REPO ||
          String(w.id) !== match[2] || !Number.isSafeInteger(a.id)) continue;
      const cle = 'film_' + a.id;
      const echec = echecs.includes(cle);
      if (manuel && echecs.length && !echec) continue;
      if (Number(memo[cle]) > maintenant && !(manuel && echec)) {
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
        tracer('VALIDATION_FINALE');
        stock.setProperty(cle, String(Date.parse(a.expires_at)));
        return 'EXPORTE';
      } catch (e) {
        // Un conflit ne doit pas bloquer les autres épisodes.
        stock.setProperty(cle, '+' + String(maintenant + 3600000));
        throw e;
      }
    }
    if (lot.length < 100 || lot.every(a => Date.parse(a.created_at) < maintenant - 7*86400000)) break;
  }
  return incident || 'AUCUN_NOUVEAU_FILM';
}

function synchroniser() {
  executer(false);
}

// Relance immédiate du premier échec disponible, y compris les anciens
// marqueurs +timestamp. Les succès ne sont jamais réinitialisés.
function testerTransfert() {
  executer(true);
}

function executer(manuel) {
  const verrou = LockService.getScriptLock();
  if (!verrou.tryLock(1000)) {
    if (manuel) throw new Error('TRANSFERT_EN_COURS');
    return;
  }
  const stock = PropertiesService.getScriptProperties();
  suivi = stock;
  try {
    const resultat = passage(stock, manuel);
    stock.setProperty('ETAT', resultat);
    if (resultat === 'EXPORTE') stock.setProperty('DIAGNOSTIC', 'EXPORTE');
    if (manuel && typeof console !== 'undefined') console.log(resultat);
  } catch (e) {
    // Ces codes et les étapes sont internes. Aucune réponse brute ni URL.
    const code = ['GITHUB','JETON','TAILLE','ORIGINE','CONTENU','ARCHIVE','SHA256','PRIVE','CONFLIT']
      .includes(e && e.message) ? e.message : 'TRANSFERT';
    const statut = e && e.details && e.details.code;
    const httpDrive = etape.startsWith('DRIVE_') && Number.isInteger(statut) &&
      statut >= 400 && statut < 600 ? '_HTTP_' + statut : '';
    const diagnostic = etape + httpDrive + '_' + code;
    stock.setProperty('DIAGNOSTIC', diagnostic);
    stock.setProperty('ETAT', diagnostic);
    throw new Error(manuel ? diagnostic : code);
  } finally {
    suivi = null;
    verrou.releaseLock();
  }
}

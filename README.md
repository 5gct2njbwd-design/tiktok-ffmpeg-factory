# Les Marges de l’Histoire · Factory V2.1

Studio Cloud de courts documentaires en français. Le premier épisode raconte l’atterrissage de Perseverance, le 18 février 2021. Il utilise des documents NASA/JPL et des simulations identifiées à l’écran. Aucun compte de synthèse vocale ni aucune clé API ne sont nécessaires pour cet exemple.

## Comparatif Mars sur iPhone

Dans les artefacts du mode audition, télécharger **voix-mars-v21** (30 jours) et **extrait-mars-v21** (14 jours). Décompresser dans Fichiers et écouter les M4A A à E au même volume. La voix D a été retenue. Le mode audition recalcule les repères de sous-titres sur la prise choisie et limite la vidéo à 15–20 secondes. Le paragraphe est isolé du lot de production.

Pour refaire le test sur une autre prise, utiliser par exemple `gh workflow run build.yml --ref factory-v2.1 -f mode=audition -f voice=D`. Le mode original contrôle le fichier V2 tant que son artefact reste disponible. Le lot Mars utilise D.

## Production avec la voix D

Pour le test définitif, utiliser `gh workflow run build.yml --ref factory-v2.1 -f mode=production -f video_id=mars-2021`. Le moteur conserve la réalisation V2. La démonstration de référence reste dans `examples/mars.json`.

Pour un script externe, placer le texte original dans les champs `scenes[].text` du JSON, avec les indications visuelles séparées. Exécuter `python render.py --input mon-lot.json` ou importer le lot dans `batch.json` sur Actions. La synthèse lit directement les phrases fournies, sans passer par le guide de rédaction. En cas de dépassement, changer le découpage ou les pauses. Aucun mot n’est supprimé automatiquement.

Choisir `"narrator": "D"` pour Supertonic 3 M5 et éventuellement `"speed": 1.12` (1,10 à 1,15). Les silences de bord sont raccourcis, les pauses internes sont conservées et `pause` ajoute par défaut 0,12 s. Après correction de tempo à hauteur constante si nécessaire, Vosk recalcule les repères sur la piste obtenue. La mesure inclut toutes les pauses et exclut la ponctuation isolée. En dehors de 165 à 180 mots/min, le rendu D s’arrête avec un diagnostic. Pour le secours, sélectionner `"narrator": "piper"` ou omettre ce champ comme dans les anciens lots. Aucun changement de voix silencieux en cas d’erreur.

### Depuis Safari sur iPhone

1. Sur GitHub, ouvrir **Actions → Build TikTok videos → Run workflow**. Sélectionner la branche portant la V2. Une fois la V2 intégrée dans main, choisir le mode production et laisser video_id vide pour tout le lot, ou saisir un identifiant. Laisser le test Coverr décoché.
2. Ouvrir l’exécution terminée. Sous **Artifacts**, toucher **tiktok-videos-…**. Il faut être connecté à GitHub. Si un bouton manque, demander la version pour ordinateur dans Safari.
3. Dans **Fichiers → Téléchargements**, toucher le ZIP pour le décompresser. Contrôler le JPG, la vidéo avec le son et les sources JSON. Ouvrir le MP4 puis **Partager → Enregistrer la vidéo**. Joindre les crédits du TXT lors de la publication. Les téléchargements expirent après deux jours.
4. Pour changer le programme, ouvrir **batch.json → crayon → Commit changes**. Garder la démonstration de référence dans [examples/mars.json](examples/mars.json). Le format des scènes a changé depuis la V1.

Avant fusion, le formulaire GitHub peut afficher les champs de l’ancien workflow de main. Sur factory-v2.1, une exécution sans mode lance le comparatif court. Les PR exécutent uniquement les tests hors ligne et le contrôle du lot.

**Confidentialité.** Le dépôt actuel est public. Le code, les textes, les fichiers ajoutés, les journaux et les artefacts peuvent être consultés par des tiers. Ne jamais déposer d’enregistrement confidentiel ni de clé. Pour une voix privée ou un sujet sous embargo, utiliser un dépôt privé et vérifier d’abord le budget Actions.

## Deux films par jour

Préparer deux entrées différentes par jour avec le même champ `publish_on` au format AAAA-MM-JJ. Après intégration sur la branche par défaut, dans **Settings → Secrets and variables → Actions → Variables**, créer `FACTORY_DAILY` avec la valeur `true`. Le lancement est prévu à 06 h 17 UTC et sélectionne la date de Paris. GitHub peut décaler ou suspendre des déclenchements. Un calendrier incomplet échoue avec le nombre d’entrées trouvées. Désactiver la variable pour mettre en pause. Ne pas l’activer sur la seule démo.

Une production de 60 films suppose 60 scripts sourcés sur 30 jours. Le système automatise le montage à partir du lot. La rédaction, la vérification éditoriale, la publication et les droits des personnes restent à la charge de l’éditeur. Pour une reprise, lancer seulement l’identifiant en échec. Les films validés du même lot restent récupérables. Le mode CLI `--resume` évite de refaire un MP4 déjà validé si son empreinte et celle des entrées correspondent sur le même disque. Un nouveau runner GitHub repart sans les exports précédents.

## Contrat JSON

- Racine `videos`, liste d’objets avec `id` unique (minuscules, chiffres, tirets, soulignés), `title`, `date` de l’événement depuis 2001, `sources` factuelles et `scenes`. Facultatif `music` (booléen, ambiance instrumentale originale), `length_scale` de 0,85 à 1,25 (plus élevé = plus lent), `publish_on` et `assets`.
- Une scène est un plan. Les champs `text` successifs constituent le script. Viser 22 à 26 phrases brèves, environ 6 à 10 mots chacune. Durée imposée de 2 à 5 s par plan avec les pauses, 60 à 90 s au total. Scinder le plan si le journal signale un dépassement. Écrire les nombres en lettres. Le champ `display` permet une transcription équivalente abrégée, par exemple une date en chiffres.
- `visual_query` décrit le sujet concret. Sans `asset`, le moteur recherche des illustrations, dans l’ordre Coverr si configuré, Commons images, Commons vidéos. Pour imposer un ordre, utiliser `providers`. Les valeurs sont `coverr`, `commons-image`, `commons-video`, `nasa-image` et `nasa-video`. Les recherches NASA automatiques privilégient la prudence et exigent un crédit JPL explicite. Beaucoup de recherches ne satisfont pas ce filtre. Un résultat de recherche ne prouve jamais un fait.
- Un `asset` désigne une entrée validée de `assets` avec `nasa_id` du catalogue images.nasa.gov, `media` (image ou video), `kind` (archive ou illustration), `credit` et éventuellement `license` (URL, politique JPL par défaut). Utiliser uniquement des documents dont on a vérifié la date, la provenance, la licence et les restrictions. Les identifiants de la démo sont fixés pour préserver le sens du récit. Un document indisponible provoque un échec.
- `start` est le départ dans la vidéo source en secondes. `focus` contient [x, y, zoom] avec les coordonnées relatives de 0 à 1 et un zoom de 1 à 4. Sinon, détection de la zone de détail. Vérifier les sujets coupés et les textes déjà présents dans les médias. Le recadrage peut agrandir des archives peu définies.
- `accent` choisit un mot jaune, `break_after` la limite souhaitée entre deux groupes de mots, `pause` le silence final de 0 à 1 seconde. Les horodatages suivent les mots reconnus pour D ou les phonèmes pour Piper. Si le nombre de mots diffère ou si `display` est fourni, la phrase entière suit son extrait vocal. Une seule couche de texte parlé, deux lignes au maximum.

Exemple de plan à recherche automatique, à insérer parmi les autres scènes du lot.

```json
{
  "text": "Sur Terre, on attend toujours la réponse.",
  "accent": "réponse",
  "visual_query": "radio telescope desert",
  "providers": ["coverr", "commons-image", "commons-video"]
}
```

## Voix personnelle et Coverr

Des mémos vocaux M4A, WAV ou MP3 déposés dans `voice/<id>/01.m4a`, `02.m4a`, etc. remplacent automatiquement la synthèse. Un fichier par scène, dans l’ordre, sans long silence. Le sous-titre reprend la phrase complète pendant le plan. Le dossier doit être complet. Aucun clonage vocal, aucun envoi à un service de voix. Ne pas envoyer de mémo privé sur un dépôt public.

Pour Coverr, créer une application sur [Developers](https://coverr.co/developers). Dans **Settings → Secrets and variables → Actions → New repository secret**, enregistrer uniquement `COVERR_API_KEY`. Cocher **Tester Coverr uniquement** pour tester la recherche, un téléchargement et le décodage de 90 images. Si le test échoue, contrôler le secret, le quota et le domaine de téléchargement. Aucun abonnement n’est requis pour la démonstration Mars.

[Videos by Coverr](https://coverr.co/?utm_source=tiktok_ffmpeg_factory&utm_medium=referral&utm_campaign=api) · Ajouter « Videos by Coverr (coverr.co) » à la description de tout film utilisant ces médias. Conserver les attributions Commons et JPL. Lire [l’audit](AUDIT.md) avant publication.

## Reproduire sur un runner Linux

Python 3.12, FFmpeg et ffprobe avec libx264 et AAC, polices `fonts-open-sans`.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python render.py --check
python render.py --input examples/mars.json --output output --resume
```

Le JPG présente chaque plan à mi-parcours. Le JSON documente les sources, les condensats SHA-256, les repères de sous-titres et les mesures. Le TXT fournit les crédits à reprendre. Le cache local des médias bruts est exclu de Git et des artefacts. Le comparatif conserve aussi un cache des modèles de voix. Respecter les conditions de chaque fournisseur avant de conserver un original.

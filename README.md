# Les Marges de l’Histoire · V3, phase 3

Un fichier JSON suffit pour produire un lot de 1 à 30 épisodes, avec au plus trois rendus simultanés. Chaque film conserve le moteur V3 de phase 1 et ses contrôles. Aucune publication automatique. Google Drive reste facultatif.

[Spécification](V3_SPEC.md) · [Mesures 1, 3 et 5](MESURES.md) · [Consigne ChatGPT](inbox/CHATGPT.md) · [Schéma du lot](inbox/schema.json) · [Exemple complet](episodes/chile-miners-2010.json) · [Connecter Drive](DRIVE.md) · [Audit](AUDIT-V3.md) · [Modes V2](README-V2.md)

## Voix officielle Charon

Les productions GitHub V3 utilisent Gemini 3.8 Flash TTS, voix Charon : une seule génération par épisode, puis alignement Vosk et découpage vidéo sur les mots effectivement prononcés. La variable de dépôt `FACTORY_VOICE_PROVIDER=supertonic` permet un retour manuel à l'ancienne voix ; aucune bascule ou nouvelle synthèse automatique en cas d'erreur API. Les benchmarks et les tests locaux restent sur Supertonic. Le secret Actions `GEMINI_API_KEY` doit correspondre au projet choisi par le propriétaire. Le quota gratuit dépend du compte ; aucune facturation n'est activée par le moteur. Vérifier la diction et les droits d'utilisation avant publication.

Le JSON conserve `speed`, `pause` et `seed` pour la compatibilité Supertonic, mais Charon les ignore : le texte et sa ponctuation commandent la prosodie. La narration est limitée à 1600 caractères, avec un objectif de 185–205 mots, 61–75 secondes et 170–185 mots/minute. Le contrôle qualité signale les coupes déplacées sur des mots voisins réellement repérés et refuse un montage hors limites. En cas d'échec, ajuster le manifeste, ne pas accélérer l'audio.

## Illustrations originales ChatGPT

[Importer les illustrations depuis une session habilitée](inbox/ILLUSTRATIONS.md) sans téléchargement sur iPhone. Les créations ChatGPT et les archives Commons peuvent coexister dans le même [épisode](episodes/apollo-8-earthrise.json). La sélection du lot déclenche le workflow habituel.

## Suivi et expériences depuis Safari

[Installer le journal privé Road to 10K](suivi/README.md) dans un projet Apps Script séparé. Le suivi manuel conserve les relevés TikTok à 24 h, 72 h et 10 jours, les expériences et les classements par trafic. Ne pas enregistrer les statistiques du compte dans ce dépôt public. L’API Metricool est désactivée.

La [consigne ChatGPT](inbox/CHATGPT.md) demande désormais un bloc `editorial` avec sujet, structure, intention d’accroche, expérience éventuelle et indices des plans de relance. Les manifestes existants restent compatibles. Avec ce bloc, l’image et le premier sous-titre commencent à la première trame. Le moteur retire l’attente avant la première consonne en conservant environ 3 ms de marge. Il recalcule les repères sans modifier la vitesse, le texte ou la hauteur. Le premier plan doit durer de 2 à 3 s. La première relance intervient au plus tard à 7,6 s et les suivantes à 12 s d’intervalle maximum, conclusion comprise. Le rapport QA indique `quality.voice_onset_ms` et `quality.beat_seconds`. Vérifier éditorialement la force de la première image et le sens des relances, ainsi que l’absence de fondu intégré dans la source.

Tests du suivi et du transfert Drive sous Node avec `node --test tests/*.test.cjs`. Aucun secret nécessaire.

## Depuis Safari sur iPhone

1. Donner à ChatGPT la [consigne](inbox/CHATGPT.md), le schéma et l’exemple avec les sujets souhaités. Demander **current.json**. Relire les faits, les images et les droits. Le dépôt et ses journaux sont publics. Aucun secret ou média confidentiel.
2. Sur [v3-factory/inbox](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/tree/v3-factory/inbox), choisir **Add file → Upload files** ou modifier le fichier existant avec le crayon. Enregistrer seulement **inbox/current.json** sur **v3-factory**. Pour un essai, copier [example.json](inbox/example.json) sous ce nom. Ne pas modifier le code. Les médias distants autorisés sont récupérés pendant le rendu.
3. **Option en un geste** — Dans [Variables du dépôt](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/settings/variables/actions), créer une fois `FACTORY_AUTO` avec la valeur `true`. Chaque mise à jour de ce fichier sur cette branche lance alors le lot. Attendre la fin avant d’en envoyer un autre. GitHub peut remplacer une exécution en attente si plusieurs lots s’accumulent.
4. **Sans déclenchement automatique** — Ouvrir [Build TikTok videos](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/workflows/build.yml) → **Run workflow** → **v3-factory**. Choisir **batch** et laisser les noms vides. Si GitHub masque les champs, le mode automatique lit le même fichier. En son absence, le mode automatique utilise `episodes/current.json` puis, à défaut, le pilote chilien. Demander la version pour ordinateur de Safari si nécessaire.
5. Ouvrir le résumé de l’exécution. Sous **Artifacts**, télécharger un ZIP **film-…** par épisode réussi (7 jours, jusqu’à 90 avec `FACTORY_ARCHIVE=true`) et **mesures-…** pour les statistiques (14 jours). Dans **Fichiers → Téléchargements**, décompresser, ouvrir le MP4, toucher **Partager → Enregistrer la vidéo**. Avec [Drive activé](DRIVE.md), retrouver directement le dossier dans Safari sur drive.google.com. Contrôler le son, les sous-titres, la planche, la grille et les crédits avant diffusion.
6. **Échec** — Pour une panne temporaire, utiliser **Re-run failed jobs** ou relancer le job du film concerné. Pour corriger le contenu, remplacer le JSON par un lot contenant seulement les épisodes corrigés ou renseigner `only_id` en mode **batch** si le formulaire le propose. Une relance GitHub de la même exécution utilise l’ancienne révision.

## Lots et relances en ligne de commande

Ces commandes sont des alternatives. Remplacer les exemples de noms et d’identifiants par les siens.

```bash
gh workflow run build.yml --ref v3-factory -f mode=batch
gh workflow run build.yml --ref v3-factory -f mode=batch -f video_id=nom1,nom2
gh workflow run build.yml --ref v3-factory -f mode=batch -f only_id=identifiant
python -m v3.batch plan
python -m v3.batch run --parallel 3
python -m v3.batch run --only identifiant
```

- **Entrée** — La clé `episodes` contient des manifestes complets ou des noms de fichiers sous `episodes/` sans extension. `video_id` (localement `--names`) remplace cette liste. `only_id` (localement `--only`) filtre par ID du manifeste, y compris si le nom du fichier diffère. Pour relancer un lot nommé, redonner aussi les noms.
- **Protection** — Identifiants uniques et narrations distinctes après normalisation de la casse et des espaces. Un lot illisible, une référence introuvable ou un doublon bloque la planification. Ensuite chaque épisode est indépendant. Une seule nouvelle tentative automatique pour un téléchargement distant transitoire. Les autres erreurs arrêtent le film concerné.
- **Stockage** — Sous `output/batch/<id>/`, dossiers `video`, `miniatures`, `textes`, `rapports` et reçu `checksums.json`. En local, une sortie identique et vérifiée est réutilisée. Une sortie différente sous le même ID est refusée. Les machines GitHub sont temporaires, donc un nouveau lancement complet peut recalculer les films. Drive vérifie aussi l’ID et la narration entre les lots, sans écrasement.
- **Cache** — Dépendances Python, Supertonic, Vosk et médias distants contrôlés. Le cache GitHub des médias est restauré par identifiant. Le cache local est partagé entre les épisodes. Les données en cache peuvent expirer, les empreintes restent contrôlées.
- **Mesures** — Chaque tâche consigne le temps écoulé, les secondes CPU utilisateur et système, le pic mémoire par processus, les octets livrés et les essais dans `output/metrics/`. Le résumé consolide ces valeurs. Le mode `benchmark` reproduit le pilote 1, 3 ou 5 fois sans exporter les copies. Le plafond reste fixé à trois.
- **Compatibilité** — Pour retrouver les archives individuelles de phase 1, choisir explicitement `episode` avec un seul nom. Les ZIP **episode-v3-…** et **controle-v3-…** restent alors disponibles 14 jours.

## Préparer un autre épisode sans changer le code

Dupliquer le manifeste d’exemple dans `episodes/current.json` ou `episodes/<nom>.json` sur **v3-factory**. Conserver l’exemple pour les tests. Utiliser les [sources distantes autorisées](inbox/CHATGPT.md) ou des chemins relatifs à la racine pour les médias locaux. Un manifeste contient toutes les décisions de production. Il ne s’appuie ni sur le script Python du Chili ni sur le lot Mars.

- **Identité** — `version` vaut 3. Choisir un `id` court en minuscules sans espaces, un `title`, une `date` ISO et une `description`. L’identifiant détermine les noms en sortie.
- **Faits** — pour chaque affirmation importante, renseigner dans `facts` une formulation vérifiée, une URL et `verified: true` après lecture de la source. Une recherche d’image ne constitue pas une source factuelle.
- **Voix** — chaque objet de `paragraphs` contient le `text` prononcé en français, les nombres en lettres, éventuellement une `pause` finale en secondes de 0 à 1 et une graine `seed` reproductible. La vitesse globale `speed` va de 1,10 à 1,15. Viser initialement 185 à 210 mots. La durée et le débit mesurés décident de l’acceptation. Le moteur ne réécrit pas le texte et n’accélère aucun segment pour le faire tenir.
- **Typographie** — `display` permet de représenter plusieurs mots parlés par un seul groupe visuel. Par exemple `{"start":3,"count":3,"word":"2010,"}` affiche « 2010, » à la place de « deux mille dix, ». Utiliser ces remplacements dans l’ordre et sans chevauchement.
- **Visuels** — les clés de `assets` nomment des fichiers `image` ou `video` déjà sélectionnés. Pour un média local, fournir `file`, `sha256` obtenu avec `sha256sum chemin`, `credit`, `license`, `kind` et `rights_checked: true`. Une archive exige `provider`, `page` et `license_url`. Les valeurs admises figurent dans [le validateur](v3/manifest.py). Utiliser `reconstruction` pour une reconstitution IA, `illustration` pour une autre illustration et `diagram` pour les schémas de profondeur ou de puits. Le moteur affiche leur statut. Les vérifications automatiques portent sur les déclarations, les formats et les empreintes. L’examen des droits et des faits reste éditorial.
- **Montage** — tous les indices commencent à zéro. `shots[].start` désigne [paragraphe, mot prononcé] avant les substitutions. Commencer à [0,0], dans l’ordre, et viser 2 à 5 s par plan. Renseigner `asset`, `accent` et éventuellement `split` (nombre de groupes affichés avant le second sous-titre), `focus` [x, y, zoom] et `offset` en secondes pour une vidéo. `music_lift` choisit le plan du changement musical. Sans lui, la piste originale V2 reste continue.
- **Couverture** — `cover_shot` choisit le plan de fond. Préférer une photo d’archive dont le sujet reste visible dans la partie haute. Renseigner `cover_title`, éventuellement `cover_bridge`, puis `cover_impact` et `cover_footer` avec la date à afficher. La description reste séparée.

## Exécuter et contrôler

Avec Python 3.12, FFmpeg, ffprobe et les polices Open Sans disponibles sous Linux, depuis la racine du dépôt, dans un environnement virtuel actif, exécuter les commandes suivantes.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m v3 episodes/chile-miners-2010.json --check
python -m v3 episodes/chile-miners-2010.json
```

Le prévol contrôle le manifeste, les médias et le cadrage sans synthèse. Le rendu télécharge les poids gratuits de Supertonic 3 et Vosk au premier passage, vérifie leurs empreintes et travaille sur CPU. Pour lancer la même production sur GitHub, utiliser `gh workflow run build.yml --ref v3-factory -f mode=episode -f video_id=chile-miners-2010`.

Dans `output/v3/`, le préfixe est l’identifiant du film. Le MP4 vertical et le JPG de contrôle sont accompagnés de `-cover.jpg` (1080 × 1920), `-profile.jpg` (1080 × 1440), `-description.txt`, `-sources.txt` et `-qa.json`. Le rapport reproduit le manifeste, les repères, les sources et les contrôles du fichier encodé.

Le moteur refuse un film hors de 61–75 s ou de 170–185 mots/min, une coupe sans repère exploitable, une image manquante, des sous-titres incohérents ou un échec des contrôles audio et vidéo. En cas d’échec, consulter l’étape concernée, ajuster le manifeste et relancer. La liste `quality.unmatched` indique les mots que Vosk n’a pas datés. L’écart d’ancrage mesure l’arrondi aux images, pas la précision linguistique du modèle.

## Polices et compatibilité

Les deux polices [Noto Sans Display ExtraCondensed Black Italic](https://github.com/notofonts/noto-fonts/blob/main/hinted/ttf/NotoSansDisplay/NotoSansDisplay-ExtraCondensedBlackItalic.ttf) et [Noto Sans Bold](https://github.com/notofonts/noto-fonts/blob/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf) proviennent du dépôt officiel Noto. Elles sont installées avec le template, [sous SIL OFL](template-lmdh-v2/fonts/LICENSE). Le moteur vérifie leur SHA-256 avant chaque couverture. Le script fourni conserve ses éléments graphiques et recadre séparément la marque et le titre dans la zone centrale de 860 × 1150 pixels.

Les modes historiques `audition`, `original` et `production` restent disponibles. Le mode `original` dépend de l’ancienne archive temporaire GitHub. Les anciennes commandes de production V2 utilisent `render.py`. Le mode V3 est indépendant de la planification V2 et des secrets Coverr.

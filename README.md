# Les Marges de l’Histoire · V3, phase 1

Un manifeste JSON pilote un épisode. Le moteur produit le film, sa couverture Cinematic Edition V2, un aperçu de grille, une planche de contrôle, la description, les sources et les mesures. Le mode `episode` ne demande ni secret ni abonnement. Il ne publie rien.

[Spécification officielle](V3_SPEC.md) · [Audit du moteur](AUDIT-V3.md) · [Manifeste complet des 33 mineurs](episodes/chile-miners-2010.json) · [Modes V2 conservés](README-V2.md)

## Depuis Safari sur iPhone

1. Se connecter à [GitHub Actions](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/workflows/build.yml), ouvrir **Build TikTok videos**, puis **Run workflow**. Demander la version pour ordinateur si nécessaire.
2. Choisir impérativement la branche **v3-factory**. Si GitHub affiche les champs, choisir **episode**, laisser Coverr décoché et donner le nom du manifeste sans extension, par exemple `chile-miners-2010`. La voix A–E ne concerne que les auditions V2.
3. Si le formulaire de la branche par défaut n’affiche aucun champ ou si le nom reste vide, le mode V3 lit `episodes/current.json` lorsqu’il existe. En son absence, il rend le pilote chilien. Vérifier la branche et lancer.
4. Dans l’exécution terminée, toucher **episode-v3-…** pour télécharger le ZIP complet ou **controle-v3-…** pour les fichiers légers. Les deux expirent après 14 jours. Dans **Fichiers → Téléchargements**, toucher le ZIP, puis le MP4 et **Partager → Enregistrer la vidéo**.
5. Contrôler le son, la planche et la grille avant diffusion. Conserver les crédits et les mentions de licence, y compris pour la couverture. Le dépôt et ses journaux sont publics. Ne pas ajouter de médias privés, de clés ou d’archives sans droits.

## Préparer un autre épisode sans changer le code

Dupliquer le manifeste d’exemple dans `episodes/current.json` ou `episodes/<nom>.json` sur **v3-factory**. Conserver l’exemple pour les tests. Déposer les médias autorisés dans le dépôt et utiliser des chemins relatifs à sa racine. Un manifeste contient toutes les décisions de production. Il ne s’appuie ni sur le script Python du Chili ni sur le lot Mars.

- **Identité** — `version` vaut 3. Choisir un `id` court en minuscules sans espaces, un `title`, une `date` ISO et une `description`. L’identifiant détermine les noms en sortie.
- **Faits** — pour chaque affirmation importante, renseigner dans `facts` une formulation vérifiée, une URL et `verified: true` après lecture de la source. Une recherche d’image ne constitue pas une source factuelle.
- **Voix** — chaque objet de `paragraphs` contient le `text` prononcé en français, les nombres en lettres, éventuellement une `pause` finale en secondes de 0 à 1 et une graine `seed` reproductible. La vitesse globale `speed` va de 1,10 à 1,15. Viser initialement 185 à 210 mots. La durée et le débit mesurés décident de l’acceptation. Le moteur ne réécrit pas le texte et n’accélère aucun segment pour le faire tenir.
- **Typographie** — `display` permet de représenter plusieurs mots parlés par un seul groupe visuel. Par exemple `{"start":3,"count":3,"word":"2010,"}` affiche « 2010, » à la place de « deux mille dix, ». Utiliser ces remplacements dans l’ordre et sans chevauchement.
- **Visuels** — les clés de `assets` nomment des fichiers `image` ou `video` déjà sélectionnés. Fournir `file`, `sha256` obtenu avec `sha256sum chemin`, `credit`, `license`, `kind` et `rights_checked: true`. Une archive exige `provider`, `page` et `license_url`. Les valeurs admises figurent dans [le validateur](v3/manifest.py). Utiliser `reconstruction` pour une reconstitution IA, `illustration` pour une autre illustration et `diagram` pour les schémas de profondeur ou de puits. Le moteur affiche leur statut. Les vérifications automatiques portent sur les déclarations, les formats et les empreintes. L’examen des droits et des faits reste éditorial.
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

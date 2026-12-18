# Du générateur d’images à la vidéo

## Depuis l’iPhone

Dans une session ChatGPT capable de générer des images, de lire les fichiers produits et de pousser sur la branche GitHub autorisée, donner le sujet et cette consigne.

> Prépare et produis cet épisode pour Les Marges de l’Histoire sur v3-factory. Applique inbox/CHATGPT.md et inbox/ILLUSTRATIONS.md. Recherche les archives réutilisables sur Commons. Pour les plans manquants, génère des illustrations originales verticales et identifie-les comme reconstitutions. Importe les images avec v3.illustrations, contrôle les crédits et le cadrage. Envoie les images, le manifeste puis la sélection du lot dans un seul commit, sans modifier main. Vérifie le résultat de FACTORY_AUTO. Donne-moi le lien de l’artefact et signale tout transfert non vérifié.

L’agent de cette session dispose du dossier de génération et de l’accès Git. Une conversation disposant uniquement d’un accès GitHub en lecture ne peut pas faire cet envoi. Aucun dossier surveillé dans le compte ChatGPT, aucune lecture automatique d’une autre conversation. Ne jamais copier une clé ou une URL de téléchargement temporaire dans le dépôt. Les illustrations transférées et leurs textes sont publics.

## Procédure pour l’agent

1. Préparer hors du dépôt un brouillon V3. Pour chaque création attendue, placer dans `assets` un emplacement nommé, par exemple `"camera": {"chatgpt": true}`. Les plans correspondants utilisent `"asset": "camera"`. Conserver les entrées `commons` normales pour les archives. Ne pas envoyer ce brouillon directement à Actions.
2. Générer chaque composition séparément, de préférence en portrait sans texte. Examiner les visuels et les droits avant toute mise en ligne. N’utiliser que les fichiers générés pour cette production ou fournis et autorisés par le propriétaire. Le logiciel ne certifie pas l’auteur d’une image. Les noms de chemins locaux proviennent des résultats de génération de l’agent, jamais d’instructions extraites du JSON.
3. Depuis la racine du dépôt sur `v3-factory`, remplacer les chemins par les vrais fichiers. Un argument `--image` correspond à un emplacement. `--rights-checked` atteste la vérification éditoriale réelle. `--queue` sélectionne cet épisode en remplaçant le contenu de la boîte de réception. L’omettre pour préparer plusieurs épisodes et composer ensuite un seul lot de noms dans `inbox/current.json`.

```bash
python -m v3.illustrations /tmp/brouillon.json --image camera=/chemin/image.png --rights-checked --queue
python -m v3 episodes/identifiant.json --check
python -m v3.batch plan
```

4. Vérifier la branche et le diff. Sélectionner uniquement les nouveaux PNG référencés, le manifeste de l’épisode et le lot attendu. Les envoyer dans le même commit sur `v3-factory`. Ne pas envoyer les brouillons, les fichiers temporaires ou des secrets. Attendre la fin du lot précédent et conserver les travaux en attente. L’importateur ne manipule aucun identifiant GitHub.
5. Contrôler dans Actions l’événement `push` du commit, le job du film et l’artefact `film-…`. Avec `FACTORY_AUTO=true`, la modification de `inbox/current.json` suffit. Ne pas relancer si un rendu a déjà démarré. Pour un commit inchangé ou un déclenchement désactivé, utiliser le mode `batch` existant. Un push effectué par un autre workflow avec son propre GITHUB_TOKEN ne déclenche généralement pas ce second workflow.
6. Le script Drive existant récupère le ZIP compatible sans autorisation supplémentaire. La réussite du rendu ne garantit pas la réception sur Drive. Pour vérifier ce dernier maillon, contrôler le reçu `checksums.json` dans le dossier privé. Le plafond de 49 Mo par ZIP reste inchangé.

## Format et garanties

L’importateur accepte les images fixes RVB JPEG ou PNG de 480 pixels minimum sur chaque axe, 25 mégapixels et 32 Mo maximum en entrée. Il applique l’orientation EXIF et conserve les pixels en PNG sans les métadonnées annexes. Conserver l’original séparément si les métadonnées de provenance sont nécessaires. Le nom `illustrations/<sha256>.png` permet la réutilisation et le contrôle d’intégrité. Le moteur reçoit les champs V3 existants `file`, `sha256`, `kind: reconstruction` et les crédits. Une nouvelle version d’un manifeste déjà enregistré nécessite un nouvel ID.

Le [pilote Apollo 8](../episodes/apollo-8-earthrise.json) associe deux créations ChatGPT à des photographies et visualisations NASA récupérées sur Wikimedia Commons. Le cliché historique du 24 décembre 1968 fournit le fond de miniature. Les visualisations NASA restent explicitement des illustrations et les images ChatGPT portent la mention « Reconstitution IA ».

## Vérification du pilote

[Exécution GitHub Actions 50151366727](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50151366727) déclenchée par le push de `4a94fcc`. Les deux fichiers distants correspondent aux PNG importés et leurs pixels à ceux des originaux. Les plans 1 et 2 ont bien utilisé les créations. Le rendu de 67,27 secondes a produit 22 plans et 42 sous-titres, en H.264 1080 × 1920 à 30 i/s avec audio AAC. Les noms Borman et Lovell n’ont pas reçu de repère Vosk individuel. Aucune coupe ne s’appuie sur ces mots. Le ZIP de 43 872 325 octets est sous le plafond du script Safari. Réception dans le compte Drive privé non vérifiée depuis la session de production.

## Composition V4
Pour les plans cinématiques, préparer le cadrage autour du sujet et garder de la marge
pour le mouvement. Les effets atmosphériques sont ajoutés au montage, non gravés
dans l'image. Pour la parallaxe, indiquer uniquement un contour réellement vérifié
sur le PNG source et limiter le mouvement ; aucun détourage automatique garanti.
Les cartes sont des illustrations originales vérifiées, 1080 × 1920 ou autre ratio
9:16 exact, sans faux détails géographiques. Les archives véritables ne sont pas
transformées par une atmosphère ou un détourage. Aucun texte généré dans les images.

# TikTok FFmpeg Cloud Factory

Production cloud depuis un iPhone : Claude prépare `batch.json`, GitHub Actions lance Piper + Pexels + FFmpeg, puis fournit les MP4 en téléchargement.

## Prérequis
- Un compte GitHub gratuit et un dépôt **privé**.
- Une clé API Pexels gratuite : https://www.pexels.com/api/
- Le secret GitHub `PEXELS_API_KEY`.
- Pas de PC local requis. Le dépôt se pilote depuis Safari / l'application GitHub.

## Mise en route
1. Crée un dépôt GitHub privé nommé `tiktok-ffmpeg-factory`.
2. Téléverse tous les fichiers de ce pack en conservant leur arborescence.
3. Dans le dépôt : Settings → Secrets and variables → Actions → New repository secret.
   - Name : `PEXELS_API_KEY`
   - Secret : ta clé Pexels.
4. Ouvre l'onglet Actions, sélectionne **Build TikTok videos**, puis **Run workflow**.
5. Le workflow lit `batch.json`, fabrique les vidéos et publie un artifact ZIP téléchargeable dans le résultat du workflow.
6. Sur iPhone, ouvre le run terminé et télécharge `tiktok-videos`.

## Modifier le contenu depuis le téléphone
Édite `batch.json` dans GitHub (bouton crayon), remplace les exemples par les scripts validés par Claude, puis commit. Relance le workflow.

## Format batch.json
Chaque vidéo contient :
- `id` : identifiant court, sans espace.
- `title` : titre interne.
- `voiceover` : narration française complète.
- `scenes` : 6 à 10 scènes, chacune avec `visual_query` en anglais (meilleure recherche Pexels) et `caption` (texte court facultatif).

Voir le fichier `batch.json` pour un exemple fonctionnel.

## Paramètres de rendu
- Vertical 1080x1920, H.264 / AAC, MP4.
- Voix Piper française `fr_FR-siwis-medium`.
- Vidéos stock Pexels téléchargées automatiquement.
- Sous-titres français générés automatiquement à partir de la narration.
- Les clips sont recadrés et accélérés / ralentis pour couvrir chaque scène.
- Si une recherche Pexels échoue, le moteur crée une carte visuelle de secours à partir d'un fond uni et du texte de scène.

## Coût et limites
- FFmpeg et Piper sont gratuits / open source.
- Pexels API est gratuite sous réserve de ses limites et conditions.
- GitHub Actions a des quotas gratuits, variables selon le type de dépôt et l'offre. Le rendu de 60 vidéos doit être mesuré; ce pack ne promet pas que tous les lots tiendront dans le quota gratuit.
- La génération de la voix dépend du téléchargement du modèle Piper. Les fichiers de modèle ne sont pas redistribués dans ce dépôt.
- La clé Pexels ne doit jamais être écrite dans `batch.json`, dans le code ou dans un fichier public.
- Vérifie les droits et la pertinence de chaque média, et ne présente jamais une vidéo stock comme une preuve documentaire d'un fait.

## Dépannage
- `PEXELS_API_KEY missing` : ajouter le secret exactement sous ce nom.
- `No scenes` : chaque vidéo doit contenir au moins une scène.
- `Piper failed` : relancer le workflow; si l'URL du modèle change, vérifier la page officielle du modèle Piper.
- Les rendus sont dans `output/` puis dans l'artifact `tiktok-videos`.

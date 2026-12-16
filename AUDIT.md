# Audit technique · Les Marges de l’Histoire

## Point de départ

Révision auditée `9d6ec5db3051941ea6778512ec194176c2616f91`. Le [run 49786547961](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/49786547961) a terminé en succès. Son ZIP 16993517007 contient seulement `demo-01.mp4`, 735 125 octets, **28,328 secondes**. Les six échantillons pris à cinq secondes d’intervalle montrent un fond bleu uni, une ligne de légende de scène et une seconde composition de sous-titres, parfois superposées.

| Élément V1 | Constat et conséquence |
| --- | --- |
| `.github/workflows/build.yml` | Le téléchargement de Siwis imposait cette voix. Le workflow exécutait Coverr et n’exportait que les MP4. Ni contrôle de durée, ni planche, ni manifeste conservé. |
| `render.py` | Le filtre vertical et les expressions très spécifiques restreignaient les résultats. Les téléchargements rejetés étaient ignorés. Une carte générée par `drawtext` remplaçait chaque séquence absente puis le filtre SRT ajoutait la narration par-dessus. L’absence de clé aurait interrompu le rendu. Le succès observé ne permet pas de trancher entre zéro résultat, format de réponse, absence d’URL ou échec de téléchargement. |
| Montage | La durée des scènes suivait la longueur des légendes. Les sous-titres suivaient le nombre de mots. Aucun des deux ne suivait la voix. Crop fixe, boucle et concaténation simple. |
| `batch.json` | Exemple fictif court, six scènes, sans date ni sources. Il ne pouvait pas servir de pilote historique de 60 à 90 s. |
| `requirements.txt` | Versions flottantes, aucune vérification du modèle ni des alignements. |
| `README.md`, `README.md.`, `PROMPT_CLAUDE.txt` | Deux notices dont une presque vide. Pexels indiqué alors que le code appelait Coverr. L’instruction de rédiger des légendes indépendantes entretenait la confusion à l’écran. |

## Décision de montage

- **FFmpeg et ffprobe** encodent, mixent, normalisent et mesurent le résultat. Un seul encodage vidéo évite les générations successives de H.264. Python pilote le calendrier et les sources. OpenCV décode les extraits, détecte les zones détaillées et réalise les mouvements subpixel. Pillow prépare les calques typographiques, réutilisés pendant chaque groupe parlé. Les fondus ont lieu entre visuels de même statut, avant l’incrustation. Les changements de statut sont francs.
- **[Remotion](https://www.remotion.dev/license)** offre une excellente composition React et des animations complexes. Sa licence est gratuite sous conditions, notamment pour les particuliers et structures de trois personnes au plus. Chromium et Node ajoutent une seconde chaîne de dépendances. Les besoins actuels sont couverts sans navigateur.
- **MoviePy** simplifierait le prototypage, mais le contrôle de chaque image et des échantillons audio resterait à écrire. **Blender** est adapté à de la reconstitution 3D, coûteuse sur CPU. Comparaison d’architecture, aucun benchmark comparatif de ces alternatives.
- L’analyse de détail ne reconnaît ni une personne ni la véracité d’une archive. Pour un plan critique, la démo fixe l’identifiant, le point de départ, le centre et le zoom. Le masquage des bords et les zones sûres restent à vérifier à chaque nouveau sujet.

## Voix et musique

Les modèles français Tom medium et UPMC medium ont été téléchargés et utilisés pour synthétiser la même phrase. UPMC déclare Jessica 0 et **Pierre 1**. Le contrôle porte sur l’identifiant, les empreintes des fichiers, le taux de 22 050 Hz et les alignements réels. La durée des phonèmes est fournie par Piper avec l’extension ONNX. Les pauses sont ajoutées en échantillons, avec 735 échantillons par image à 30 i/s. Les accents graphiques ne sont pas un karaoké mot à mot.

La [fiche UPMC](https://huggingface.co/rhasspy/piper-voices/blob/main/fr/fr_FR/upmc/medium/MODEL_CARD) cite les données [UPMC Pierre](https://github.com/marytts/upmc-pierre-data) sous [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Le moteur [Piper](https://github.com/OHF-Voice/piper1-gpl) est sous GPL. Les poids sont téléchargés au lancement et exclus du dépôt. Le TXT conserve le crédit. Distinguer les droits du logiciel, du jeu de données et de la sortie synthétisée. Vérifier les conditions applicables avant un usage commercial ou une redistribution. L’ambiance est créée localement par synthèse additive, sans boucle musicale tierce ni bande-son des films NASA.

## Coverr et droits des médias

La référence pertinente est [la documentation actuelle](https://api.coverr.co/docs/), plus complète que le schéma historique renvoyé à la racine de l’API.

- [Authentification](https://api.coverr.co/docs/auth/) par en-tête `x-api-key` recommandé, ou Bearer, ou paramètre `api_key`. Le moteur n’utilise que l’en-tête, sur api.coverr.co, sans redirection de la clé. Test sans clé sur /videos, HTTP 401. Le [test authentifié dans GitHub Actions](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/49839364470) a réussi avec la requête « ocean », le téléchargement d’un MP4 et le décodage de 90 images. Le secret reste dans le runner GitHub.
- [Recherche](https://api.coverr.co/docs/videos/) via GET /videos avec query, page_size, urls=true et filter=is_premium:false,is_ai_generated:false. Le champ hits fournit les liens mp4_download. Les vidéos verticales sont prioritaires. Les URL signées restent hors des journaux et du manifeste. La recherche sémantique est en bêta et n’est pas requise.
- [Quotas](https://api.coverr.co/docs/start/) de 50 requêtes/h en Demo, 2 000/h en Production avec Pro ou Ultimate. Le [site développeurs](https://coverr.co/developers) mentionne aussi des quotas de téléchargement, sans plafond gratuit chiffré vérifié ici. La limite interne est de 40 recherches par processus, hors reprises réseau, téléchargements et autres utilisateurs de la clé. Une réponse 401, 403 ou 429 coupe Coverr pour le reste du lot. Deux films de 25 plans pourraient déjà saturer le quota sans autres sources. Aucun achat ni passage à une formule supérieure.
- [Licence Coverr](https://coverr.co/license) et [Videos by Coverr](https://coverr.co/?utm_source=tiktok_ffmpeg_factory&utm_medium=referral&utm_campaign=api). Pour le palier gratuit, garder le lien applicatif et « Videos by Coverr (coverr.co) » dans la description de la publication. Ne pas redistribuer les originaux, utiliser des contenus sponsorisés ou entraîner une IA avec ces médias.
- [Wikimedia Commons](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) est interrogé par mot-clé. Le filtre accepte le domaine public déclaré, CC0 et certaines CC BY avec auteur et URL de licence. Il exclut NC, ND et BY-SA. Les métadonnées peuvent être erronées, vérifier la fiche originale et les droits locaux avant publication. Le fichier TXT mentionne recadrage et animation. Les recherches effectuées ont donné une image pour « Eiffel Tower » et aucun fichier accepté pour « Berlin ». Les surcharges de recherche sont possibles.
- [NASA](https://www.nasa.gov/nasa-brand-center/images-and-media/) et [JPL](https://www.jpl.nasa.gov/jpl-image-use-policy/) permettent l’usage éditorial avec restrictions et crédit. Ne revendiquer ni parrainage, ni droit sur les logos ou la personnalité des personnes filmées. Écarter les éléments tiers sans autorisation. La démo utilise exclusivement les images sélectionnées de la mission pour le récit documentaire. Le [dossier JPL](https://www.jpl.nasa.gov/news/press_kits/mars_2020/landing/mission/) documente le délai radio de 11 min 22 s, les sept minutes de descente, la navigation et la grue. Les deux autres textes de référence et les fiches de chaque extrait sont dans le manifeste. La recherche en direct de vidéos « perseverance » a aussi été testée séparément sur le catalogue NASA.

## Coût pour 60 films

Mesure sur machine Cloud Linux limitée à deux cœurs et 8 Gio. Le pilote de 73 s a nécessité environ 105 s de calcul avec médias en cache, contrôles compris. Les trois vidéos sources pèsent environ 294 Mo, plus quatre images et environ 77 Mo pour le modèle. Le lot conserve les sources en cache sur le runner jusqu’à sa destruction. Les flux vidéo intermédiaires passent en mémoire. Pour des sujets utilisant 25 fichiers différents, le volume de téléchargement peut être beaucoup plus important. Garder les lots courts.

| Poste | Projection mensuelle |
| --- | --- |
| Calcul | Environ 105 minutes de rendu pur pour 60 pilotes similaires. En réservant 5 à 12 minutes par jour pour deux films avec installation, réseaux et export, prévoir 150 à 360 minutes Linux. Voir la mesure sur runner ci-dessous. |
| Sorties | Environ 40 Mo par épisode, soit 2,4 Go de téléchargements sur le mois. Deux jours de rétention donnent environ 160 Mo simultanés en régime normal. Les nouvelles tentatives, PR et autres dépôts s’ajoutent. |
| Cache GitHub | Modèle et dépendances pip uniquement, largement sous 10 Go pour une version. Les médias, la voix personnelle et les sorties ne sont pas placés dans le cache Actions. |
| Facture visée | 0 € supplémentaire pour ce dépôt public, runners Linux standard et sources gratuites. Le forfait Internet du téléphone et une éventuelle offre ChatGPT existante sont hors calcul. |

[Facturation GitHub](https://docs.github.com/en/billing/concepts/product-billing/github-actions) et [limites Actions](https://docs.github.com/en/actions/reference/limits) consultées. Les runners standard sont gratuits pour les dépôts publics. L’offre Free indique 500 Mo de stockage d’artefacts partagé avec Packages et 10 Go de cache par dépôt. À titre indicatif, sur dépôt privé, le crédit affiché de 12 USD correspond à environ 2 000 minutes au tarif Linux de base de 0,006 USD/min. La consommation réelle du compte et les budgets ne sont pas connus. Conserver un plafond de dépense nul et surveiller **Billing and licensing**. Aucune garantie de coût si d’autres usages consomment les quotas.

## Limites de validation

La planche, les différences de pixels entre le premier et le troisième quart de chaque plan, le contrôle d’une zone jaune dans chaque sous-titre et le décodage complet servent à repérer des défauts. La vérification du texte porte sur la séquence générée et son affichage, sans OCR exhaustif des archives. Le décalage des groupes est mesuré par rapport aux repères du synthétiseur, sans prétention de précision perceptive équivalente. Un contrôle humain du français, des visages, des crédits, des droits et du sens historique reste nécessaire avant diffusion. Aucun envoi sur TikTok n’est effectué.

## Mesures de recette

- [Exécution PR 49839287146](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/49839287146) sur Ubuntu 24.04, environ 128 s pour le job dont 65 s pour la démo, installation et récupération des médias sans action de l’opérateur. ZIP de 40 425 691 octets. L’extrapolation de deux films similaires avec une seule installation donne environ 3 min 15 s par jour. Le budget de 5 à 12 minutes par jour conserve une marge pour le réseau et les reprises.
- MP4 GitHub de 73,767 s, 2 213 images, 39 576 780 octets, −16,44 LUFS, crête vraie −1,70 dBTP. 25 plans, 17 d’archives et 8 d’illustration, dont 21 extraits vidéo et 4 images fixes animées. 45 groupes de texte vérifiés. Écart maximal de 65 ms avec les repères Piper, amorce intentionnelle incluse.
- Sur le Cloud de développement, essai de calendrier à deux entrées sur une version de travail du même sujet. Première variante avec Piper et musique, seconde sans musique avec 25 fichiers M4A issus de la parole synthétique. Deux sorties contrôlées de 73,07 et 73,33 s. Une seconde invocation avec `--resume` les a reconnues sans les réencoder. Il ne s’agit pas de deux épisodes éditoriaux ni d’un test de charge sur un mois.
- La relecture des 25 captures a servi à corriger le cadrage du parachute et des vues multicanaux. Une transcription automatique indépendante du MP4 Cloud retrouve la date et les durées, mais confond notamment « thermique » et « termite » vers 29 s. Revoir la prononciation à l’écoute. Aucun test de publication réelle ou de lecture sur un iPhone physique.

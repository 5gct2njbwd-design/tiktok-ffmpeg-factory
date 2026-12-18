# Préparer un lot dans ChatGPT

Dans une conversation ChatGPT avec accès aux sources, joindre ce fichier, [le schéma](schema.json) et [l’exemple complet](../episodes/chile-miners-2010.json). Préciser les sujets, textes imposés et dates. Copier la consigne ci-dessous. La préparation ne nécessite aucun secret ni développement par épisode ; la production appelle Charon via le secret GitHub déjà configuré.

> Prépare pour Les Marges de l’Histoire un fichier UTF-8 nommé current.json. Respecte le schéma fourni. Le seul champ racine est episodes, une liste de manifestes complets. Produis du JSON sans commentaires, commandes ni balises Markdown. Ne modifie pas le dépôt. Réutilise les règles de l’exemple, jamais ses références ou crédits pour un autre sujet. Ne livre pas de lot prêt à lancer si une preuve manque. Liste alors les points précis qui restent à vérifier.
>
> Attribue à chaque épisode un id unique en minuscules ASCII de 1 à 64 caractères, sans espaces. N’emploie que des chiffres, des lettres, le tiret et le soulignement, en commençant par une lettre ou un chiffre. Fournis version 3, title, date ISO, description, cover_title, cover_bridge facultatif, cover_impact, cover_footer avec la date et cover_shot. Choisis pour la couverture une archive autorisée avec un sujet dans la moitié haute. Ne mets pas de description sur l’image. Pour facts, ouvre les sources documentaires et recoupe les affirmations. Renseigne claim, url et verified pour chacune. N’invente aucun fait, média, droit, auteur, identifiant ou condensat.
>
> Écris une narration française immersive, sans préambule, avec enjeux, révélations vérifiées et dénouement. Si je fournis le texte, conserve-le. Regroupe les phrases en paragraphes cohérents dans paragraphs. Le moteur lit directement text. Écris les dates et nombres en lettres pour la voix, avec display pour leur seule typographie. Vise environ 185 à 210 mots et 61 à 75 secondes. Utilise speed 1.11, une pause de 0,07 à 0,20 seconde après chaque paragraphe et quelques pauses dramatiques courtes. Aucune adaptation de vitesse par plan.
>
> Pour chaque nouvel épisode, ajoute editorial. Identifie le sujet dans topic et la construction du récit dans structure avec des noms stables et comparables. Dans hook, indique le lien entre le premier visuel et les premiers mots. Dans experiment, note la seule variable éditoriale testée, si applicable. Ne mets aucune statistique privée dans le dépôt. Dans beats, donne les indices croissants des plans correspondant aux véritables relances du récit (nouvel enjeu, preuve ou renversement vérifié). Le premier plan a l’indice 0 et ne compte pas comme relance.
>
> Dès la première image, montre le sujet en gros plan, une action ou une preuve lisible et fais entendre l’enjeu immédiatement. Aucun logo seul, écran noir, fondu intégré à la source ou silence ajouté. Vise un premier plan de 2 à 2,5 s (maximum 3 s), une première relance avant 7,6 s puis une toutes les 6 à 10 s (maximum 12 s jusqu’à la fin). Renouvelle le visuel au moment de la révélation. Préserve les faits et le texte imposé. Signale les contraintes incompatibles. Les temps sont mesurés après synthèse.
>
> Renseigne assets avec les seules images et vidéos dont tu as ouvert la fiche de droits et vérifié la pertinence. Privilégie Wikimedia Commons et le champ commons selon l’exemple ci-dessous. Renseigne la licence exacte et l’auteur, sans traduction du crédit. Refuse les restrictions NC, ND ou toute licence absente de la liste. Une reconstitution porte kind reconstruction. Un visuel contextuel non contemporain porte kind illustration. Réserve archive aux véritables documents de l’événement. Les déclarations rights_checked et verified ne passent à true qu’après vérification réelle. Ne demande jamais de secret.
>
> Choisis 20 à 26 plans distincts d’environ 2 à 4 secondes. Chaque shot référence une clé asset et un mot accent. Tous les indices démarrent à zéro. start = [indice du paragraphe, indice du mot dans ce paragraphe avant display]. Le premier start vaut [0,0]. Les suivants sont strictement croissants. Chaque plan se termine au début du suivant. Évite de couper sur une ponctuation, un mot fusionné ou un nom propre difficile à reconnaître. Ne génère pas une seconde couche de sous-titres. Laisse split absent si tu n’as pas de coupure sûre. Vérifie que le JSON est complet et que les indices sont valides.

## Narrateur officiel : Charon

La production GitHub utilise une prise continue Gemini 3.8 Flash TTS Charon. Écrire 185–205 mots (maximum 1600 caractères), avec ponctuation naturelle ; les paramètres speed/pause/seed sont conservés pour le secours Supertonic mais ne modifient pas Charon. Viser 61–75 s à 170–185 mots/min, sans accélération locale. Les plans restent ordonnés et ancrés aux mots réellement reconnus ; le moteur peut décaler légèrement les raccords sur des voisins mesurés si nécessaire, sans changer l'ordre des illustrations ni les paroles. Indiquer que la voix est une synthèse IA dans la description ou au moment de publier.

## Illustrations originales

Quand la production avec génération et envoi GitHub est explicitement demandée dans une session habilitée, suivre [la procédure illustrée par Apollo 8](ILLUSTRATIONS.md). La consigne de préparation seule ci-dessus reste valable dans une conversation sans accès en écriture. Les emplacements temporaires ChatGPT doivent être remplacés par l’importateur avant validation du schéma final.

## Média distant sans dépôt manuel

Cet objet est un exemple réel de fiche d’archive, réutilisable uniquement pour le sujet correspondant. Il peut remplacer une entrée locale dans assets. Le nom Commons est décodé, sans préfixe File. La fiche de licence garde son URL.

```json
{
  "commons": "Mina_San_José_-_Mass_at_Campamento_Esperanza_-_Gobierno_de_Chile.jpg",
  "kind": "archive",
  "media": "image",
  "provider": "Gobierno de Chile",
  "credit": "Gobierno de Chile",
  "page": "https://commons.wikimedia.org/wiki/File:Mina_San_Jos%C3%A9_-_Mass_at_Campamento_Esperanza_-_Gobierno_de_Chile.jpg",
  "license": "CC BY 2.0",
  "license_url": "https://creativecommons.org/licenses/by/2.0/",
  "rights_checked": true
}
```

- **commons** — Le moteur demande à Wikimedia le fichier courant, la licence, les restrictions, la page, l’auteur CC BY et l’empreinte SHA-1. Si la fiche Artist comporte des précisions, reprendre son texte intégral sans balises dans credit. Ajouter sha256 si la version doit impérativement rester figée. L’autorisation de publier et le droit à l’image restent à vérifier par l’éditeur.
- **source_url** — Autre possibilité, une URL directe HTTPS définitive vers upload.wikimedia.org ou thumb.wikimedia.org sous /wikipedia/commons/, ou images-assets.nasa.gov sous /image/ ou /video/. Le SHA-256 du fichier exact est obligatoire. Sur ordinateur, utiliser `sha256sum photo.jpg` ou `shasum -a 256 photo.jpg`. Ne pas déduire une licence d’un nom de domaine. Les liens signés, paramètres de requête et redirections sont refusés.
- **file** — Chemin relatif au dépôt si le fichier y est déjà présent, avec son SHA-256. Les trois modes sont exclusifs. Les schémas générés par le moteur ne nécessitent pas de fichier.
- **Formats distants** — JPEG ou PNG jusqu’à 32 Mo, MP4, MOV, WebM ou Ogg jusqu’à 350 Mo. Le contrôle existant vérifie aussi les dimensions et le conteneur. Un échec arrête l’épisode concerné, sans image de substitution. Le cache ne dispense pas de vérifier les empreintes.

Pour un lot de manifestes déjà stockés, [example.json](example.json) montre la forme abrégée avec les noms de fichiers sans extension. Les deux formes peuvent être mélangées. Le texte du lot et les résultats GitHub sont publics.

## Cinematic V4 — contrats éditoriaux à appliquer dès l'épisode 006

Les nouveaux épisodes utilisent `version: 4`, `format: "long"` par défaut, et une direction de réalisation par plan. La branche reste v3-factory. Ne pas modifier main. Les anciens manifestes version 3 restent utilisables. Le mode expérimental `format: "short"` vise 35–45 s, environ 103–130 mots et 12–16 plans, sans changer le format long 61–75 s / 20–26 plans. Dans les deux cas, cible 170–185 mots/min, sans accélération ni changement de hauteur. Tolérance naturelle du format court uniquement : 165–195 mots/min, toujours 35–45 s. Une prise synchronisée et validée est mise en cache par texte, modèle, voix et style pour éviter de répéter la synthèse si le montage échoue. Ne pas interpréter le format court comme une règle de l'algorithme ou un format de monétisation.

- Raconter une histoire vraie comme un proche qui captive son auditeur : phrases liées, vocabulaire précis, respiration naturelle, pauses rares mais expressives. Le script porte le suspense, pas une accumulation de phrases-chocs. Une révélation doit être préparée puis résolue, jamais interrompue arbitrairement. Pas de dialogue inventé ni de pensées attribuées sans témoignage.
- Dès la première image, action, visage ou preuve lisible et voix immédiatement. Préserver la continuité de la voix Charon en une prise. Les nouvelles consignes de prosodie ne sont pas un effet de vitesse.
- Privilégier des compositions réalistes, lisibles sur téléphone, plus lumineuses ; prendre des plans rapprochés quand l'émotion l'exige. Les archives restent fidèles et identifiées. Chaque reconstitution est signalée.
- Chaque shot V4 possède `direction` : `reason` explique son utilité éditoriale ; `camera` vaut push, pull, pan_left, pan_right, rise, drift ou parallax. `strength` de 0,15 à 0,65 ; `atmosphere` none/rain/dust/bubbles/light ; `transition` cut/dissolve (premier plan cut) ; `sound` none/wind/water/impact/reveal/silence. Ne mettre un effet que s'il sert l'histoire. Silence baisse uniquement la musique, sans supprimer la narration.
- Parallaxe : choisir une reconstitution originale non recadrée et tracer explicitement le contour du sujet en coordonnées normalisées (3–32 sommets) dans `foreground`. Vérifier les contours et le rendu ; ne pas inventer une segmentation. Les archives n'utilisent ni parallaxe ni atmosphère ajoutée. Les routes sont réservées à une carte originale 9:16 exacte (kind illustration), caméra drift sans atmosphère ni recadrage, points normalisés `route` vérifiés dans la zone sûre x 0,08–0,84 / y 0,20–0,57. Contrôler le trajet historiquement, ne pas fabriquer de carte pseudo-documentaire.
- Privilégier les coupes sur unités de sens. Sous-titres uniques, lisibles blanc/jaune, sans dédoublement. Conserver miniature Cinematic Edition V2. Ne pas modifier la ligne visuelle de couverture.
- Rendu 1080 × 1920, 30 fps, limite vidéo V4 4,4 Mbit/s et tampon 2 Mbit ; le lot refuse un paquet hors budget Drive de 49 Mo. Une livraison Drive non vérifiée doit rester signalée. Ne jamais republier automatiquement ni engager de frais supplémentaires.
- Préparer le manifeste et les médias avec ILLUSTRATIONS.md, tester la validité, puis lancer un nouveau lot seulement lorsque l'épisode est demandé. Vérifier la rétention à 1 s, 3 s, le temps moyen et les vues après publication. Cibles expérimentales : 80 % à 1 s, 65 % à 3 s, 30 % moyen. Ce ne sont ni des seuils officiels ni des garanties.

### Retour utilisateur — épisode 006
- Bannir les mots difficiles à articuler quand un synonyme simple suffit ; remplacer « se déchiquette » par « se détruit ».
- Musique documentaire originale clairement audible dès le premier plan, sans masquer Charon : mix V4 à environ 10 LU sous la voix. Privilégier la musique et éviter les bruitages mécaniques synthétiques peu crédibles.

# Statistiques TikTok et Road to 10K

Le journal est indépendant du script de transfert Drive. Il conserve les relevés dans les propriétés privées de l’utilisateur du nouveau projet Apps Script. Il ne demande ni accès Drive, ni jeton GitHub, ni abonnement. Aucune publication ou collecte automatique. Le dépôt est public, les relevés doivent rester dans le journal privé.

## Une seule configuration dans Safari

1. Dans Safari sur iPhone, demander **Version pour ordinateur** si nécessaire. Créer un **nouveau** [projet Apps Script](https://script.google.com/create) personnel et le nommer « Suivi LMDH ». Ne pas ouvrir le projet utilisé pour Drive et ne pas partager le nouveau projet.
2. Remplacer le contenu de Code.gs par [le code du tableau de bord](https://raw.githubusercontent.com/5gct2njbwd-design/tiktok-ffmpeg-factory/v3-factory/suivi/Code.gs) et enregistrer. Aucun manifeste supplémentaire.
3. Choisir **Déployer → Tester les déploiements → Application Web**. Copier l’URL de test finissant par `/dev`. Seuls les éditeurs peuvent l’utiliser. Conserver un unique éditeur, toi. Si ton interface exige un déploiement, sélectionner **Nouveau déploiement → Application Web → Exécuter en tant que moi → Accès uniquement moi**. Ne jamais donner l’accès à tous. Ouvrir le lien avec le même compte Google et l’ajouter aux favoris de Safari.
4. Dans **Ajouter un relevé du compte**, noter le nombre total d’abonnés affiché et la date réelle. Recommencer au fil du temps. Le tableau indique la progression vers 10 000, le nombre restant et la variation nette. Un compte sans relevé reste vide.

## Pour chaque vidéo

- Créer trois rappels iPhone à partir de la publication, à 24 heures, 72 heures et 10 jours. Saisir les compteurs cumulés de chaque échéance, sans additionner les relevés. Si une échéance est manquée, ne pas déduire le passé du compteur actuel. L’échéance est déclarative. Pour une observation non datée, choisir **inconnu** et laisser la date vide.
- Dans **Ajouter un relevé vidéo**, sélectionner éventuellement le rapport `-qa.json` depuis Fichiers. Le navigateur lit localement l’ID, la durée et les champs éditoriaux. Aucun MP4 ou rapport complet ne part vers le journal. Utiliser un ID unique par vidéo publiée. Pour une republication distincte, changer l’ID du relevé. Conserver la même orthographe des sujets et structures.
- Sélectionner le trafic réellement mesuré. Les résultats d’une promotion et les résultats organiques sont séparés. Utiliser **mixte** pour un total non ventilé comprenant les deux et **inconnu** quand la provenance manque. Ne jamais convertir un total mixte en trafic organique.
- Renseigner seulement les valeurs disponibles. Un champ vide devient `null`, un zéro reste une mesure. Seuls les abonnements attribués à la vidéo entrent dans sa conversion. Ne pas utiliser la hausse globale du compte. Les observations et le nom de l’expérience sont conservés avec le relevé.
- Dans **Comparaison**, sélectionner la vidéo et le trafic. Les relevés sans échéance restent visibles sous le tableau. Dans **Classements**, choisir l’indicateur et l’échéance. Le filtre de trafic de la comparaison reste actif. Les classements donnent la moyenne simple des taux disponibles par sujet, structure ou expérience et le nombre de vidéos comparables. Le trafic inconnu et les dates indéterminées ne sont pas classés. Une corrélation sur quelques épisodes ne prouve pas l’effet d’un choix de montage.

## Calculs

| Mesure | Calcul en pourcentage |
|---|---|
| Rétention moyenne | Valeur TikTok si fournie, sinon 100 × visionnage moyen / durée. Les relectures peuvent porter le résultat au-delà de 100 %. |
| Engagement | 100 × (J’aime + commentaires + partages + favoris) / vues |
| Partage | 100 × partages / vues |
| Conversion | 100 × abonnements attribués / vues |

Un dénominateur nul ou une donnée requise absente rend le calcul indisponible. Le décrochage est le repère en secondes lu sur la courbe. Il ne peut pas être reconstitué à partir du visionnage moyen.

## Import et sauvegarde

Dans **Importer ou sauvegarder**, coller une liste JSON. Pour chaque objet vidéo, utiliser `id`, `window` (24h, 72h, 10j, inconnu), `traffic` (organique, payant, mixte, inconnu), `at` facultatif au format ISO avec fuseau, puis les champs disponibles. Les compteurs sont `views`, `likes`, `comments`, `shares`, `saves`, `follows`. Les secondes sont `duration`, `watch`, `drop`. `retention` s’exprime en points de pourcentage. Les textes facultatifs sont `topic`, `structure`, `hook`, `experiment`, `notes`. Pour le compte, fournir `type` égal à `compte`, `at` et `followers`.

La clé de contrôle est la combinaison vidéo, trafic et échéance. Pour une échéance inconnue, la date distingue aussi les observations. Les doublons identiques sont ignorés et un conflit bloque tout l’import avant écriture. Vérifier les chiffres avant validation. Utiliser **Afficher le JSON à copier** régulièrement et conserver le texte dans un fichier personnel. Pour corriger une erreur sans perdre l’original, modifier une copie du JSON puis l’importer dans un nouveau projet de suivi privé. Les propriétés Google sont limitées à 500 Ko par espace. Importer au maximum 500 relevés à la fois.

## Metricool

La [grille officielle](https://metricool.com/pricing/) place l’API dans l’offre Advanced. Aucune connexion active, aucune clé requise. L’adaptateur accepte un rapport préalablement converti en JSON. Pour ne pas supposer de noms de colonnes, utiliser un objet avec `format` égal à `metricool`, `records` contenant les lignes du rapport et `columns` associant chaque champ du journal au véritable en-tête correspondant. Associer au minimum `id`, `window`, `traffic` et une mesure exploitable. Rapprocher les publications des bons ID, normaliser les échéances et trafics dans les lignes, passer les durées en secondes. Les champs manquants restent inconnus. Le journal n’importe pas directement les PDF ni les CSV bruts.

Avant toute connexion future, vérifier le droit d’accès sans frais, la prise en charge du compte TikTok, les identifiants de publication, la granularité temporelle, la ventilation des promotions et chaque métrique réellement fournie. Comparer un relevé à TikTok Studio. Aucun accès en écriture ou publication automatique.

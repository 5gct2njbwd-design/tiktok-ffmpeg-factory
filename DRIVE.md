# Connecter son Drive privé

L’export est facultatif et désactivé par défaut. Les rendus GitHub et leurs archives fonctionnent sans compte Google. N’envoyer aucune clé dans ChatGPT et ne rien déposer dans le dépôt. Les archives GitHub du dépôt public restent accessibles indépendamment de la confidentialité du Drive.

## Configuration unique sur un ordinateur de confiance

1. Dans [Google Cloud Console](https://console.cloud.google.com/), créer un projet dédié, sans activer de facturation. Dans **API et services → Bibliothèque**, activer **Google Drive API**. Aucun compte de service n’est nécessaire.
2. Dans **Google Auth Platform**, configurer le nom et les adresses de contact. Pour un compte Gmail, choisir **Audience → External** et ajouter son propre compte aux utilisateurs de test. Dans **Data Access**, ne demander que `https://www.googleapis.com/auth/drive.file`. Cette autorisation concerne les éléments créés ou ouverts avec l’application. L’outil crée son propre dossier, il n’a pas besoin d’accéder à tout le Drive.
3. Dans **Clients → Create client → Desktop app**, créer un client et télécharger le JSON **hors du dépôt**. En mode test externe, le jeton de renouvellement expire généralement après sept jours. Pour un usage récurrent, passer l’application en production selon les règles de Google et renouveler le consentement avec le même client. Garder le même projet pour retrouver le dossier.
4. Dans [Settings → Environments](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/settings/environments), créer l’environnement GitHub nommé exactement `drive`. Dans **Deployment branches and tags**, choisir **Selected branches and tags**, puis ajouter la branche `v3-factory` uniquement. Limiter les personnes autorisées à modifier cette branche. Si plusieurs personnes peuvent modifier le code, imposer un reviewer de confiance et contrôler la révision avant d’approuver chaque export. Ne pas placer le jeton dans un secret général du dépôt.
5. Avec Python 3.12, Git et [GitHub CLI](https://cli.github.com/) installés, se connecter avec le compte administrateur du dépôt. Dans un terminal avec environnement virtuel actif, exécuter les commandes suivantes. Si la branche est déjà extraite et à jour, se placer à sa racine et omettre le clonage.

```bash
gh auth login --hostname github.com --web
gh repo clone 5gct2njbwd-design/tiktok-ffmpeg-factory -- --branch v3-factory --single-branch
cd tiktok-ffmpeg-factory
python -m pip install requests
python -m v3.connect "/chemin/vers/client_secret_….json"
```

6. Accepter le consentement Google dans le navigateur local dans les cinq minutes. Le retour OAuth utilise 127.0.0.1, un état aléatoire et PKCE. L’assistant crée ou retrouve **Les Marges de l’Histoire — V3** dans Mon Drive, vérifie que seul le propriétaire y accède et transmet les paramètres OAuth et l’identifiant du dossier à GitHub via l’entrée standard de `gh secret set`. Vérifier la présence du nom **FACTORY_DRIVE_OAUTH** dans les secrets de l’environnement `drive`. Le terminal ne doit pas afficher le contenu.
7. Dans [Settings → Secrets and variables → Actions → Variables](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/settings/variables/actions), ajouter une **variable de dépôt** `FACTORY_DRIVE` de valeur `true`. L’option `FACTORY_AUTO` pour déclencher un lot sur modification du JSON est indépendante.

## Vérifier et reprendre

Lancer **batch** sur **v3-factory** avec `video_id=chile-miners-2010`, ou un premier lot depuis l’iPhone. Contrôler le succès du job **drive**, ouvrir le MP4 dans l’application Drive et vérifier la présence de `checksums.json` à la racine du dossier de l’épisode. Ce reçu arrive en dernier, après vérification sur Google de la taille, du SHA-256 et de la confidentialité de chaque fichier. Ne pas partager le dossier ni ses sous-dossiers. Les modes historiques, le mode individuel `episode` et les mesures `benchmark` n’exportent rien.

En cas d’erreur réseau ou de révocation, conserver les ZIP GitHub, reconnecter si nécessaire puis relancer le job **drive** de la même exécution avant expiration des films. Les fichiers identiques sont vérifiés et ignorés. Les conflits, dossiers partagés et versions différentes sont refusés. Aucun écrasement ni nettoyage automatique. Contrôler l’espace disponible sur le compte Google. Pour arrêter, mettre `FACTORY_DRIVE` à `false`, supprimer le secret d’environnement et révoquer l’accès de l’application dans le compte Google.

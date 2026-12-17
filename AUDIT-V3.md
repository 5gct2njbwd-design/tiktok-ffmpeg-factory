# Audit V3 · phase 1

## Révisions examinées avant modification

La branche `v3-factory` au commit `a6178cc` reprenait `9d6ec5d` et ajoutait la spécification. Son workflow manuel téléchargeait Piper Siwis et exécutait `render.py --input batch.json`. Le moteur répartissait les sous-titres sur la durée, proposait une carte de secours et ne déposait que des MP4. La découverte des tests ne trouvait aucun test sur cette branche. Les fichiers d’origine sont conservés dans `legacy/`.

Le [rendu Chili réussi](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/49911654290) identifie la base opérationnelle par le commit `7ce7afcc37701b35df0a7ba6e0218c6d831d74ce`. Il n’existait pas de branche nommée V2.2. L’analyse du workflow confirme deux chemins distincts.

| Chemin V2.2 | Observation | Décision V3 |
|---|---|---|
| `render.py` | Lot, archives NASA, Commons et Coverr, voix personnelles, Piper et M5. Correction de tempo possible. | Compatibilité conservée dans le mode production V2. |
| `chile/episode.py` | M5 naturel par paragraphe, repères Vosk, positions des plans et graphisme codés pour cet épisode. | Le mode épisode lit un manifeste, sans identifiant de sujet dans le moteur ni correction de tempo. |
| `montage.py`, `quality.py` | H.264 CRF 18, Lanczos, sous-titres en une couche, contrôle des images, du son et des crédits dans le parcours Chili. Les durées V2 allaient de 60 à 90 s, avec une borne de 65 à 80 s pour le Chili. | Réutilisation du compositeur et des contrôles. La phase 1 impose en plus 61 à 75 s, 170 à 185 mots/min, contrôle des coupes et du recadrage. |

Les 22 tests antérieurs ont réussi avant la généralisation. Les 22 visuels préparés par le manifeste ont la même empreinte SHA-256 que les visuels de l’artefact V2.2. Les fonctions de dessin et la musique sont partagées dans `graphics.py`. Le parcours V2 conserve ses paramètres et sa commande.

## Contrôle documentaire

Les [dates, la profondeur et le sauvetage](https://www.britannica.com/event/Chile-mine-rescue-of-2010), [le rationnement et le billet](https://www.bbc.co.uk/news/world-latin-america-11054376) et [le bilan du sauvetage](https://www.bbc.co.uk/news/world-latin-america-11539784) ont été recoupés pour le pilote. Les onze fiches Wikimedia Commons référencées dans le manifeste indiquent dix photographies du gouvernement chilien sous CC BY 2.0 et une vue satellite NASA du domaine public. Deux plans proviennent de la même photographie du billet. Les auteurs, les liens de licence et les transformations figurent dans les crédits. Pour un nouveau sujet, le responsable éditorial doit refaire ce contrôle avant de valider les déclarations du manifeste.

## Couverture

Le fichier fourni `template-lmdh-v2.zip` contenait le générateur, un fond de test, une référence Mars et une notice. SHA-256 du script original avant adaptation au cadrage `42dad58bc6876fc039a0a561a60a12255ec510f3e883180c742d4a48a9398b31`. La marque et le bloc titre sont rendus avec les dessins, couleurs, inclinaisons, ombres et polices du script. Le cadrage place les deux blocs, ombres comprises, dans le rectangle x=110–970, y=385–1535 du master. Le profil conserve les lignes 240 à 1679, à largeur constante. Aucune description n’est ajoutée à l’image.

La phase 1 ne crée ni matrice de production, ni stockage distant supplémentaire, ni publication, ni suivi de performance.

## Recette de phase 1

Le [workflow V3 du 17 décembre 2026](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50069909104) a réussi au commit `8aa060d`. Les 30 tests sont passés en local et dans Actions. Le contrôle local de la configuration Actions et les vérifications Ruff E9, F et B ont réussi.

| Mesure du fichier encodé | Résultat |
|---|---|
| MP4 | 65,167 s, 1 955 images, H.264 High yuv420p, 1080 × 1920, 30 i/s |
| Piste audio | AAC LC 48 kHz, 65,166 s, −16,62 LUFS et −1,81 dBTP |
| Voix D | 185 mots, 170,33 mots/min avec pauses, vitesse M5 1,11, aucun ajustement local |
| Synchronisation | 22 plans, 41 sous-titres, écart d’arrondi maximal 15,9 ms |
| Zones de couverture | Marque [124, 400, 955, 471], titre avec date [123, 925, 956, 1534] |
| Détection | Aucun noir de 100 ms ou plus, aucun silence de 400 ms ou plus sous −55 dB sur le mixage |

Les deux rapports GitHub Actions V2.2 et V3 donnent la même empreinte du MP4, `856c7d28d2727c031c3a4b117c19c329c3be99fd53c50103f8bfd262673e3254`. Cette égalité concerne les deux exécutions GitHub. L’encodage local diffère en octets mais donne les mêmes plans, mots, repères, durées et sous-titres. Les couvertures locale et GitHub sont identiques dans les deux formats.

La planche, la couverture et le profil ont été examinés. Le mot « rationnent » est hors lexique Vosk. Il reste affiché et a été reconnu par transcription indépendante, sans servir de repère de coupe. Le contrôle d’arrondi ne certifie pas la précision perceptive de chaque mot. L’écoute éditoriale reste recommandée avant diffusion.

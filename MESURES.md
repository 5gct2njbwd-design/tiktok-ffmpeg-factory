# Recette de phase 2 sur v3-factory

Les neuf rendus GitHub Actions ont réussi dès la première tentative sur les machines Linux standard du dépôt public. L’essai à un épisode a livré le [ZIP du pilote](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50073024968/artifacts/17125698769) pour sept jours. Les deux autres lots ont répété le même pilote chilien sous des identifiants de mesure sans exporter les copies. Le plafond reste fixé à trois.

| Lot et exécution | Fenêtre des rendus | Du déclenchement à la fin, attente comprise | CPU cumulé | Pic par processus | Simultanéité |
|---|---:|---:|---:|---:|---:|
| [1](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50073024968) | 6 min 29 s | 7 min 32 s | 591,0 s | 833 Mio | 1 |
| [3](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50073101216) | 5 min 34 s | 13 min 31 s | 1 409,2 s | 832 Mio | 3 |
| [5](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50074643259) | 14 min 06 s | 21 min 21 s | 2 801,8 s | 854 Mio | 3 |

La fenêtre va du premier démarrage de production à la dernière sortie. Elle inclut les intervalles entre vagues. Les lots 3 et 5 ont attendu le lot précédent. Les machines diffèrent et le cache de modèles a été restauré lors du lot de trois. Un seul essai par taille ne permet pas de prédire une durée fixe. Chaque dossier représente environ 40,9 Mo. Le pic mémoire est le maximum observé pour un processus, sans addition des processus concurrents.

## Contrôles

- Huit des neuf MP4 ont l’empreinte SHA-256 du pilote de phase 1 sur GitHub, dont le film livré. Le [troisième rendu du lot de cinq](https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory/actions/runs/50074643259/job/154383455043) pèse 24 251 octets de moins. Certains indicateurs de mouvement diffèrent de 0,01. La cause de l’écart binaire reste indéterminée. En cas d’échec Drive, relancer l’export du même ZIP pour conserver les octets d’origine.
- Le pilote et cette variante ont les mêmes caractéristiques contrôlées. 1 955 images, 65,17 s, 1080 × 1920, H.264 yuv420p à 30 i/s, AAC 48 kHz, −16,62 LUFS, −1,81 dBTP. Voix D M5 à 1,11, 170,33 mots/min, aucune correction de tempo ou de hauteur. 22 plans, 41 sous-titres, écart d’arrondi maximal de 15,9 ms. Un mot sans repère Vosk individuel (« rationnent »), hors coupe. Aucun intervalle noir de 100 ms ou silence de 400 ms détecté.
- En local, deux archives réelles récupérées via Commons et URL épinglée. Les empreintes du MP4, des deux miniatures, de la planche, des sources et de la description correspondent à la référence locale de phase 1. Seule la provenance dans le rapport change. Cadrage 9:16 et 3:4 contrôlé. Un second manifeste volontairement invalide a échoué indépendamment. Relance ciblée vérifiée et réutilisation du film intact sans encodage.
- 46 tests unitaires réussis, contrôles Ruff et actionlint réussis. L’export Drive a été vérifié avec des réponses simulées et le dossier local réel a passé le contrôle préalable. Le consentement du propriétaire et un premier transfert réel restent nécessaires. Le parcours Safari a été documenté sans essai sur iPhone physique.

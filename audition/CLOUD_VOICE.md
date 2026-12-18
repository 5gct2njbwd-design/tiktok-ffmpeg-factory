# Audition voix cloud (isolée de la production V3)

Deux prises complètes du texte de l'épisode 004, sans montage, à niveau sonore comparable.
L'option par défaut du moteur V3 reste Supertonic. Ne pas utiliser ces prises publiques pour
la monétisation avant vérification des droits du fournisseur. Aucune commande automatique
ne lance une synthèse payante.

## Essai recommandé : Gemini 3.8 Flash TTS
Deux voix : Charon et Orus, même texte, même direction de jeu. Créer une clé dans
https://aistudio.google.com/apikey sur un projet en offre gratuite (ne pas activer la
facturation pour l'essai). Déposer la clé uniquement dans un secret GitHub Actions
GEMINI_API_KEY. Ne pas poster la clé dans le chat, dans les fichiers ou dans les variables.

## Comparatif ElevenLabs
Clé privée ELEVENLABS_API_KEY ; variable ELEVENLABS_VOICE_ID = identifiant de la même
voix masculine francophone sélectionnée dans la bibliothèque. Test : eleven_v4
contre eleven_flash_v2_5. Uniquement si les conditions du compte et le budget le permettent.
Le texte de 1201 caractères entraîne au maximum 1802 crédits au tarif API 1 et 0,5
crédit/caractère, hors éventuelles surcharges de la voix sélectionnée.

Depuis Actions > Build TikTok videos > Run workflow > v3-factory, choix audition_cloud
et cloud_provider (gemini par défaut). Le test ne modifie aucun épisode et n'exporte pas
vers TikTok ni Drive. Les prises arrivent dans l'artefact audition-cloud.
Si le menu de la branche ne propose pas cette option, ne pas lancer un autre mode en
pensant qu'il fera l'audition. Le script peut être exécuté par une session habilitée.

Local : python audition/cloud_voice.py (prévol sans appel), puis uniquement après
autorisation et configuration de la clé : python audition/cloud_voice.py --provider gemini --execute.
Même commande avec elevenlabs pour le second fournisseur. 2 appels maximum, aucun retry.
Normalisation identique -16 LUFS cible ; aucune correction de hauteur ni accélération.
Ne pas confondre succès technique avec voix naturelle : faire écouter les prises à l'éditeur.
Après sélection, intégrer la prise continue au moteur avec repérage Vosk, revoir les
ancrages des plans et vérifier la durée 61–75 s, l'intelligibilité et la synchronisation.

# BAZARAMA CREATOR — plan d'intégration et audit initial

Date : 17 décembre 2026  
Branche de travail : `feature/bazarama-creator-foundation`  
Base : `main` au commit `0504c518eef5dadb37f4e7b4bf73d2165ffaf830`

## Règles de protection

- Ne jamais pousser de modification directement sur `main`.
- Ne jamais fusionner ni déployer en production sans validation explicite du propriétaire.
- Préserver les sauvegardes Susmabit et Susmabit 2.
- Ne pas modifier les fonctions caméra, microphone, acquisition, cadrage, paramètres ou publication de BAZA LIVE pour développer Creator/Studio.
- Ne pas modifier Stripe, paiements, webhooks, authentification ou CAPTCHA dans ce chantier.
- Toute étape doit être isolée, vérifiable et réversible.
- Les replays sont privés par défaut. Aucune publication sans action explicite du créateur.
- L'enregistrement ne démarre que si les paramètres et consentements requis sont réunis.

## Audit initial confirmé

### Dépôt et application
- Dépôt : `bazarama-fr/bazarama-fr.github.io`.
- Application web principale : `index.html` (fichier volumineux, environ 737 460 caractères au moment de l'audit).
- L'application possède déjà les espaces BAZA LIVE, BAZA VIBE, profils, publications et notifications.
- Un tableau de bord `Ton espace créateur` existe déjà : statistiques, revenus, demandes de retrait. Il sera étendu plutôt que dupliqué.
- Un audit fonctionnel antérieur a recensé les limites des tests navigateur réels : la présence du code ne prouve pas le fonctionnement sur Android.

### Supabase et BAZA LIVE
- Projet Supabase : `rwxduaestfqqbybbhxbf`.
- Fonction Edge `vibe-live-token` active, version 8, JWT requis.
- Cette fonction crée les sessions LiveKit, autorise les hôtes/spectateurs/invités et termine une session.
- Table `public.vibe_live_sessions` existante : identifiant, hôte, room LiveKit, titre, objectif, statut, dates de début/fin.
- Cette fonction ne réalise pas actuellement l'enregistrement vidéo du direct.
- La fonction utilise `livekit-server-sdk@2.20.2` et `AccessToken` uniquement. Elle lit déjà `LIVEKIT_URL`, `LIVEKIT_API_KEY` et `LIVEKIT_API_SECRET` côté serveur.
- Aucun appel Egress n'est présent dans le code de cette fonction : l'enregistrement automatique n'est donc pas encore branché.
- Tables existantes repérées : `baza_live_chat_messages`, `baza_live_gifts`, `baza_live_guest_requests`, `social_posts`, `social_comments`, `social_likes`, `social_follows`, `user_notifications`.

### Stockage actuel
- Buckets repérés : `listing-photos` et `social-media`, publics, limite configurée de 50 MiB.
- Le bucket social accepte actuellement des médias de publication ; il ne doit pas servir de dépôt par défaut pour les replays privés.
- Les objets d'un bucket public sont accessibles à toute personne possédant leur URL. Un stockage privé dédié est requis pour les replays.
- Supabase Storage documente les transferts TUS reprenables. À évaluer pour les imports volumineux et les transferts interrompus.

### Capacités non confirmées / à ne pas supposer
- Enregistrement serveur LiveKit (Egress) : configuration, forfait, droits et disponibilité non encore vérifiés.
- Quotas et capacité réelle de stockage vidéo : à mesurer avant de fixer les limites.
- Pipeline de transcodage, génération de miniatures, sous-titrage et extraction IA : non confirmés.
- Aucune table dédiée aux replays ou aux projets de montage n'a été confirmée à ce stade.
- Aucun éditeur multipiste n'a été confirmé dans l'application existante.
- Le bucket `social-media` est public et ne doit pas recevoir les replays privés.

## Architecture cible

1. **Module d'enregistrement** : orchestration serveur du démarrage/arrêt de l'enregistrement LiveKit, conditionnée par consentement et option créateur.
2. **Stockage vidéo privé** : bucket dédié, chemins isolés par propriétaire, règles RLS, URL signées temporaires, quotas et politique de rétention.
3. **Métadonnées Replay** : état de traitement, propriétaire, session source, durée, taille, titre, description, miniature, visibilité, erreurs et dates.
4. **Traitement vidéo** : tâches asynchrones pour finalisation, vérification, miniature et éventuels rendus. Reprise et idempotence obligatoires.
5. **Bibliothèque Mes Replays** : tri, filtres, lecture, téléchargement, modification, suppression et publication contrôlée.
6. **BAZA STUDIO** : projets persistants décrivant médias, timeline, pistes et effets ; rendu progressif adapté aux appareils mobiles.
7. **Publication** : création explicite de publications BAZA VIBE/profil à partir d'un replay ou d'un export approuvé.
8. **Extraits intelligents** : recommandations non destructives et jamais publiées sans validation humaine.

## Phases de réalisation

### Phase 1 — Audit approfondi (en cours)
- [x] Confirmer l'existence de l'espace Creator actuel et identifier les fonctions de statistiques/revenus.
- [x] Confirmer le flux LiveKit actuel : émission du token, création/fin de session, sans appel Egress dans le code inspecté.
- [x] Vérifier les buckets actuels : aucun bucket privé de replay n'existe.
- [x] Vérifier les règles RLS des tables Creator nouvellement créées.
- Cartographier les composants UI, fonctions JS, appels Supabase et flux LiveKit.
- Lire les schémas RLS et politiques Storage pertinentes.
- Vérifier l'offre et les capacités LiveKit Egress disponibles.
- Établir les contraintes de stockage, coûts, formats et appareils.
- Livrable : rapport d'architecture, dépendances et matrice des risques. Aucun changement de production.

### Phase 2 — Mes Replays
- Concevoir les tables et migrations dédiées.
- Concevoir bucket privé et politiques d'accès.
- Ajouter orchestration d'enregistrement côté serveur sans toucher à la capture caméra locale.
- Ajouter états, reprise, erreurs, notifications et gestion des quotas.
- Tester avec sessions de test et comptes distincts.

### Phase 3 — BAZA STUDIO
- Définir un format de projet versionné (timeline, pistes, médias, réglages).
- Importer les médias téléphone et replays.
- Développer timeline multipiste, découpage, audio, texte, sous-titres, effets, vitesse et formats.
- Prévisualisation et export avec limites mémoire adaptées aux mobiles.
- Sauvegarde automatique et restauration.

### Phase 4 — BAZARAMA CREATOR
- Tableau de bord natif : Mes Replays, BAZA Studio, Mes Projets, Publier.
- Respecter le design Miami et les composants de navigation existants.
- Ne pas créer une application parallèle.

### Phase 5 — Intégration
- Connecter replay → studio → export → BAZA VIBE/profil.
- Ajouter gestion des visibilités et consentements.
- Ajouter suggestions d'extraits IA avec validation obligatoire.

### Phase 6 — Validation
- Tests unitaires et statiques, permissions et RLS.
- Tests de transferts interrompus/repris, erreurs et quotas.
- Tests multi-comptes, lecture privée/publique et suppression.
- Tests navigateur ordinateur et Android réel.
- Vérifier les fonctions historiques de BAZA LIVE, BAZA VIBE et profils.
- Preview Vercel uniquement ; production après autorisation explicite.

## Première décision technique

Ne pas démarrer le moteur de montage avant d'avoir validé le flux d'enregistrement, les coûts de stockage et la sécurité des médias. Le premier incrément de code devra être une fondation isolée et réversible pour les métadonnées et le stockage privé des replays, après confirmation des capacités d'enregistrement LiveKit.

## Première livraison technique réalisée

- Tables `public.creator_replays` et `public.creator_video_projects` créées avec colonnes de métadonnées, index et RLS.
- Les règles RLS limitent lecture, création, modification et suppression au propriétaire authentifié (`owner_id = auth.uid()`). Vérification des huit politiques effectuée.
- Ces tables ne stockent aucun fichier vidéo et ne rendent aucun média public.
- Trois cartes d'entrée Creator ajoutées au tableau de bord existant : Mes Replays, BAZA Studio et Mes Projets. Les fonctions non construites sont explicitement signalées comme en préparation.
- La migration SQL est versionnée dans `supabase/migrations/20261217143000_create_creator_replays_and_video_projects.sql`.
- Attention : la migration additive a été appliquée au projet Supabase existant pour établir la fondation de données. Aucune table existante n'a été modifiée ni supprimée ; aucun bucket, webhook ou flux LiveKit n'a été touché.

## Statut

- [x] Plan d'intégration enregistré dans le dépôt sur branche dédiée.
- [x] Branche de travail créée depuis le commit de production audité.
- [x] Aucune modification de `main` ou de production dans cette mission.
- [ ] Audit approfondi des composants et flux applicatifs.
- [ ] Vérification LiveKit Egress et contraintes de coût.
- [ ] Conception détaillée des schémas Replay et des politiques d'accès.
- [ ] Début du développement après validation de l'audit.


## Phase UI — BAZA CREATOR STUDIO (17 décembre 2026)

### Livraison interface
- Remplacement de l'ancien tableau de bord blanc simplifié par une interface mobile-first Miami / néon inspirée de la référence Creator Studio fournie.
- Bandeau Creator Studio utilisant l'image Miami existante du projet, identité et avatar du profil, raccourcis notifications et paramètres.
- Navigation interne : Studio, Contenus, Statistiques, Monétisation, Communauté.
- Cartes de performance alimentées par les statistiques existantes, les abonnés réels, les interactions calculées depuis les likes/commentaires et les gains validés.
- Graphique alimenté par les périodes réelles de `creator_earnings`, sans séries inventées.
- Raccourcis connectés à la caméra de création Baza Vibe, au studio Live Baza Live, à la publication marketplace et à l'assistant IA existant.
- Publications récentes et liste complète alimentées par `social_posts`, avec compteurs de likes/commentaires.
- Monétisation réutilisant `creator_earnings`, `creator_payout_requests` et le RPC `request_creator_payout`.
- Bibliothèque connectée aux métadonnées privées `creator_replays` et `creator_video_projects`.
- Création d'un projet brouillon persisté dans `creator_video_projects`.
- Navigation inférieure globale conservée.

### Fonctions réellement raccordées
- Profil/avatar, publications, likes, commentaires, abonnés/abonnements.
- Statistiques de vues et temps de visionnage via `get_creator_stats`.
- Revenus validés/en attente et historique des demandes de retrait.
- Caméra de création Baza Vibe, lancement Baza Live, assistant IA existant, publication d'annonce.
- Lecture des métadonnées de replays et projets ; création d'un projet de montage vide.

### Fonctions explicitement non activées
- Enregistrement automatique des lives : LiveKit Egress non raccordé et stockage privé vidéo non créé.
- Montage multipiste, effets, musique, sous-titres et export vidéo : moteur d'édition à développer.
- Niveaux XP, badges et récompenses Creator : aucun système XP fiable confirmé ; aucun faux niveau ou seuil n'est affiché.
- Baza Collabor : aucun moteur de collaboration dédié confirmé.
- Les replays existants sont des métadonnées uniquement tant que l'enregistrement n'est pas branché.

### Validation et protection
- Dernière livraison sur `feature/bazarama-creator-foundation`, PR #47 maintenue en brouillon.
- Vercel Preview uniquement. Aucun merge et aucun déploiement production.
- Aucun changement des fonctions de capture caméra, de publication live, d'authentification, de CAPTCHA, Stripe ou webhooks.
- Tests automatiques de build Vercel à vérifier ; le rendu et les interactions Android nécessitent encore validation réelle sur le téléphone.


## Reconstruction technique de l'interface Studio — 17 décembre 2026

La nouvelle référence mobile 864 × 1536 (9:16) remplace les interprétations précédentes comme modèle graphique.

### Architecture livrée sur la branche
- Suppression des cinq anciennes feuilles CSS Creator Studio contradictoires et des règles empilées qui se neutralisaient.
- Création de assets/creator-studio.css comme feuille de style dédiée, chargée après les styles globaux.
- Définition de variables de thème centralisées : fond bleu nuit, vert fluorescent, violet, rose, cyan et jaune.
- Définition de modules de mise en page séparés : en-tête, niveau XP, onglets, performances, création, contenus/assistant, monétisation, cartes de fonctionnalités et navigation inférieure.
- Grille CSS dédiée au Studio avec cinq rangées de tableau de bord et une grille à quatre colonnes pour les statistiques, les raccourcis et les fonctionnalités.
- Icônes vectorielles SVG intégrées dans le HTML via un sprite SVG local ; aucun visuel de maquette complet n'est utilisé pour simuler l'interface.
- Ajout de marqueurs data-creator-component pour identifier les blocs pendant les validations ciblées.
- Masquage de l'en-tête marketplace uniquement pendant le mode Creator Studio ; navigation inférieure existante conservée et restylée.
- Les handlers JavaScript et les connexions de données existants restent en place.

### Validation effectuée
- Fichier HTML livré sur la branche et feuille CSS dédiée servie par le déploiement Vercel Preview.
- Vérification HTTP de la page et de la feuille CSS : réponses 200.
- Vérification statique des modules, des cinq onglets, des identifiants de données et des handlers existants.
- Le navigateur automatisé n'est pas disponible dans l'environnement de travail courant ; aucune capture Android réelle, superposition pixel à pixel ou carte thermique ne sera déclarée comme faite sans capture du rendu.
- La validation finale de la hauteur sans défilement, de la lisibilité et des actions tactiles reste à réaliser sur le téléphone Android à la résolution de référence.

### État
- [x] Architecture CSS dédiée créée et ancienne pile contradictoire retirée.
- [x] SVG inline ajoutés pour les icônes de l'interface.
- [x] Modules Studio identifiables individuellement.
- [x] Déploiement Preview Vercel READY sur la branche de travail.
- [ ] Capture réelle sur Android.
- [ ] Superposition 50 %, carte thermique et comparaison de contours.
- [ ] Tests tactiles des destinations et vérification des fonctions encore en construction.
- [ ] Validation visuelle finale avant toute demande de fusion.

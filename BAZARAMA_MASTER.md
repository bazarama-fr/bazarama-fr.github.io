# BAZARAMA_MASTER.md
## Carnet de bord central — 17 décembre 2026

### Dépôt et environnement
- Dépôt : https://github.com/bazarama-fr/bazarama-fr.github.io
- Branche de travail Creator Studio : `feature/creator-studio-susmabit3`
- Production : aucune modification effectuée pendant cette session.
- Services connus : GitHub, Cloudflare Workers, Vercel, Supabase, Stripe et Brevo.
- Ne jamais publier de secrets, clés API ou identifiants dans ce document.

### État Git vérifié
- HEAD de `feature/creator-studio-susmabit3` au début de cette session : `0e74368f4211697015803f83ea5962d716bdf27c`.
- Message : `Use real Miami image backgrounds across all Creator Studio cards`.
- Parent du commit : `dfcba71191425f4df1e1cae97c31d65f6f99e2f1`.
- Fichier modifié par ce dernier commit : `index.html` (28 ajouts, 23 suppressions).
- Branche de sauvegarde `backup/Susmabit-3` vérifiée : HEAD `0504c518eef5dadb37f4e7b4bf73d2165ffaf830`.
- Commit historique de restauration fourni et retrouvé dans l'historique de la branche de travail : `433883305dd5488c8c85eef94c54970acdd8012d`.
- Référence visuelle historique fournie : `633f91a5c6e22030ed230bc7633b03f387744fbe`; son rôle exact doit être revalidé avant toute restauration.
- Comparaison GitHub : la branche de travail est en avance de 86 commits sur la branche `backup/Susmabit-3`, et en avance de 36 commits sur le commit historique `4338833...`. Ne pas confondre ces références.
- Ce fichier n'existait pas à la racine de la branche au moment de sa création. L'audit fonctionnel disponible est `AUDIT-FONCTIONNEL-2026-12-17.md`.

### État du Creator Studio
- Le Creator Studio v2 est intégré dans `index.html`, section `#creatorDashboardPanel`.
- Les principales zones identifiées comprennent le bandeau, les métriques, les revenus, les raccourcis, la progression, les onglets, les vidéos, les gains, le programme et les bonus.
- Assets visuels repérés : `assets/creator-studio-cinematic.svg`, `assets/creator-studio-gift.svg`, `assets/creator-studio-hero.svg`, `assets/creator-studio-rocket.svg`, `assets/cs-card-*.svg`, `assets/cs-stat-*.svg` et `assets/creator-studio-gta6-photo-sprite.jpg`.
- Le dernier commit a remplacé un fond photo embarqué par une référence à l'asset Miami existant dans les règles du tableau de bord.
- Plusieurs blocs CSS successifs ciblent les mêmes cartes. Avant la prochaine modification visuelle, analyser leur ordre de cascade et vérifier quelles règles gagnent réellement.
- La direction artistique reste GTA 6 / Vice City / Miami : visuels distincts adaptés à chaque zone, lisibilité prioritaire, contrastes maîtrisés, responsive mobile/desktop.
- Ne pas modifier arbitrairement les dimensions globales, ne pas remplacer les fonctions par des maquettes statiques et ne pas supprimer de fonctionnalité.

### Fonctionnalités et intégrations à préserver
Marketplace, annonces, comptes/profils, messagerie, Baza Vibe, réseau social, vidéos verticales, Baza Live, Creator Studio, revenus, notifications, annonces sponsorisées, Stripe, Supabase et Brevo.
Aucune intégration ni aucun secret n'a été modifié pendant cette session.

### Audit et tests connus
- Le rapport `AUDIT-FONCTIONNEL-2026-12-17.md` décrit des contrôles statiques et leurs limites.
- Il rapporte notamment des corrections statiques pour les liaisons LiveKit, le démarrage du direct, le tri/filtrage des favoris et l'ouverture des publications depuis le profil Baza Vibe.
- Le rapport précise que les tests réels de navigateur, authentification, persistance Supabase, caméra/micro Android, diffusion LiveKit et paiements Stripe restent non réalisés ou bloqués.
- Aucun test de navigateur ni déploiement n'a été exécuté pendant la présente session.
- Ne jamais présenter les contrôles statiques comme une validation fonctionnelle complète.

### Problèmes / points de vigilance
1. Le fichier `BAZARAMA_MASTER.md` était absent de la racine de la branche ; ce carnet est créé pour assurer la continuité.
2. Examiner les blocs CSS Creator Studio successifs et les éventuelles règles redondantes ou contradictoires.
3. Vérifier visuellement chaque fond de carte sur mobile et ordinateur, sans se fier uniquement aux déclarations CSS.
4. Le rapport d'audit identifie un risque de double entrée d'historique lors de l'ouverture d'un détail d'annonce ; à reproduire dans un vrai navigateur avant correction.
5. Les tests nécessitant des comptes, appareils ou services distants restent à planifier dans un environnement contrôlé.

### Prochaine mission exacte
Reprendre `index.html` sur `feature/creator-studio-susmabit3` et réaliser un audit ciblé du Creator Studio GTA 6 / Miami :
- inventorier les blocs CSS et leurs priorités réelles ;
- associer chaque carte et zone à son visuel dédié ;
- identifier les fonds réutilisés, les règles écrasées et les éventuels assets inutilisés ;
- vérifier les contrastes, la lisibilité et les dimensions sans refonte globale ;
- préserver tous les gestionnaires JavaScript, identifiants, intégrations et parcours existants ;
- ne modifier que les points confirmés, puis effectuer les contrôles statiques possibles et documenter leurs limites.

### Procédure de restauration
- Ne jamais restaurer automatiquement sur la seule base d'un ancien SHA.
- Avant restauration : relever le HEAD actuel, créer/valider une sauvegarde de la branche de travail, comparer les commits et examiner les fichiers impactés.
- Commit historique de restauration connu : `433883305dd5488c8c85eef94c54970acdd8012d`.
- Branche de sauvegarde actuellement observée : `backup/Susmabit-3` au commit `0504c518eef5dadb37f4e7b4bf73d2165ffaf830`.
- Toute restauration ou intervention sur la production exige une validation explicite et une vérification post-opération.


### Mise à jour Creator Studio mobile — 17 décembre 2026
- Référence fournie : capture mobile verticale de 864 × 1536 px.
- Commit de travail : `3028d3a4758f99d2ad1643afeb9b04b859354ed8` sur `feature/creator-studio-susmabit3`.
- Fichier modifié : `index.html` uniquement.
- Ajout d'un bloc CSS mobile ciblé `creator-studio-mobile-reference-v1` : profil superposé au bas du hero, cartes statistiques en 2 colonnes, revenus empilés, raccourcis en 3 colonnes, espace inférieur tenant compte de la barre système.
- Navigation Creator Studio adaptée en barre fixe mobile à 5 entrées, avec bouton central Publier relié à `openVibeCamera()`. Les quatre onglets gardent leurs gestionnaires `openCreatorTab()`.
- Les identifiants de données et gestionnaires existants n'ont pas été remplacés. Les valeurs de statistiques restent celles fournies par les fonctions existantes ; aucune donnée fictive ajoutée.
- Contrôles effectués : récupération du fichier après commit, présence du bloc CSS, de la cinquième entrée de navigation et de la barre fixe confirmées.
- Limite : aucun test visuel dans un navigateur Android réel ou émulateur, aucun test des interactions sur appareil, aucun déploiement. La conformité pixel-perfect à la capture n'est donc pas encore validée.
- Prochaine étape : ouvrir la branche dans un environnement de prévisualisation mobile, comparer la capture et le rendu réel, puis ajuster les espacements, la composition du hero et les images de chaque carte sans toucher aux services.

 
## Mise à jour Creator Studio mobile — 17 décembre 2026
- Branche de travail : `feature/creator-studio-susmabit3`.
- Dernière modification de `index.html` : commit `a2a0ee0880f074f3173ebdfd64d38d7a61cb361b`.
- SHA du blob `index.html` après modification : `8d36ed4e69e795d5a1d11022c67dfe57fcb6dae7`.
- Ajout d'une composition mobile dédiée dans `creator-studio-mobile-exact-layout-20261217`, sans modifier les règles desktop.
- Ajout d'une barre supérieure mobile (menu, marque, notifications, avatar) et synchronisation de l'avatar avec le profil Supabase.
- Réorganisation de la navigation mobile en cinq entrées : Accueil, Vidéos, Publier, Stats, Revenus. Le bouton Publier conserve le gestionnaire existant `openVibeCamera()`.
- Composition mobile ajustée : bandeau Miami, identité Creator Studio, profil, quatre indicateurs réels, cartes de revenus, six raccourcis illustrés et progression.
- Image de fond réutilisée : `/assets/bazarama-miami-hero.jpg`, déjà référencée dans les styles existants.
- Préservation des fonctions existantes de chargement des statistiques, publications, onglets et retraits.
- Vérification statique après commit : nouvel override présent, barre supérieure présente, cinq libellés de navigation présents, gestionnaire de publication présent, garde desktop présente, fonctions Creator Studio présentes.
- Tests navigateur/mobile et comparaison pixel à pixel non effectués : aucun résultat de rendu réel ne doit être considéré comme validé à ce stade.
- Production non modifiée. Aucun déploiement effectué.
- Prochaine étape : ouvrir la branche sur un vrai navigateur mobile, comparer à la capture de référence, corriger les écarts mesurés (espacements, cadrage de la photo, dimensions et typographie), puis vérifier chaque interaction.

 
### Correction d'architecture Creator Studio — 17 décembre 2026
- Trois captures mobiles de référence sont interprétées comme trois portions verticales successives d'une seule page, et non comme trois pages/routes.
- Modification de travail : commit `deec96b81ce3ccf44b92c57c8479c7c601537ed9` sur `feature/creator-studio-susmabit3`, fichier `index.html`.
- Ajout d'une navigation secondaire en haut de la zone de contenu (« Vue d’ensemble », « Mes vidéos », « Statistiques »), distincte de l'unique barre fixe inférieure à cinq entrées.
- Correction mobile : le panneau Creator Studio laisse défiler naturellement son contenu ; la carte profil réaffiche le bloc de progression déjà alimenté par les données existantes ; les panneaux de contenu conservent leurs gestionnaires.
- L'ordre du document reste : bandeau/hero, profil et statut, métriques, revenus, raccourcis, conseils, progression, navigation secondaire, contenu des onglets.
- Les données XP et niveaux restent non activées tant que les règles officielles ne sont pas configurées : aucune progression fictive n'est ajoutée.
- Contrôles effectués après écriture : à compléter après relecture du fichier et vérification des IDs/handlers. Aucun test navigateur Android, comparaison pixel à pixel ni déploiement n'est revendiqué.
- Le bandeau supérieur n'est présent qu'une fois dans le markup du Creator Studio. La barre inférieure fixe est l'unique navigation persistante.

 
### Ajustement de la section basse selon la 3e capture — 17 décembre 2026
- Commit : `127a8398ba3a60141ac5100cb0c5d52032679ab2` sur `feature/creator-studio-susmabit3`.
- La navigation secondaire est replacée dans le contenu inférieur, comme dans la capture 3, avec des actions de défilement vers le profil, la liste des vidéos et les statistiques.
- La vue d'ensemble comprend désormais une introduction visuelle, la liste récente des publications existantes, les actions Publier une vidéo et Lancer un Baza Live, puis le bandeau Déposer une annonce.
- Le bouton de dépôt réutilise le gestionnaire existant `showPublish()`; le bouton Live réutilise `openVibeLiveSetup()`. Pas de nouvelle route.
- Les assets de fond `creator-studio-cinematic.svg` et `bazarama-miami-hero.jpg` ont été vérifiés dans la branche.
- Contrôles statiques après écriture : aucun ID dupliqué ; un seul topbar, un seul hero, une seule barre fixe inférieure ; navigation secondaire et blocs vidéo/dépôt présents ; gestionnaires Publier et Live présents.
- Contrôle visuel réel non validé : la prévisualisation Vercel `bazarama-frgithub-3oy8it89x-projets-commerciaux.vercel.app` répond avec redirection vers `/login` (protection de déploiement). Aucun contournement de sécurité effectué. Pas de capture Android ni de comparaison pixel à pixel réalisée.


### Ajustement des visuels Creator Studio — 17 décembre 2026
- Commit : `feabf93c4c0f31761d18bcf80af662a3693afb1f` sur `feature/creator-studio-susmabit3`.
- Fichier modifié : `index.html` uniquement.
- Ajout du bloc CSS `creator-studio-miami-scene-mapping-v4` en fin de head.
- Les quatre cartes statistiques et les six raccourcis utilisent désormais des cadrages distincts de la planche visuelle `assets/creator-studio-cinematic.svg` ; le raccourci Bonus utilise l'illustration `assets/creator-studio-rocket.svg`.
- Les blocs de revenus, de boost et de progression reçoivent des cadrages/visuels dédiés avec un voile de contraste pour préserver la lisibilité.
- Les gestionnaires HTML/JavaScript, les IDs, les données Supabase, la navigation et les autres pages ne sont pas modifiés.
- Contrôle effectué : assets référencés présents dans la branche ; les sélecteurs ciblent les classes Creator Studio existantes ; modification limitée à CSS.
- Limite : pas de navigateur Android disponible dans l'environnement de travail ; le rendu réel et la comparaison pixel à pixel restent à valider sur le domaine Vercel habituel.
- Production non fusionnée et domaine permanent non réassigné.


## 2026-12-18 — Fond Miami dans la carte profil Creator Studio
- Ajout du visuel `assets/1797550872249.jpg` (image fournie par l'utilisateur) comme arrière-plan de `.cs2-profile` dans `index.html`.
- Conservation du HTML du profil, de l'avatar, du bouton Profil Bazarama, de la progression XP et des données dynamiques. Le visuel n'est qu'un décor CSS avec superposition sombre pour la lisibilité.
- Déploiement GitHub Pages et vérification visuelle sur mobile à confirmer après publication.

 
### Intégration des quatre fonds statistiques Creator Studio — 18 décembre 2026
- Image fournie et téléversée par l'utilisateur : `assets/file_00000000123481f4aa773a7d12364502.png`.
- Modification de `index.html` sur `main`, commit `6b6b69470675119df32e4a5dffb195d8a3c2f72e`.
- Le sprite 2×2 est découpé visuellement par CSS avec `background-size: 200% 200%` et quatre positions distinctes : rose (haut gauche), cyan (haut droite), or (bas gauche), violet (bas droite).
- Application limitée aux quatre cartes `.cs2-metric`. Les titres, icônes et valeurs restent des éléments HTML dynamiques, non intégrés dans l'image.
- Contrôle statique après commit : bloc CSS présent en fin de document, quatre positions distinctes et chemin d'asset confirmé.
- Limite : aucune capture navigateur réelle ni comparaison visuelle mobile n'a encore été effectuée. Publication Pages à vérifier après exécution du workflow.


### Correctif final cadrage des quatre statistiques Miami — 18 décembre 2026
- Commit `4a985c28ca9e03c4aa5467820d564226b0dc64a9` sur `main` : ajout d'un override CSS final et cache-busting pour le sprite source `assets/file_00000000123481f4aa773a7d12364502.png`.
- Cadrage imposé séparément sur les quatre cartes `.cs2-metric` : Tes vidéos = haut gauche ; Vues uniques = haut droite ; Vues éligibles = bas gauche ; Temps de visionnage = bas droite.
- Le pseudo-élément d'image est explicitement affiché et isolé derrière le contenu. Les libellés, nombres et fonctions restent dynamiques.
- Aucune dimension de carte, donnée, intégration ou gestionnaire JavaScript n'a été modifié.
- Contrôle statique : bloc final présent, quatre positions distinctes, chemin de l'image source confirmé dans `main`.
- Contrôle navigateur visuel réel non effectué dans cette session. Le déploiement Vercel doit être vérifié après le commit ; ne pas annoncer une validation visuelle avant capture réelle.

# Audit fonctionnel BAZARAMA — 17/12/2026

## Périmètre et protection
- Dépôt : bazarama-fr/bazarama-fr.github.io
- Branche de travail : `audit/functional-total-20261217`
- Base : `main` au commit `7961cb6ded2578f4353a4cd62fb6b390f62ded8e`
- Branche `main`, Stripe, paiements, webhooks, Supabase et configuration Cloudflare : non modifiés.
- Sauvegarde de référence : le commit de départ de la branche d'audit (identique à `main` au début de la mission).

## Inventaire statique réalisé
| Élément | Quantité | Résultat |
|---|---:|---|
| Pages HTML du dépôt inspectées | 5 | Inspectées statiquement |
| Scripts/service worker et manifeste | 2 | Inspectés statiquement |
| Boutons HTML dans index.html | 344 | Inventoriés ; tri/catégorie corrigés, icônes de profil non implémentées converties en indicateurs visuels |
| Gestionnaires inline onclick | 329 | Références de fonctions contrôlées |
| Formulaires | 15 | Inventoriés, pas tous soumis |
| Champs input/select/textarea | 97 | Inventoriés, pas tous soumis |
| Fonctions déclarées dans index.html | 340 | Comptage statique |
| Identifiants HTML | 400 | Aucun doublon détecté dans le fichier analysé |
| Références de fonctions des onclick sans déclaration détectée | 0 après correction | Contrôle statique seulement |

## Anomalie trouvée et correction
| Page | Élément | Fonction attendue | Résultat du test | Correction | Nouveau test |
|---|---|---|---|---|---|
| Baza Vibe / LIVE | `bindBvLiveRoom` | Attacher les événements de données LiveKit à une room hôte ou spectateur | DÉFAILLANT : fonction appelée mais absente de la version de référence | Ajout de `bindBvLiveRoom(room)`, branchement de `RoomEvent.DataReceived` vers `handleBvLiveData` | CORRIGÉ au niveau statique : définition présente et appels conservés |
| Baza Vibe / LIVE | Démarrage depuis le diagnostic brut | Préparer automatiquement l'aperçu de diffusion avant connexion au direct | DÉFAILLANT : démarrage bloqué tant que le mode brut était actif | Préparation de l'aperçu via `setBvLiveRawDiagnostic(false)` au démarrage, avec contrôle du résultat | CORRIGÉ au niveau statique : garde et préparation présentes |
| Favoris | Tri des annonces favorites | Trier les annonces par date récente ou ancienne | DÉFAILLANT : bouton « Trier » sans action | Ajout du tri chronologique basculable et mise à jour du libellé | CORRIGÉ au niveau statique : fonctions et bouton reliés, script analysé sans erreur de syntaxe |
| Favoris | Filtre par catégorie | Filtrer les annonces favorites par catégorie | DÉFAILLANT : bouton de catégorie sans action | Remplacement par un sélecteur alimenté par les catégories existantes | CORRIGÉ au niveau statique : changement de catégorie filtre les résultats en mémoire |
| Profil Baza Vibe | Vignettes des publications | Ouvrir la publication sélectionnée dans le fil social | DÉFAILLANT : vignettes sans action | Ajout de l'ouverture du fil sur la publication sélectionnée | CORRIGÉ au niveau statique : gestionnaire relié à `bvOpenSocialPost` |
| Profil Baza Vibe | Icônes de navigation non implémentées | Ne pas présenter des commandes inactives | DÉFAILLANT : six boutons sans action ni fonctionnalité associée | Conversion en indicateurs visuels non interactifs, sans changer leur présentation générale ; même traitement du mode LIVE déjà sélectionné | CORRIGÉ côté interface : aucune commande fictive n'est exposée |

## Contrôles de syntaxe après corrections
- Les 4 blocs JavaScript inline non-module ont été analysés par le parseur JavaScript V8 : 4/4 `PARSE_OK`.
- Aucun identifiant HTML dupliqué détecté.
- Aucune référence de fonction appelée par les gestionnaires inline sans déclaration détectée.
- Les commandes de tri/filtrage des favoris et l'ouverture des vignettes du profil sont présentes dans le code corrigé.
- Les éléments qui ne sont que des indicateurs de mode ont été convertis en éléments non interactifs, sans supprimer une action existante.
- Ces contrôles statiques ne remplacent pas les tests d’exécution dans un navigateur.

## Tests fonctionnels nécessitant un vrai navigateur, un compte ou un service
| Page / domaine | Élément | Statut | Motif |
|---|---|---|---|
| Accueil, menus, catégories, recherche, annonces, profil, espace personnel, favoris, messagerie, notifications, formulaires, communauté et groupes | Parcours complets et persistance après actualisation | BLOQUÉ | Le connecteur GitHub permet l'inspection du code, pas les clics interactifs ni l'authentification dans un navigateur Android réel |
| Baza Vibe / LIVE | Caméra, microphone, bascule caméra, miroir, lecture et publication du direct | BLOQUÉ | Nécessite autorisations Android, caméra physique et session réelle |
| LIVE | Création de session et diffusion LiveKit | BLOQUÉ | Nécessite un compte connecté, la fonction Supabase `vibe-live-token` et un test avec deux clients |
| Favoris, annonces, messages, notifications, profils | Écriture/lecture et règles de permissions Supabase | BLOQUÉ | Nécessite des comptes de test et vérification des données réelles |
| Stripe et paiements | Parcours de paiement | BLOQUÉ / NON TESTÉ | Hors périmètre de modification ; aucun paiement de test exécuté |

## Prévisualisation
- La limite Vercel de déploiements gratuits a refusé la création d'un nouveau déploiement Preview (quota API journalier atteint). La prévisualisation existante ne contient pas les derniers correctifs de tri/filtres et de profil Baza Vibe.
- Un déploiement Preview READY antérieur existe pour la branche `fix/baza-live-start-flow-20261217` et le commit `f7be298dada9bf002baf54918bff59e049859e38`, qui contient le même correctif LIVE appliqué ici.
- URL : https://bazarama-frgithub-9bhho83av-projets-commerciaux.vercel.app/

## Conclusion provisoire
Cet audit n'est PAS déclaré terminé. L'inspection statique a identifié et corrigé le défaut de liaison LiveKit, le blocage de préparation du flux, les commandes inertes de tri/filtrage des favoris et l'ouverture des publications depuis le profil Baza Vibe. Les tests de clics, d'authentification, de persistance, de caméra Android et de diffusion réelle restent à effectuer dans un navigateur connecté. Aucun élément non testé n'est déclaré fonctionnel.


## Complément d'audit — navigation mobile et formulaires (17/12/2026)

### Navigation et bouton Retour Android
- Présence confirmée d'un observateur `MutationObserver` qui mémorise les changements de visibilité (`hidden`), d'ouverture (`open`), de classe du corps et d'onglet actif, puis ajoute un état d'historique.
- Présence d'un gestionnaire `popstate` qui restaure les écrans et la position de défilement, avec retour de secours vers l'accueil si l'état précédent n'est pas un état Bazarama.
- Les changements d'écrans de la navigation mobile sont pilotés par `mobileNavigate()`; l'ouverture des sections Baza Vibe crée également un état d'historique.
- **Point à vérifier/corriger dans un vrai navigateur :** `openListingDetail()` pousse d'abord un état générique `{listingId}` après avoir affiché le détail, puis l'observateur peut pousser un second état Bazarama environ 180 ms plus tard. Le premier Retour devrait fermer le détail via le chemin de secours, mais cette double entrée peut laisser une étape Retour supplémentaire sur l'accueil. Ce comportement est identifié dans le code, mais n'a pas été reproduit sur Android. Aucun changement risqué n'a été appliqué sans test de navigation réel.
- Le retour navigateur ne garantit pas la restauration des valeurs saisies dans les formulaires ou du contenu asynchrone déjà chargé : le snapshot actuel mémorise surtout les classes d'affichage, quelques fenêtres ouvertes, l'onglet et le scroll.

### Formulaires
- Les 15 balises `form` de `index.html` ont été recensées.
- Dix formulaires ont un gestionnaire `onsubmit` inline (LIVE spectateur/hôte, communauté, création de groupe, messagerie de groupe, conversation, recherche favorite, recherche Baza Vibe, commentaires du fil et formulaire de commentaire modal).
- Cinq formulaires sans `onsubmit` inline sont reliés par des écouteurs JavaScript explicites : `authForm`, `listingForm`, `socialPostForm`, `bvProfileForm` et `aiForm`.
- Aucun formulaire n'a été classé comme inactif sur la seule absence d'un attribut HTML. Les soumissions réelles, validations serveur, permissions et écritures Supabase restent à tester avec des comptes de test.
- Un seul lien avec une ancre interne `#mainContent` a été trouvé : le lien d'accessibilité « skip link », attendu et non assimilé à un bouton inactif.

### Limites de validation
- Ces constats proviennent de l'inspection du code de la branche d'audit. Ils ne constituent pas une validation des clics, de l'historique Android, du clavier mobile, des permissions caméra/micro ou des services distants.

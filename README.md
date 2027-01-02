# Entreprises du territoire – NCPA

Tableau de bord économique des 38 communes de NCPA, d'après le répertoire SIRENE de l'Insee et le
BODACC, mis à jour chaque nuit : synthèse du territoire, comparaison et fiche de chaque commune
(imprimables), annuaire cartographique, vie des entreprises.
Page HTML publiée par GitHub Pages ; données collectées par GitHub Actions.

## Comment ça marche

```
Chaque nuit (GitHub Actions)                     À chaque visite (GitHub Pages)
collecte.py ─► API SIRENE + IGN + Annuaire         index.html ─► lit data/ et corrections_localisation.csv
           └─► écrit data/ ─► commit ──────────────────────► synthèse, communes, carte, listes, exports
```

| Fichier | Rôle |
|---|---|
| `index.html`, `css/`, `js/` | La page. Un fichier par onglet dans `js/` : `nouveautes.js` (Quoi de neuf), `synthese.js`, `communes.js`, `annuaire.js` (avec `pictos.js` pour les pictogrammes et `panneau.js` pour la fiche latérale), `vie.js`, `qualite.js` ; `secteurs.js`, `dynamique.js`, `themes/` (commerces, tourisme, emploi, agriculture) ; `entreprise.js` (fiche entreprise et recherche de l'en-tête) ; `fiches.js`, `fiches-outils.js` et `cartes.js` (onglet Fiches PDF, avec `css/fiches.css`) ; `commun.js` (données et outils), `stats.js`, `emploi.js`, `agri.js`, `blocs.js` et `graphes.js` (chiffres et graphiques), `app.js` (navigation) |
| `collecte.py`, `referentiels.py` | La collecte quotidienne (API SIRENE, journal) |
| `statistiques.py` | Les comptages du tableau de bord (`data/stats.json`) |
| `urssaf.py` | L'emploi salarié privé par commune et par activité (`data/emploi_urssaf.json`) |
| `tourisme.py` | Les hébergements touristiques classés (`data/tourisme.json`) |
| `france_travail.py` | Les offres d'emploi en cours (`data/offres.json`) et l'enquête Besoins en main-d'œuvre (`data/bmo.json`) |
| `agriculture.py` | Le recensement agricole 2020 (Agreste), l'agriculture biologique (Agence Bio) et les cultures déclarées à la PAC (RPG de l'IGN) (`data/agriculture.json`) |
| `la_bonne_boite.py` | Les indices de potentiel d'embauche par SIRET (`data/la_bonne_boite.json`) |
| `localisation.py` | Le choix de la position de chaque établissement (voir plus bas) |
| `bodacc.py` | Les annonces du BODACC du territoire (onglet *Vie des entreprises*) |
| `.github/workflows/maj_quotidienne.yml` | La planification nocturne |
| `corrections_localisation.csv` | Vos corrections de position, à remplir à la main |
| `data/` | Données produites par le robot (ne pas modifier) |
| `.nojekyll` | Indique à GitHub Pages de publier les fichiers tels quels |

## Les onglets

Le menu a deux niveaux. En haut à droite, trois contextes, chacun avec ses pages sur la ligne du dessous :

| Contexte | Pages |
|---|---|
| **Territoire** | Synthèse · Communes · Secteurs |
| **Vie économique** | Quoi de neuf · Dynamique |
| **Explorer** | Annuaire · Thèmes · Fiches PDF |

À l'arrivée, un **guide de visite** présente les trois volets et leurs pages (`js/guide.js`, contenu dans
`index.html`, `<dialog id="guide">`). Il s'affiche à chaque visite, sauf si la case « Ne plus afficher ce guide »
a été cochée (choix gardé dans le navigateur) ; le bouton boussole de l'en-tête le rouvre.
Le bouton rond **?** ouvre *Méthode et qualité*, depuis n'importe quelle page. L'en-tête affiche aussi en
permanence la date des données Insee. Les adresses des pages (`#/synthese`, `#/communes/14117`…) n'ont pas
changé. La correspondance entre pages et contextes est dans `js/app.js` (`GROUPES`).

- **Quoi de neuf** (page d'accueil) : sur 7, 30 ou 90 jours, les entreprises en difficulté, les reprises
  (ventes de fonds, avec le prix), les arrivées et créations, les départs et fermetures, et les effectifs qui
  changent. Employeurs en tête de chaque rubrique. Sources : BODACC, dates de création SIRENE et journal
  nocturne (`data/journal.csv`). « Copier le résumé » donne un texte prêt à coller dans un courriel.
- **Fiche entreprise** (`…/#/entreprise/<siren>`, ouverte par la recherche de l'en-tête ou en cliquant sur un
  nom d'entreprise) : établissements du territoire et carte, effectifs, annonces BODACC, mouvements SIRENE,
  établissements de même activité, imprimable avec un encadré « Notes de visite ». Les dirigeants, comptes et
  labels sont demandés **en direct** à l'API Recherche d'entreprises à l'ouverture de la fiche ; si elle ne
  répond pas, la fiche s'affiche sans ces compléments.
- **Synthèse** : chiffres clés du territoire, secteurs, carte des communes selon un indicateur au choix,
  créations et fermetures par an, principaux employeurs.
- **Communes** : tableau comparatif triable (export Excel) ; un clic ouvre la fiche d'une commune,
  dont l'adresse peut être envoyée telle quelle (`…/#/communes/14117`).
- **Secteurs** : emploi salarié privé depuis 2006 (Urssaf), évolution comparée au Calvados, poids et
  spécificité de chaque secteur ; un clic sur un secteur détaille ses activités (codes APE).
  Le périmètre peut être réduit à une commune.
- **Dynamique** : créations et fermetures par an et par secteur, taux de création, âge des
  établissements ; puis les annonces BODACC et les mouvements de l'annuaire (ancien onglet
  *Vie des entreprises*).
- **Thèmes** : quatre pages.
  - *Commerces et services* : pour une vingtaine de commerces et services de proximité, les communes
    qui en ont, celles qui n'en ont pas et la commune la plus proche qui en dispose. La liste des
    catégories et de leurs codes NAF est dans `referentiels.py` (`PROXIMITE`) : on peut en ajouter,
    à condition que le code NAF identifie bien l'activité (ce n'est pas le cas des tabacs ni des
    points presse, souvent classés comme bars). Les nombres sont des établissements déclarés :
    un même commerce peut en compter plusieurs (société d'exploitation, holding, ancien local).
  - *Tourisme* : hébergements classés (Atout France), hébergements déclarés (SIRENE) et emploi
    touristique (Urssaf).
  - *Emploi et recrutement* : potentiels d'embauche (La Bonne Boîte), offres en cours (France Travail) et métiers recherchés (enquête BMO).
  - *Agriculture* : exploitations, surface agricole utilisée (SAU), taille moyenne et production brute standard,
    spécialisation des communes, cheptels et âge des chefs d'exploitation (recensement agricole 2020 d'Agreste) ;
    exploitations et surfaces bio depuis 2008 (Agence Bio) ; assolement déclaré à la PAC (RPG de l'IGN) ;
    établissements agricoles SIRENE par taille et par activité. Un encart reprend l'essentiel sur chaque fiche
    commune. Le recensement n'est retéléchargé que tous les 180 jours, le bio et le RPG tous les 30 jours.
- **Annuaire** : carte, filtres et liste des établissements. Trois représentations au choix (volet,
  *Représentation*) :
  - *Pictogrammes par activité* (par défaut) : à partir du zoom 15, chaque établissement est un hexagone
    de la couleur de son secteur, avec un pictogramme selon son activité (restaurant, boulangerie, artisan du
    bâtiment, santé…) et une taille selon son nombre de salariés. En deçà, la carte garde les cercles selon
    l'effectif (un bouton de la légende zoome sur l'établissement le plus proche). Les établissements au même
    emplacement n'ont qu'un marqueur, avec leur nombre en pastille ; un clic en donne la liste.
    Pictogramme évidé et bordé de pointillés : position approximative.
  - *Cercles selon l'effectif* et *Cercles identiques* : la carte d'avant.

  La correspondance entre codes NAF et pictogrammes est dans `js/pictos.js` (`CATEGORIES`, la première
  catégorie qui convient l'emporte) ; les icônes viennent de [Lucide](https://lucide.dev) (licence ISC) et
  sont copiées dans ce fichier. La *Légende des pictogrammes* du volet compte les catégories de la sélection ;
  un clic n'affiche que l'une d'elles.

  Un clic sur un établissement (carte ou liste) ouvre une **fiche latérale** : identité, SIREN et SIRET à
  copier, adresse, activité, autres établissements de l'entreprise sur le territoire, dirigeants et comptes
  (demandés en direct à l'API Recherche d'entreprises), BODACC et mouvements, documents (avis de situation
  SIRENE de l'Insee, fiche INPI, Annuaire des entreprises, dossier PDF), établissements de même activité dans la
  commune. Les sections se replient ; leur état est gardé dans le navigateur. Échap ferme la fiche.
- **Méthode et qualité** : comme avant.

- **Fiches PDF** : compose un document A4 à enregistrer en PDF (voir plus bas).

Les boutons « Imprimer cette page » donnent la page telle qu'elle est affichée ; l'onglet *Fiches PDF* produit
des documents mis en page.

## Fiches PDF

L'onglet compose un document, en affiche l'aperçu et l'enregistre en PDF par la fenêtre d'impression du
navigateur (destination « Enregistrer au format PDF », A4, marges par défaut). Le nom de fichier proposé
reprend le titre et la date.

| Document | Adresse | Contenu |
|---|---|---|
| Territoire | `#/fiches/territoire` | Chiffres clés, secteurs, carte des communes (indicateur au choix), créations et fermetures, types et âges, 20 principaux employeurs, tableau des communes. Option : faire suivre les fiches des 38 communes. |
| Commune(s) | `#/fiches/commune/14117,14225` ou `…/toutes` | Une fiche par commune : celle de l'onglet *Communes*, plus la carte des établissements et leur liste par secteur. |
| Sélection, secteur | `#/fiches/selection` | La sélection en cours de l'*Annuaire* (bouton « Fiche PDF » sous la carte) : critères, chiffres, répartition par commune et par activité, carte, liste. Le détail d'un secteur, dans l'onglet *Secteurs*, y mène aussi. |
| Entreprise(s) | `#/fiches/entreprise/<siren>,<siren>` | La fiche entreprise, une par page, avec ses notes de visite. « Ajouter au dossier PDF » sur une fiche entreprise en réunit jusqu'à 30 (dossier gardé dans le navigateur). |

Réglages : titre, couverture et sommaire, carte, liste des établissements (aucune, employeurs seulement — par
défaut —, tous sauf les SCI, tous), notes de visite. Les entrepreneurs individuels sont comptés dans les
chiffres mais jamais listés. Pour un logo sur la couverture et en tête des fiches, déposer `img/logo.svg`
(ou `img/logo.png`) dans le dépôt.

Bon à savoir : le bouton attend que les cartes et les compléments d'entreprise soient chargés (les 38 communes
prennent une à deux minutes). Les numéros de page s'impriment avec Chrome et Edge, pas avec Firefox. Les
cartes utilisent le Plan IGN.

Les statistiques (`statistiques.py`) comptent tous les établissements actifs, **entrepreneurs
individuels compris** : ceux-ci n'apparaissent que dans les comptages, jamais nominativement.
Les créations et fermetures par année viennent des dates SIRENE, fermés compris, depuis 2010.
`python statistiques.py` recalcule une version provisoire à partir de l'annuaire déjà collecté,
sans clé SIRENE (sans entrepreneurs individuels ni fermetures) ; la collecte nocturne la remplace.

**NAF 2025.** Depuis janvier 2027, SIRENE code l'activité en NAF 2025. En attendant la migration du site,
`naf2025.py` ramène chaque code à la NAF rév. 2 : d'abord le code publié la veille, sinon l'historique
de l'établissement, sinon le code le plus probable de `correspondance_naf2025.csv` (table de l'Insee,
classée d'après le double codage observé sur le territoire en décembre 2026). La collecte s'arrête sans
rien écrire si plus de 2 % des établissements actifs n'ont plus d'activité reconnue ; `FORCER=1` passe outre.
Les entrepreneurs individuels n'étant pas dans l'annuaire, leur code de la veille est gardé à part, sans nom ni
adresse, dans `memoire/codes_naf_ei.csv` : ce fichier n'est pas dans le dépôt (public), c'est le cache de GitHub
Actions qui le conserve. `memoire_naf_ei` dans `data/meta.json` indique combien de codes ont été relus et mémorisés.

L'emploi (`urssaf.py`) vient de l'open data de l'Urssaf, sans clé : effectifs salariés du secteur
privé au 31 décembre, hors fonction publique, agriculture et non-salariés. Le jeu n'étant mis à
jour qu'une fois par an, il n'est retéléchargé que tous les 30 jours (`python urssaf.py` à la main,
après avoir supprimé `data/emploi_urssaf.json` pour forcer).

## Emploi : identifiants France Travail

Les offres viennent de l'API « Offres d'emploi v2 » de [francetravail.io](https://francetravail.io).
Une application y a deux valeurs : un **identifiant client** et une **clé secrète**.

1. Sur francetravail.io, abonner l'application à *La Bonne Boîte v2* pour les potentiels d'embauche,
   et à *Offres d'emploi v2* pour les annonces, si cet accès vous est accordé.
2. Dans le dépôt : *Settings › Secrets and variables › Actions › New repository secret*, deux fois :
   `FT_CLIENT_ID` (l'identifiant client) et `FT_CLIENT_SECRET` (la clé secrète).
3. *Actions › Mise à jour quotidienne › Run workflow*. Le journal indique les résultats de chaque source.

**La Bonne Boîte** interroge les SIRET du listing existant, par lots, à moins de 2 appels par seconde.
Elle utilise les autorisations `search office api_labonneboitev2`, indépendamment des Offres d'emploi
(`api_offresdemploiv2 o2dsoffre`). Un refus d'accès à l'une n'empêche pas la collecte de l'autre.
Le jeton est demandé à `authentification-partenaire.francetravail.io`, avec repli sur les anciens services.
Les secrets ne sont utilisés que par la collecte ; ils ne sont jamais transmis au navigateur.

Les potentiels sont consultés tous les 7 jours, ou lorsque la liste des SIRET change. Un échec conserve
le dernier fichier complet. Pour forcer une nouvelle consultation en local, avec les deux variables
d'environnement configurées : `python la_bonne_boite.py --forcer`.
Le tableau Emploi permet de filtrer par commune et activité, de télécharger la sélection et de voir
les entreprises sur la carte. La fiche cartographique affiche aussi l'indice et sa date de consultation.
L'indice sur 100 est une valeur transformée, **pas une probabilité ni un nombre de postes** ; le signal
« fort potentiel » est repris tel quel de France Travail. L'absence d'un SIRET dans les résultats
n'est pas assimilée à une absence de recrutement. La consultation couvre les établissements de
l'annuaire nominatif, donc pas les entrepreneurs individuels exclus de celui-ci.

Un message `invalid_scope` indique que les autorisations demandées ne sont pas acceptées pour
l'application : vérifier l'API souscrite et ses droits. L'accès à l'API Offres d'emploi est actuellement
restreint et se demande auprès de France Travail ([fiche officielle](https://www.data.gouv.fr/dataservices/api-offres-demploi)).
Documentation La Bonne Boîte : [fiche officielle](https://www.data.gouv.fr/dataservices/api-la-bonne-boite).

**Marché du travail v1** (`marche_travail.py`, autorisations `api_stats-offres-demandes-emploiv1 offresetdemandesemploi`)
remplace les offres détaillées par des statistiques trimestrielles (offres, demandeurs, tension). Première étape :
la collecte lit les référentiels de l'API (types de territoire, codes des territoires proches, paramètres des
indicateurs) et les enregistre dans `data/marche_travail_referentiel.json`, pour fixer ensuite les paramètres réels.

Sans ces secrets, la collecte fonctionne normalement et la page signale que les offres ne sont
pas disponibles. L'enquête Besoins en main-d'œuvre ne demande aucune clé ; ses bassins d'emploi
se règlent par la variable `BMO_BASSINS` de `france_travail.py` (par défaut Caen et Lisieux).

## Passer de la version Streamlit à cette version

1. Dans le dépôt, **supprimer** : `app.py`, `carte.py`, `requirements.txt`, le dossier `.streamlit`.
2. **Ajouter** `index.html` et `.nojekyll` ; **remplacer** `README.md`.
   Ne pas toucher à `data/`, `collecte.py`, `referentiels.py`, au workflow ni aux corrections.
3. *Settings › Pages* : Source « Deploy from a branch », branche `main`, dossier `/ (root)`, *Save*.
   L'adresse de la page s'affiche après une à deux minutes.
4. Supprimer l'application sur share.streamlit.io (*Manage app › Delete*), devenue inutile.

GitHub Pages gratuit demande un dépôt public. Les données étant publiques, ce n'est pas gênant ;
la clé SIRENE reste protégée dans les secrets du dépôt.

## Première mise en place (nouveau dépôt)

1. Déposer tout le contenu de ce dossier, y compris `.github` et `.nojekyll`.
2. *Settings › Secrets and variables › Actions › New repository secret* :
   nom `INSEE_API_KEY`, valeur : votre clé du portail API de l'Insee.
3. *Actions › Mise à jour quotidienne de l'annuaire › Run workflow* (quelques minutes la première fois).
4. Activer GitHub Pages comme ci-dessus.

## Corriger une position

1. Sur la carte, clic droit à l'emplacement exact, puis « Copier ».
2. Sur GitHub, ouvrir `corrections_localisation.csv`, cliquer sur le crayon, ajouter une ligne :
   `56210980100075,49.2812,-0.1123,Usine – position vérifiée sur la photo aérienne`
3. *Commit changes* : la correction apparaît sur la page en une à deux minutes.

## Fiabilité : ce qu'il faut savoir

- **Effectifs** : SIRENE ne donne qu'une tranche, souvent mise à jour avec retard.
  Cercles et total de salariés sont des ordres de grandeur.
- **Localisation** (`localisation.py`) : chaque établissement a une source et une précision
  (*au numéro*, *lieu nommé*, *rue ou lieu-dit*, *vérifiée*). Ordre de préférence :
  - adresse avec numéro : coordonnées SIRENE, sinon géocodage IGN au numéro ;
  - adresse sans numéro : SIRENE ne place alors le point qu'au milieu de la rue. On cherche d'abord
    le lieu nommé du complément d'adresse (camping, ZA, résidence…) dans les données IGN ;
  - puis la position de l'[Annuaire des entreprises](https://annuaire-entreprises.data.gouv.fr)
    (API Recherche d'entreprises, sans clé), **seulement si** elle tombe dans la bonne commune et
    près de la rue ou du lieu indiqué. Environ une sur quatre est écartée par ce contrôle ;
  - en dernier recours, le géocodage IGN à la rue ou au lieu-dit, jamais au centre de la commune,
    et seulement si le nom de la rue trouvée correspond à celui de l'adresse.

  Les positions approximatives apparaissent en cercles évidés sur la carte et sont listées dans
  l'onglet *Qualité des données*. Les réponses des services sont gardées en cache dans `data/`
  (`geocodage_cache.csv`, `lieux_cache.csv`, `annuaire_cache.csv`). Celles de l'Annuaire sont
  redemandées tous les 90 jours.
- **Fond de carte** : Positron (OpenFreeMap) par défaut, photo aérienne IGN en bascule. Si un poste
  ne peut pas afficher Positron (WebGL désactivé), la page passe automatiquement au Plan IGN.
- **BODACC** (onglet *Vie des entreprises*) : créations, immatriculations, radiations, procédures
  collectives et ventes de fonds publiées au BODACC (API de la DILA, sans clé), sur 2 ans. N'y
  figurent que les entreprises inscrites au registre du commerce : pas les associations ni la
  plupart des artisans. Les annonces paraissent quelques jours à quelques semaines après l'acte,
  et une même procédure collective en produit plusieurs (ouverture, état des créances, clôture…).
  Les commerçants en nom propre sont inclus, avec une case pour les masquer ; les SCI sont
  masquées par défaut. L'effectif (tranche Insee) vient des établissements du territoire si
  l'entreprise est dans l'annuaire, sinon du dernier effectif connu de l'entreprise, même fermée
  (API Recherche d'entreprises, gardé en cache dans `data/entreprises_cache.csv`, 90 jours).
  Un guide en bas de l'onglet explique chaque type d'annonce. Les rectificatifs
  remplacent l'annonce d'origine, les annulations la retirent. Si le BODACC ne répond pas une nuit,
  les annonces de la veille sont conservées et l'annuaire est mis à jour normalement.
- **Journal** (`data/journal.csv`) : chaque nuit, l'annuaire est comparé à celui de la veille. Trois
  événements : nouvel établissement, établissement sorti, changement d'effectif (colonne `detail` :
  « 1 ou 2 salariés → 6 à 9 salariés »). L'Insee met les tranches à jour par lots : une nuit peut compter
  beaucoup de changements d'effectif. Historique de deux ans.
- **Garde-fou** : si une nuit l'API renvoie moins de 80 % des établissements de la veille,
  rien n'est écrasé. Pour passer outre, relancer le workflow à la main avec `forcer` = `1`.

## Tester sur son poste

La page lit des fichiers : elle ne fonctionne pas en double-cliquant dessus.
Dans le dossier : `python -m http.server`, puis ouvrir http://localhost:8000.

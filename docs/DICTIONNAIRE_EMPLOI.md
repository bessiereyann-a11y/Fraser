# Dictionnaire de données : l'emploi (phase 1)

*Première version écrite par Claude. À toi de la compléter avec les pièges que tu trouveras dans les vraies offres.*

Première source : l'API « Offres d'emploi v2 » de France Travail. Chaque nuit, une recherche par mot-clé de `config/sources.json` (section `francetravail`), limitée aux offres **publiées dans les dernières 24 h**.

**Règle d'or (accord France Travail du 06/11/2026, ticket INC2761243) :** l'accès est accordé pour l'usage déclaré seulement. Le dépôt étant public, Fraser ne publie **que des totaux** : les offres elles-mêmes ne sont jamais écrites sur disque. Avant tout changement (publier des offres, les conserver, les faire lire par une IA, plus d'utilisateurs...), il faut prévenir France Travail.

Les offres complètes sont gardées à part, dans le dépôt privé `fraser-donnees` (dossier `data/brut` sur ta machine) : `francetravail/<AAAA-MM-JJ>.jsonl.gz`, une ligne par offre `{"jour", "mots_cles", "offre"}`, où `offre` est l'offre exactement telle que l'API la donne. Elles sont supprimées après 12 mois. Pour les lire en SQL : `SELECT offre.intitule FROM read_json('data/brut/francetravail/*.jsonl.gz')`.

## `ft_comptes`

Granularité : une ligne par photo, par dimension et par valeur. Une offre trouvée par plusieurs mots-clés n'est comptée qu'une fois.

| Colonne | Sens | Pièges |
|---|---|---|
| `jour` | Jour de la photo | Chaque photo compte les offres publiées dans les 24 h précédentes : additionner plusieurs jours donne un nombre d'offres publiées sur la période, avec quelques doublons possibles (une offre republiée compte deux fois) |
| `dimension` | Ce qui est compté : `tout`, `metier`, `appellation`, `departement`, `contrat`, `experience`, `secteur`, `alternance`, `competence`, `mot_cle` | `tout` n'a qu'une ligne par jour : le nombre d'offres IA et data |
| `valeur` | La valeur comptée, ex. `CDI` pour `contrat`, `75` pour `departement` | Vide (`NULL`) pour `tout`. `alternance` vaut `true` ou `false` (du texte) |
| `nb_offres` | Nombre d'offres qui ont cette valeur | Pour `competence` et `mot_cle`, une offre compte pour chacune de ses valeurs : la somme dépasse le total `tout`. Les offres sans valeur (département trop vague, par ex.) ne sont pas comptées |

Ce que valent les dimensions :

- `metier` : le métier dans le répertoire ROME de France Travail. Les métiers data sont éclatés entre plusieurs codes (M1403, M1805...).
- `appellation` : nom précis du métier dans le ROME.
- `departement` : numéro tiré du lieu (ou du code postal). Corse : `2A` ou `2B`.
- `contrat` : `CDI`, `CDD`, `MIS` (intérim), `LIB` (libéral)... L'alternance est un CDD : regarde aussi `alternance`.
- `experience` : en clair, « Débutant accepté », « 3 An(s) »...
- `competence` : formulées par France Travail, pas par le recruteur.
- `mot_cle` : « IA » trouve aussi des offres où l'IA n'est qu'une ligne parmi d'autres.

La vue `ft_comptes_regions` ajoute la dimension `region` (somme des départements, via `departements_regions`), et `ft_dernier_jour` donne tous les totaux de la dernière photo, régions comprises.

## `ft_volume`

Une ligne par photo : `total_offres`, le nombre de **toutes** les offres publiées sur la même période, IA ou pas. C'est le dénominateur de la part des offres IA.

## `departements_regions`

Table fixe (`config/departements_regions.csv`) : les 101 départements et leur région. La vue `ft_comptes_regions` s'en sert pour les totaux par région.

## Les offres des labos et start-up IA (`rec_offres`, `rec_suivi`)

*Ajouté le 26/10/2026 : quand l'API France Travail était fermée, et comme Adzuna est payant, on suit les offres que les entreprises de la course à l'IA publient elles-mêmes.* Chaque nuit, Fraser lit les API publiques (gratuites, sans clé) de leurs outils de recrutement : Greenhouse, Lever, Ashby et Workable. La liste des entreprises est dans `config/recruteurs.csv`, et les compétences recherchées dans `config/competences.json`. **Ces deux fichiers sont à toi** : ajoute une entreprise ou une compétence en une ligne.

Granularité de `rec_offres` : une offre ouverte par photo. Une offre reste dans les photos tant que l'entreprise la laisse en ligne.

| Colonne | Sens | Pièges |
|---|---|---|
| `entreprise` | Nom dans `recruteurs.csv` | |
| `pays_siege` | Pays du siège (code à 2 lettres) | Pas le lieu du poste |
| `ats` | Outil de recrutement (`greenhouse`, `lever`, `lever_eu`, `ashby`, `workable`) | |
| `offre_id` | Identifiant de l'offre dans l'outil | Unique seulement à l'intérieur d'une entreprise |
| `intitule` | Titre du poste | En anglais le plus souvent |
| `equipe` | Équipe ou département | Chaque entreprise a ses propres noms |
| `lieu` | Lieu(x) du poste, séparés par « / » | Texte libre : « Paris », « Remote - EU »... |
| `en_france` | Vrai si le lieu cite la France ou une grande ville française | Un poste « Remote Europe » ouvert aux Français compte comme faux |
| `contrat`, `teletravail` | Type de contrat, télétravail | Souvent vides selon l'outil |
| `publie_le` | Date de publication donnée par l'entreprise | Certaines la remettent à jour en republiant |
| `url` | Lien vers l'offre | |
| `competences` | Compétences de `competences.json` citées dans le titre ou le texte | Une compétence « en bonus » compte autant qu'une exigée ; le texte de l'offre n'est pas gardé |

`rec_suivi` : une ligne par entreprise et par photo, avec `statut` (`OK` ou l'erreur, par exemple `HTTP 404` quand l'entreprise a changé d'outil) et `nb_offres`. C'est aussi un indicateur : le nombre d'offres ouvertes d'un labo, jour après jour, montre s'il accélère ses recrutements.

Vues : `rec_dernier_jour` (les offres ouvertes à la dernière photo) et `rec_offres_uniques` (chaque offre une fois, avec `premier_jour` et `dernier_jour` où on l'a vue).

Piège trouvé au premier essai (26/10) : « excel » seul comptait aussi le verbe anglais *to excel* (« you excel at… ») et sortait dans 28 % des offres. Le mot est maintenant cherché dans des expressions comme « Microsoft Excel ». Garde ce réflexe pour chaque compétence : un mot court ou courant donne des faux positifs.

**Entreprises retrouvées le 29/10/2026** : 9 des 11 entreprises retirées au premier essai sont revenues. Leur identifiant n'était pas faux par hasard : la plupart avaient simplement changé d'outil. Alan, Back Market et Runway sont sur Ashby (Runway sous `runway-ml`), BlaBlaCar, Contentsquare et Pigment sur Lever, Algolia sur Greenhouse, Owkin sur la version européenne de Greenhouse (`greenhouse_eu`), et Spendesk sur Teamtailor, lu par son flux RSS. Deux restent hors d'atteinte : **Google DeepMind** a quitté Greenhouse pour le site carrières de Google, et **Criteo** a son propre site. Aucun des deux n'a d'API publique.

Pour ajouter une entreprise : ouvre sa page « Carrières », clique sur une offre et regarde l'adresse. `boards.greenhouse.io/<id>` ou `job-boards.greenhouse.io/<id>` donne `greenhouse` (`job-boards.eu.greenhouse.io` donne `greenhouse_eu`), `jobs.lever.co/<id>` donne `lever` (`jobs.eu.lever.co` donne `lever_eu`), `jobs.ashbyhq.com/<id>` donne `ashby`, et `apply.workable.com/<id>` donne `workable`. Si le bas de page dit « Applicant tracking system by Teamtailor », mets `teamtailor` et l'adresse du site comme identifiant (ex. `career.spendesk.com`). Une entreprise sur un autre outil (Welcome to the Jungle, SmartRecruiters, Workday…) ne peut pas encore être suivie. Piège : un même nom peut cacher deux entreprises. L'identifiant Ashby `runway` est une start-up de planification financière, pas Runway l'IA vidéo : vérifie la description de l'entreprise dans une offre.

Piège de couverture : ce n'est **pas** le marché de l'emploi français. Ce sont les offres d'une liste choisie d'entreprises, surtout américaines, à lire comme « qui recrute dans la course à l'IA, et sur quelles compétences ».

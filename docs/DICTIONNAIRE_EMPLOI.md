# Dictionnaire de données : l'emploi (phase 1)

*Première version écrite par Claude. À toi de la compléter avec les pièges que tu trouveras dans les vraies offres.*

Source : l'API « Offres d'emploi v2 » de France Travail. Chaque nuit, une recherche par mot-clé de `config/sources.json` (section `francetravail`), limitée aux offres **publiées dans les dernières 24 h**.

## `ft_offres`

Granularité : une offre par photo. Une offre trouvée par plusieurs mots-clés n'apparaît qu'une fois (voir `mots_cles`).

| Colonne | Sens | Pièges |
|---|---|---|
| `offre_id` | Identifiant France Travail de l'offre | Une offre republiée peut réapparaître un autre jour : dédoublonne avec `ft_offres_uniques` |
| `intitule` | Titre de l'offre | Écrit librement par le recruteur (« Data Analyst H/F », « Analyste de données »…) |
| `rome_code`, `rome_libelle` | Métier dans le répertoire ROME de France Travail | Les métiers data sont éclatés entre plusieurs codes (M1403, M1805…) |
| `appellation` | Nom précis du métier dans le ROME | |
| `entreprise` | Nom de l'employeur | Souvent vide : beaucoup d'offres sont anonymes |
| `type_contrat` | `CDI`, `CDD`, `MIS` (intérim), `LIB` (libéral)… | L'alternance est un CDD : regarde aussi `alternance` |
| `experience` | `D` débutant accepté, `S` souhaitée, `E` exigée | |
| `experience_libelle` | En clair : « Débutant accepté », « 3 An(s) »… | |
| `lieu` | Lieu affiché, ex. « 75 - Paris 15e Arrondissement » | Parfois juste « France » ou une région |
| `departement` | Numéro tiré de `lieu` (ou du code postal) | Vide si le lieu est trop vague. Corse : `2A` ou `2B` |
| `secteur` | Secteur d'activité de l'employeur | |
| `salaire` | Texte libre, ex. « Annuel de 38000.0 Euros à 45000.0 Euros » | Pas un nombre : il faudra l'extraire. Souvent vide |
| `alternance` | Vrai si l'offre est en alternance | |
| `competences` | Liste des compétences saisies dans l'offre | Formulées par France Travail, pas par le recruteur : « Python » peut n'être que dans `description` |
| `origine` | `1` = déposée chez France Travail, `2` = reprise d'un site partenaire | Piège des doublons : la même annonce peut venir de plusieurs sites partenaires sous deux `offre_id` |
| `description` | Le texte complet de l'offre | C'est là qu'on cherchera Python, LLM, RAG… |
| `mots_cles` | Les mots-clés de recherche qui ont trouvé cette offre | « IA » trouve aussi des offres où l'IA n'est qu'une ligne parmi d'autres |

## `ft_volume`

Une ligne par photo : `total_offres`, le nombre de **toutes** les offres publiées sur la même période, IA ou pas. C'est le dénominateur de la part des offres IA.

## `departements_regions`

Table fixe (`config/departements_regions.csv`) : les 101 départements et leur région. Les vues `ft_dernier_jour` et `ft_offres_uniques` y ajoutent déjà la colonne `region`.

## Adzuna (`az_offres`, `az_volume`)

*Ajouté le 21/10/2026, en attendant l'accès à l'API France Travail.* Adzuna est un moteur de recherche d'emploi qui rassemble des offres de nombreux sites. Mêmes mots-clés que France Travail (section `adzuna` de `config/sources.json`), offres publiées dans les dernières 24 h, au plus 2 pages de 50 offres par mot-clé (le compte gratuit limite le nombre d'appels par jour). La source est **en veille** (`"actif": false`) tant que les identifiants `ADZUNA_APP_ID` et `ADZUNA_APP_KEY` ne sont pas dans les secrets GitHub.

Granularité de `az_offres` : une offre par photo. Vues : `az_dernier_jour` (dernière photo) et `az_offres_uniques` (chaque offre une seule fois).

| Colonne | Sens | Pièges |
|---|---|---|
| `offre_id` | Identifiant Adzuna | Une même offre publiée sur plusieurs sites peut avoir plusieurs identifiants |
| `intitule` | Titre de l'offre | |
| `date_creation` | Date de publication sur Adzuna | |
| `entreprise` | Nom affiché de l'employeur | Parfois un cabinet de recrutement, pas l'employeur réel |
| `lieu` | Lieu tel qu'affiché | |
| `region`, `departement` | 2e et 3e niveaux du découpage d'Adzuna | Les noms d'Adzuna (« Ile-de-France » sans accent) ne sont pas ceux de `departements_regions` ; `departement` est un nom, pas un numéro |
| `categorie` | Catégorie Adzuna (« Emplois Informatique »...) | Bien plus large qu'un métier ROME |
| `type_contrat`, `temps` | `permanent` / `contract`, `full_time` / `part_time` | Souvent vide |
| `salaire_min`, `salaire_max` | Salaire annuel en euros | Si `salaire_estime` est vrai, c'est une **estimation d'Adzuna**, pas le chiffre de l'offre |
| `description` | **Extrait** de l'offre (environ 500 caractères) | Ne pas compter des compétences dedans comme si c'était l'offre entière |
| `url` | Lien vers l'offre | |
| `mots_cles` | Les mots-clés qui ont trouvé l'offre | Comme France Travail : « IA » trouve aussi des offres sans lien avec l'IA |

`az_volume` : une ligne par photo avec `total_offres`, toutes les offres Adzuna publiées sur la même période (le dénominateur).

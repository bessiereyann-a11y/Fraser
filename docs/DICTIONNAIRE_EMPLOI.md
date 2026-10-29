# Dictionnaire de données : l'emploi (phase 1)

*Première version écrite par Claude. À toi de la compléter avec les pièges que tu trouveras dans les vraies offres.*

Première source (en veille) : l'API « Offres d'emploi v2 » de France Travail. Chaque nuit, une recherche par mot-clé de `config/sources.json` (section `francetravail`), limitée aux offres **publiées dans les dernières 24 h**.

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

## Les offres des labos et start-up IA (`rec_offres`, `rec_suivi`)

*Ajouté le 26/10/2026 : comme l'API France Travail est fermée et qu'Adzuna est payant, on suit les offres que les entreprises de la course à l'IA publient elles-mêmes.* Chaque nuit, Fraser lit les API publiques (gratuites, sans clé) de leurs outils de recrutement : Greenhouse, Lever, Ashby et Workable. La liste des entreprises est dans `config/recruteurs.csv`, et les compétences recherchées dans `config/competences.json`. **Ces deux fichiers sont à toi** : ajoute une entreprise ou une compétence en une ligne.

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

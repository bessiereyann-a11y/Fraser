# Dictionnaire de données : Daily Papers, LMArena et labos regroupés

*Ajouté le 21/10/2026 par Claude. À compléter avec les pièges que tu trouveras.*

## `hf_papiers` (Hugging Face Daily Papers)

Les articles IA mis en avant chaque jour par la communauté Hugging Face (environ 10 à 50 par jour). Chaque nuit, on photographie la liste **de la veille** (celle du jour se remplit encore).

| Colonne | Sens | Pièges |
|---|---|---|
| `jour_papiers` | Jour de la liste Daily Papers | C'est la veille de `jour` |
| `rang` | Ordre dans la liste du jour | Ordre d'affichage, pas un classement par votes |
| `arxiv_id` | Identifiant arXiv | Se relie à `arxiv_articles` et `openalex_articles` |
| `titre` | Titre de l'article | |
| `votes` | Votes (« upvotes ») au moment de la photo | **Continuent de monter** après la photo : compare des articles du même jour |
| `nb_commentaires`, `nb_auteurs` | | |
| `publie_le` | Date de publication sur arXiv | |
| `organisation` | Organisation déclarée sur Hugging Face | Souvent vide |
| `depot_github`, `etoiles_github` | Code associé à l'article | Souvent vide |
| `mots_cles_ia` | Mots-clés extraits automatiquement par Hugging Face | Générés par une IA, pas par les auteurs |

Vue `hf_papiers_uniques` : chaque article une seule fois, avec ses votes les plus récents.

## `lmarena` (classement des chatbots)

Sur LMArena, des internautes comparent deux réponses anonymes et votent pour la meilleure ; un score de type Elo (comme aux échecs) en sort. On photographie chaque jour le classement le plus récent publié par LMArena.

| Colonne | Sens | Pièges |
|---|---|---|
| `modele` | Nom du modèle (`claude-opus-5`...) | Noms propres à LMArena, différents de ceux de Hugging Face |
| `organisation` | Entreprise derrière le modèle | |
| `licence` | `Proprietary` (fermé) ou licence ouverte | |
| `categorie` | Classement concerné : `overall` (général), `coding`... | **Toujours filtrer sur une catégorie** : un modèle a une ligne par catégorie |
| `rang` | Rang publié par LMArena | Deux modèles peuvent partager un rang (scores trop proches) |
| `score` | Score Elo | N'a de sens que comparé aux autres scores du même classement |
| `score_bas`, `score_haut` | Intervalle de confiance à 95 % | Si deux intervalles se chevauchent, on ne peut pas dire lequel est devant |
| `nb_votes` | Votes reçus | Peu de votes = score fragile |
| `publie_le` | Date de publication du classement | LMArena ne republie pas tous les jours : deux photos peuvent être identiques |

Vue `lmarena_dernier_jour` : la dernière photo.

## `labos` et les labos regroupés

`labos` est une table **remplie à la main** dans `config/labos.csv` : un compte Hugging Face → son labo d'origine. C'est ton idée de l'exercice 7 : `meta-llama`, `facebook` et `FacebookAI` sont tous Meta.

| Colonne | Sens |
|---|---|
| `compte` | Préfixe de l'identifiant du modèle (colonne `auteur` de `hf_modeles`) |
| `labo` | Labo d'origine des modèles. Pour les comptes gérés par Hugging Face mais créés ailleurs (`google-bert`, `openai-community`), on garde le **créateur** (Google, OpenAI) |
| `pays` | Pays du siège (code à 2 lettres), vide si incertain |
| `genre` | `createur` (fabrique ses modèles), `reconditionneur` (republie les modèles des autres en versions compressées ou converties : unsloth, bartowski, Comfy-Org...), `particulier`, `test`. Un labo n'a qu'un genre : un compte reconditionneur d'un grand labo prend un nom à part (ex. « Xenova (Hugging Face) ») |

Vues : `hf_modeles_labos` (chaque modèle de la dernière photo avec son labo ; un compte inconnu garde son nom et le genre `inconnu`) et `hf_labos_regroupes` (le classement par labo).

**Comment la compléter** : `uv run fraser labos` affiche la part des téléchargements dont on connaît le labo, et les comptes inconnus les plus téléchargés avec leur lien. Ajoute une ligne par compte dans `config/labos.csv`. Une vingtaine de comptes suffisent à couvrir plus de 80 % des téléchargements : inutile de tout classer.

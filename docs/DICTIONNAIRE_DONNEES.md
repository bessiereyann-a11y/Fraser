# Dictionnaire de données (phase 0)

*Première version écrite par Claude. À toi de la compléter (voir [EXERCICES_PHASE_0.md](EXERCICES_PHASE_0.md)) : c'est la « préparation des données pour les IA », la compétence qui prend de la valeur.*

Règle commune : `jour` est la date de la photo (UTC). Une ligne = un objet **tel qu'il était ce jour-là**.

## `hf_modeles` (Hugging Face)

Granularité : un modèle par jour. Seuls les modèles présents dans les 500 en tendance ou les 1 000 plus téléchargés sont photographiés.

| Colonne | Sens | Pièges |
|---|---|---|
| `modele` | Identifiant, ex. `deepseek-ai/DeepSeek-V3` | Un modèle peut être renommé |
| `auteur` | Compte qui publie (préfixe de l'identifiant) | Vide pour quelques très vieux modèles (`gpt2`). Un même labo a parfois plusieurs comptes (`meta-llama`, `facebook`) |
| `telechargements_30j` | Téléchargements des **30 derniers jours** | **Pas cumulatif** : ne jamais additionner deux jours. Gonflé par les robots et les tests automatiques |
| `likes` | Cœurs donnés par les utilisateurs | Cumulatif : la différence entre deux jours = likes gagnés |
| `score_tendance` | Score de tendance calculé par Hugging Face | Formule non publiée : sert à classer, pas à calculer |
| `tache` | Type de modèle (`text-generation`, `image-text-to-text`…) | Renseigné par l'auteur, parfois vide |
| `bibliotheque` | Outil pour l'utiliser (`transformers`, `gguf`…) | |
| `cree_le` | Date de création du dépôt | |
| `rang_tendance`, `rang_telechargements` | Place dans chaque classement (1 = premier) | Vide si absent de ce classement |

## `arxiv_articles` (arXiv)

Granularité : un article par jour d'annonce, lu dans le flux RSS officiel d'arXiv.

| Colonne | Sens | Pièges |
|---|---|---|
| `jour_annonce` | Jour où arXiv a annoncé l'article | Aucune annonce le samedi et le dimanche : compare des semaines, pas des jours |
| `arxiv_id` | Identifiant sans version, ex. `2610.12345` | |
| `titre` | Titre de l'article | |
| `type_annonce` | `new` (nouveau), `cross` (d'un autre domaine, classé aussi en IA), `replace` / `replace-cross` (nouvelle version) | **Ne compter que `new` et `cross`** pour mesurer les nouveautés |
| `categories` | Toutes ses catégories | Un article compte dans plusieurs catégories (même hors IA, ex. `cs.DB`) : attention aux doublons quand on additionne |
| `nb_auteurs` | Nombre d'auteurs | Compté à partir des virgules de la liste : un nom contenant une virgule fausse le chiffre |

## `github_depots` (GitHub)

Granularité : un dépôt par jour. Trouvé par au moins une des recherches de `config/sources.json`.

| Colonne | Sens | Pièges |
|---|---|---|
| `depot` | `propriétaire/nom` | |
| `etoiles` | Nombre d'étoiles | Cumulatif. Peut être acheté ou gonflé par des campagnes |
| `forks` | Copies du projet | |
| `langage` | Langage principal | |
| `sujets` | Étiquettes du projet (`llm`, `rag`…) | Choisies par l'auteur |
| `requetes` | Les recherches de Fraser qui l'ont trouvé (`top:llm`, `nouveaux:ai-agents`…) | Un projet qui sort du top 100 disparaît de la photo : un trou n'est pas une baisse |

## Vues prêtes à l'emploi

`hf_dernier_jour`, `hf_labos`, `arxiv_par_jour`, `github_dernier_jour` : voir `src/fraser/storage/sql/01_vues.sql`.

## Pièges trouvés par Yann

- 17/10 : 57 des 500 modèles en tendance (11 %) ont `tache` vide. Les signaler dans tout classement par tâche.
- 17/10 : `rang_tendance` est une place (ordinale) : ne jamais en faire une moyenne. Comparer avec `score_tendance`.
- 17/10 : l'auteur n'est pas toujours le labo d'origine (ex. `abenzerps/Qwen-Image…` est une copie modifiée d'un modèle Qwen).

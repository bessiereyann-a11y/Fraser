# Fraser : la course à l'IA en direct

Fraser montre **qui mène la révolution IA cette semaine** : les modèles open source qui montent en flèche, les labos qui dominent, les projets qui explosent sur GitHub, et le rythme des publications scientifiques.

> Phase 0 (octobre 2026) : collecte automatique chaque nuit et premiers classements en ligne de commande. Les pays, les labos des articles et l'emploi IA en France arrivent en phase 1, le brief du lundi écrit par l'IA en phase 2.

## Démarrage

```bash
uv sync                  # installe les dépendances
uv run pytest            # tous les tests doivent être verts
uv run fraser verifier   # teste l'accès aux sources depuis ta machine
git pull                 # récupère les photos prises chaque nuit par GitHub
uv run fraser podium     # les classements de la course
uv run fraser emploi     # qui recrute dans la course à l'IA, et quelles compétences
uv run fraser semaine    # le récap de la semaine, en Markdown (GitHub l'écrit chaque lundi dans rapports/)
uv run fraser labos      # les comptes Hugging Face à classer dans config/labos.csv
uv run fraser sql "SELECT tache, count(*) FROM hf_dernier_jour GROUP BY tache ORDER BY 2 DESC"
uv run fraser sql requetes/exercice_06.sql   # ou une requête rangée dans un fichier (voir requetes/README.md)
```

`uv run fraser collecter` prend une photo à la main (inutile au quotidien : GitHub le fait chaque nuit).

## L'idée clé : on construit l'historique

Les API ne donnent que l'état **d'aujourd'hui**. Sur Hugging Face, par exemple, les téléchargements sont un total sur les 30 derniers jours : impossible de savoir ce qu'ils étaient il y a un mois. Fraser prend donc une **photo** de chaque source tous les jours et la garde dans `donnees/photos/` :

```
donnees/photos/huggingface/2026-10-17.jsonl.gz
donnees/photos/arxiv/2026-10-17.jsonl.gz
donnees/photos/github/2026-10-17.jsonl.gz
```

Plus la collecte tourne longtemps, plus les tendances deviennent riches. DuckDB lit ces fichiers directement : il n'y a pas de base à reconstruire.

## Les sources

| Source | Ce qu'on photographie | Table SQL |
|---|---|---|
| [Hugging Face Hub](https://huggingface.co/models) | Les 500 modèles en tendance et les 1 000 plus téléchargés | `hf_modeles` |
| [Hugging Face Daily Papers](https://huggingface.co/papers) | Les articles IA mis en avant la veille par la communauté, avec leurs votes | `hf_papiers` |
| [LMArena](https://lmarena.ai) | Le classement des chatbots par votes à l'aveugle (jeu de données ouvert sur Hugging Face) | `lmarena` |
| [arXiv](https://arxiv.org) | Tous les articles annoncés du jour en IA (cs.AI, cs.LG, cs.CL, cs.CV), via le flux RSS | `arxiv_articles` |
| [GitHub](https://github.com/topics/llm) | Les 100 projets les plus étoilés et les 100 nouveaux de chaque sujet IA | `github_depots` |
| [OpenAlex](https://openalex.org) | Les pays et les labos des auteurs des articles arXiv annoncés il y a 4 à 14 jours | `openalex_articles` |
| [France Travail](https://francetravail.io/data/api/offres-emploi) | Le nombre d'offres IA et data publiées en 24 h, par métier, région, contrat, compétence... (jamais les offres elles-mêmes, accord France Travail), et le total de toutes les offres | `ft_comptes`, `ft_volume` |
| Greenhouse, Lever, Ashby, Workable | Les offres ouvertes des labos et start-up IA de `config/recruteurs.csv`, avec les compétences de `config/competences.json` qu'elles citent | `rec_offres`, `rec_suivi` |

Réglages dans `config/sources.json`. Le détail des colonnes et leurs pièges : [docs/DICTIONNAIRE_DONNEES.md](docs/DICTIONNAIRE_DONNEES.md), [docs/DICTIONNAIRE_OPENALEX.md](docs/DICTIONNAIRE_OPENALEX.md), [docs/DICTIONNAIRE_CLASSEMENTS.md](docs/DICTIONNAIRE_CLASSEMENTS.md) (Daily Papers, LMArena, labos regroupés) et, pour l'emploi, [docs/DICTIONNAIRE_EMPLOI.md](docs/DICTIONNAIRE_EMPLOI.md).

L'API « Offres d'emploi » de France Travail n'est accessible que sur demande : l'accès a été accordé le 06/11/2026 pour un usage précis (ticket INC2761243). Fraser ne publie donc que des totaux, jamais les offres, et tout changement d'usage doit être signalé à France Travail avant. Pour la remettre en veille : `"actif": false` dans `config/sources.json`.

Les offres complètes (tous les champs, pour les analyses futures) ne sont jamais dans ce dépôt : la collecte de nuit les range dans le dépôt **privé** `fraser-donnees`, 12 mois au plus, sans historique git. Il faut pour cela le secret GitHub `FRASER_DONNEES_TOKEN` (clé d'accès limitée à ce dépôt privé, droit « Contents : Read and write »). Sur ta machine, `git clone https://github.com/bessiereyann-a11y/fraser-donnees data/brut` te les rapatrie : `data/` est ignoré par git, rien ne repart dans le dépôt public.

France Travail demande des identifiants (gratuits, sur francetravail.io) : `FRANCE_TRAVAIL_ID` et `FRANCE_TRAVAIL_SECRET`, dans `.env` sur ta machine et dans les secrets GitHub pour la collecte de nuit.

## Architecture

```
config/sources.json      ce qu'on collecte
src/fraser/
  sources/               un fichier par API : récupérer (réseau) puis normaliser (sans réseau)
  photos.py              écrire et lire les photos quotidiennes
  collecte.py            la photo du jour ; une source en panne ne bloque pas les autres
  storage/               DuckDB : les tables et vues SQL au-dessus des photos
  core/                  le cerveau : les classements, sans aucune interface
  cli.py                 la ligne de commande (première interface)
.github/workflows/       la collecte de chaque nuit et les tests automatiques
tests/                   tests sans réseau, sur de vraies formes de réponses d'API
docs/                    dictionnaire de données et exercices
```

Règle d'or : toute l'intelligence vit dans `core/`. La ligne de commande, puis Streamlit, puis le site et l'app ne sont que des écrans branchés dessus.

## Automatisation

- **Collecte quotidienne** (`.github/workflows/collecte.yml`) : chaque nuit à 4 h 17 UTC, GitHub lance `fraser collecter` et enregistre les photos dans le dépôt. Filet de sécurité à 14 h 17 UTC : `fraser collecter --manquantes` ne refait que les photos absentes du jour (GitHub lance parfois la nuit avec des heures de retard, et un jour raté laisse un trou définitif). Le lundi, il écrit aussi le récap de la semaine dans `rapports/`. Lancement manuel possible depuis l'onglet *Actions* → *Collecte quotidienne* → *Run workflow*.
- **Tests** (`.github/workflows/tests.yml`) : à chaque modification, lint, tests et une vraie collecte d'essai.

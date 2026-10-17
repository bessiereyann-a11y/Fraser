# Tes exercices de la phase 0

L'objectif : que tu connaisses ces données mieux que l'IA, pour pouvoir la contrôler ensuite. Fais chaque requête **seul d'abord**, devine l'ordre de grandeur avant de lancer, puis compare avec une IA si tu veux.

## 1. Installer et récupérer les photos (15 min)

```bash
git clone https://github.com/bessiereyann-a11y/fraser.git
cd fraser
uv sync
uv run pytest
uv run fraser verifier
```

Chaque matin, `git pull` récupère la photo de la nuit.

## 2. Explorer en SQL (1 h)

Avec `uv run fraser sql "..."` :

1. Combien de modèles différents dans la dernière photo Hugging Face ?
2. Quelles sont les 10 tâches (`tache`) les plus représentées parmi les modèles en tendance ?
3. Quelle bibliothèque domine parmi les 100 modèles les plus téléchargés ?
4. Combien de modèles en tendance ont été créés il y a moins de 30 jours ? Qu'est-ce que ça dit de la vitesse de la course ?
5. Combien de nouveaux articles arXiv par catégorie ? Combien d'articles ont **plusieurs** catégories IA ? Pourquoi la somme par catégorie dépasse-t-elle le nombre d'articles ?
6. Quel langage domine parmi les projets GitHub « nouveaux » ? (indice : `list_contains(requetes, ...)` ou `unnest(requetes)`)

## 3. Chasser les pièges (1 h)

7. Trouve un labo qui publie sous plusieurs comptes Hugging Face.
8. Pourquoi additionner `telechargements_30j` sur 7 jours de photos donne-t-il un chiffre faux ? Écris la bonne façon de comparer deux semaines.
9. Repère un projet GitHub dont les étoiles semblent anormales (beaucoup d'étoiles, très peu de forks).

Note chaque piège trouvé dans `docs/DICTIONNAIRE_DONNEES.md` : c'est ta contribution.

## 4. Préparer la phase 1 (15 min)

- Crée ton compte développeur sur [francetravail.io](https://francetravail.io) et demande l'accès à l'API « Offres d'emploi ».
- Note 5 questions que tu aimerais que Fraser réponde chaque lundi (ex. « Quel pays a publié le plus de modèles en tendance ce mois-ci ? »). Elles deviendront tes premières métriques.

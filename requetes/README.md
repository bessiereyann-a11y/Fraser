# Mes requêtes SQL

Chaque question posée aux données a son fichier `.sql` ici. Une requête qui marche ne se perd plus : elle est relue, relancée et envoyée sur GitHub. C'est aussi ici que vivront le SQL de référence des métriques (phase 1).

## Lancer une requête

Depuis le dossier Fraser :

```bash
uv run fraser sql requetes/exercice_06.sql
```

## Règles de la maison

- **Un fichier par question**, nommé clairement : `exercice_06.sql`, plus tard `metrique_01_part_pays.sql`.
- **En-tête en commentaire** (`--`) : la question, ton pari, puis le résultat obtenu et la date. Copie `_modele.sql` pour démarrer.
- **Enregistrer (Cmd + S) avant de lancer**, sinon c'est l'ancienne version qui tourne.
- Quand la requête est juste : `git add requetes/`, `git commit -m "…"`, `git push`.

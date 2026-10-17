# Dictionnaire de données : OpenAlex (phase 1)

*Première version écrite par Claude. À toi de la compléter avec les pièges que tu trouveras.*

Source : [OpenAlex](https://openalex.org), base ouverte des publications scientifiques. arXiv ne dit ni d'où viennent les auteurs ni pour quel labo ils travaillent : OpenAlex le dit. Chaque nuit, on lui demande les articles arXiv annoncés **il y a 4 à 14 jours** (OpenAlex met quelques jours à les indexer), sauf ceux qu'il a déjà renseignés.

## `openalex_articles`

Granularité : un article arXiv par photo.

| Colonne | Sens | Pièges |
|---|---|---|
| `arxiv_id` | Identifiant arXiv, pour la jointure avec `arxiv_articles` | |
| `trouve` | Vrai si OpenAlex connaît déjà l'article | Faux = on réessaiera les jours suivants |
| `openalex_id` | Identifiant OpenAlex, ex. `https://openalex.org/W4400000001` | |
| `pays` | Codes pays (ISO, 2 lettres) des auteurs : `US`, `CN`, `FR`… | Souvent **vide** les premiers jours : OpenAlex ajoute les affiliations plus tard |
| `institutions` | Liste d'objets `{nom, pays, type, ror}` : universités, labos d'entreprise… | `type` vaut `education`, `company`, `government`… Un même labo peut avoir plusieurs noms |

## Vues

- `openalex_articles_uniques` : chaque article trouvé une seule fois, avec son `jour_annonce` arXiv.
- `openalex_pays` : une ligne par article et par pays. Un article franco-américain compte une fois pour chaque pays.
- `openalex_institutions` : une ligne par article et par institution (`unnest` de la liste).

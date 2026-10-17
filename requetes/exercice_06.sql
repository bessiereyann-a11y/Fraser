-- Question : 6. Quel langage domine parmi les projets GitHub « nouveaux » ?
--              (indice : `list_contains(requetes, ...)`ou `unnest(requetes)`)

-- Mon pari avant de lancer : Python

-- Résultat obtenu (date de la photo) :
--  Python 185, TypeScript 56, JavaScript 45, NULL 34

-- Ce que ça m'apprend / pièges :
--  La colonne requetes est une liste, qu’on interroge avec list_contains, et non avec =
--  OR relie des conditions complètes : un list_contains(...) par étiquette, jamais 'a' OR 'b'.
--  Additionner les sous-totaux des étiquettes donne 208 au lieu de 185, parce qu’un projet peut porter plusieurs étiquettes.

SELECT
    langage,
    count(*) as nb
FROM github_dernier_jour
WHERE list_contains(requetes, 'nouveaux:llm')
    or list_contains(requetes, 'nouveaux:generative-ai')
    or list_contains(requetes, 'nouveaux:ai-agents')
    or list_contains(requetes, 'nouveaux:machine-learning')
    or list_contains(requetes, 'nouveaux:deep-learning')
GROUP BY langage
ORDER BY nb desc

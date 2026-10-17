-- Question : Trouve un labo qui publie sous plusieurs comptes Hugging Face.

-- Mon pari avant de lancer : meta

-- Résultat obtenu (photo du 2026-10-17) :
--      meta-models, meta-llama

-- Ce que ça m'apprend / pièges :
-- les auteurs qui ont changés de nom ne peuvent pas etre relié autrement que par le savoir
-- ex: Facebook et Meta.
-- Hugging Face a créé des comptes au nom de labos pour y ranger leurs anciens modeles
-- (vérifié sur huggingface.co : openai-community et google-bert gérés par l'équipe Transformers de HF)
-- d'autres comptes republient les modèles des autres en version compressée
-- (unsloth, bartowski) : un nom de modèle commun ne prouve pas le propriétaire
-- solution : une table de correspondance compte -> labo, remplie à la main


select
    auteur,
    count(*) as nb_modeles
from hf_dernier_jour
where auteur ilike '%meta%'
group by auteur
order by nb_modeles desc

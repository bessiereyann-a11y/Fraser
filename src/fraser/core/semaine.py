"""Le récap de la semaine : les classements du moment, en Markdown, sans aucune IA.

C'est le brouillon du brief du lundi (phase 2) : ici, chaque chiffre sort directement d'une
requête SQL. GitHub l'écrit chaque lundi dans rapports/ ; on peut le coller sur LinkedIn.
"""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from fraser.core import classements as c
from fraser.core import emploi as e

PAS_ENCORE = "_Pas encore assez de photos pour ce classement._"


def lundi(jour: date | None = None) -> date:
    jour = jour or datetime.now(UTC).date()
    return jour - timedelta(days=jour.weekday())


def fichier_du_lundi(dossier: Path, jour: date | None = None) -> Path:
    return dossier / f"semaine-{lundi(jour).isoformat()}.md"


def _nombre(n: float | None) -> str:
    return "n/a" if n is None else f"{n:,.0f}".replace(",", " ")


def _tableau(entetes: list[str], lignes: list[list]) -> str:
    if not lignes:
        return PAS_ENCORE
    texte = ["| " + " | ".join(entetes) + " |", "|" + "---|" * len(entetes)]
    for ligne in lignes:
        cellules = ("" if v is None else str(v).replace("|", "/") for v in ligne)
        texte.append("| " + " | ".join(cellules) + " |")
    return "\n".join(texte)


def _evolution(avant: int, apres: int) -> str:
    if not avant:
        return ""
    return f" ({(apres - avant) / avant:+.0%} par rapport aux 7 jours précédents)"


def rediger(con: duckdb.DuckDBPyConnection, categorie_arene: str = "overall", n: int = 5) -> str:
    historique = c.jours_photographies(con)
    dernier = con.execute("SELECT max(jour) FROM hf_modeles").fetchone()[0]
    parties = [
        f"# La course à l'IA, semaine du {lundi().strftime('%d/%m/%Y')}",
        (
            f"*Récap automatique de Fraser, photos jusqu'au {dernier or 'n/a'}. Aucun texte "
            "écrit par une IA : chaque chiffre sort d'une requête SQL.*"
        ),
        "Historique : " + ", ".join(f"{t} {j} jour(s)" for t, j in historique.items()),
    ]

    parties += [
        "## 🏆 Les modèles en tendance sur Hugging Face",
        _tableau(
            ["#", "Modèle", "Tâche", "Téléchargements (30 j)"],
            [
                [i, f"`{m}`", t, _nombre(d)]
                for i, (m, t, _s, d, _l) in enumerate(c.podium_modeles(con, n), 1)
            ],
        ),
        "## 🧪 Les labos les plus téléchargés (30 jours, comptes regroupés)",
        _tableau(
            ["#", "Labo", "Pays", "Téléchargements (30 j)"],
            [
                [i, labo, pays, _nombre(d)]
                for i, (labo, pays, _g, _nb, d) in enumerate(c.labos_regroupes(con, n), 1)
            ],
        ),
    ]

    for mesure, titre, unite in (
        ("etoiles", "## ⭐ Les projets GitHub qui gagnent le plus d'étoiles (7 jours)", "étoiles"),
        ("likes", "## ❤️ Les modèles qui gagnent le plus de likes (7 jours)", "likes"),
    ):
        prog = c.progression(con, mesure, jours=7, n=n)
        parties += [
            titre,
            _tableau(
                ["#", "Nom", f"Gain ({unite})", "Période"],
                [
                    [i, f"`{p.nom}`", f"+{_nombre(p.gain)}", f"{p.depuis} → {p.jusqu_a}"]
                    for i, p in enumerate(prog, 1)
                ],
            ),
        ]

    parties += [
        "## 🥊 Le classement des chatbots (LMArena)",
        _tableau(
            ["Rang", "Modèle", "Organisation", "Score", "Votes"],
            [
                [r, m, o, f"{s:.0f}" if s is not None else None, _nombre(v)]
                for r, m, o, s, v, _p in c.arene(con, categorie_arene, n)
            ],
        ),
        "## 📰 Les articles les plus votés (Hugging Face Daily Papers, 7 jours)",
        _tableau(
            ["Votes", "Article"],
            [
                [v, f"[{t}](https://arxiv.org/abs/{a})"]
                for a, t, v, _j in c.papiers_populaires(con, 7, n)
            ],
        ),
    ]

    semaines = dict(c.articles_par_semaine(con))
    arxiv = PAS_ENCORE
    if 0 in semaines:
        arxiv = (
            f"**{_nombre(semaines[0])}** nouveaux articles IA sur arXiv en 7 jours"
            + _evolution(semaines.get(1, 0), semaines[0])
            + "."
        )
    parties += ["## 📄 Le rythme de la recherche", arxiv]

    parties += [
        "## 🌍 Les pays qui signent le plus d'articles IA (30 jours, OpenAlex)",
        _tableau(
            ["Pays", "Articles"], [[p, _nombre(nb)] for p, nb in c.pays_qui_publient(con, 30, n)]
        ),
    ]

    r = e.resume_recrutement(con)
    if r is None:
        parties += ["## 💼 Qui recrute dans la course à l'IA", PAS_ENCORE]
    else:
        parties += [
            "## 💼 Qui recrute dans la course à l'IA",
            (
                f"**{_nombre(r.nb_offres)}** offres ouvertes chez {r.nb_entreprises} labos et "
                f"start-up IA, dont **{_nombre(r.nb_en_france)}** en France "
                f"({_nombre(r.nb_nouvelles_7j)} nouvelles en 7 jours)."
            ),
            _tableau(
                ["Entreprise", "Offres", "Dont en France"],
                [[ent, nb, fr] for ent, nb, fr in e.recrutement_par_entreprise(con, n)],
            ),
            "Compétences les plus demandées :",
            _tableau(
                ["Compétence", "Offres", "Part"],
                [[c, nb, f"{p:.0%}"] for c, nb, p in e.competences_demandees(con, n)],
            ),
        ]

    return "\n\n".join(parties) + "\n"

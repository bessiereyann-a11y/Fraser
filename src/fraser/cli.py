"""Ligne de commande de Fraser (phase 0). Lance `uv run fraser --help`."""

import argparse
import sys
from pathlib import Path

from fraser.config import charger_config

# Même liste que fraser.collecte.SOURCES (recopiée pour ne pas tout importer au démarrage)
SOURCES = [
    "huggingface",
    "hf_papiers",
    "arxiv",
    "github",
    "lmarena",
    "openalex",
    "francetravail",
    "francetravail_total",
    "recrutement",
]

RIEN_DE_NOUVEAU = {
    "arxiv": "normal le week-end",
    "openalex": "normal tant qu'aucun article arXiv n'a 4 jours",
    "hf_papiers": "peu d'articles mis en avant certains week-ends",
}


def _nombre(n: float | None) -> str:
    return "n/a" if n is None else f"{n:,.0f}".replace(",", " ")


def cmd_verifier(_args) -> int:
    from fraser.sources.verification import IGNORE, verifier_sources

    print("Vérification des sources depuis cette machine :")
    resultats = verifier_sources()
    for nom, etat in resultats.items():
        ignore = etat.startswith(IGNORE)
        print(f"  {'✅' if etat == 'OK' else '➖' if ignore else '❌'} {nom} : {etat}")
    return 0 if all(e == "OK" or e.startswith(IGNORE) for e in resultats.values()) else 1


def cmd_collecter(args) -> int:
    from fraser.collecte import aujourd_hui, collecter

    cfg = charger_config()
    print(f"Photo du {aujourd_hui().isoformat()} :")
    bilan = collecter(cfg, args.sources or None, manquantes=args.manquantes)
    for nom, resultat in bilan.items():
        if resultat == "déjà faite":
            print(f"  ✔️  {nom} : déjà photographiée aujourd'hui")
        elif resultat == "en veille":
            print(f"  💤 {nom} : en veille (voir config/sources.json)")
        elif resultat == 0:
            print(f"  ➖ {nom} : rien de nouveau aujourd'hui ({RIEN_DE_NOUVEAU.get(nom, '?')})")
        elif isinstance(resultat, int):
            print(f"  ✅ {nom} : {_nombre(resultat)} lignes")
        else:
            print(f"  ❌ {nom} : {resultat}")
    print(f"Photos dans {cfg.dossier_photos}")
    return (
        0
        if all(isinstance(r, int) or r in ("en veille", "déjà faite") for r in bilan.values())
        else 1
    )


def cmd_podium(args) -> int:
    from fraser.core import classements as c
    from fraser.storage.db import connecter

    with connecter(charger_config().dossier_photos) as con:
        historique = c.jours_photographies(con)
        print("Historique : " + ", ".join(f"{t} {n} jour(s)" for t, n in historique.items()))

        print("\n🏆 Modèles les plus en vogue sur Hugging Face")
        for i, (modele, tache, _score, telech, likes) in enumerate(c.podium_modeles(con), 1):
            print(f"  {i:>2}. {modele:<45} {tache or '':<22} {_nombre(telech):>12} télécharg./30 j")

        couverture = c.couverture_labos(con)
        print(
            "\n🧪 Labos les plus téléchargés (30 derniers jours, comptes regroupés"
            + ("" if couverture is None else f", labo connu pour {couverture:.0%} des téléch.")
            + ")"
        )
        for labo, pays, genre, nb_comptes, telech in c.labos_regroupes(con):
            comptes = f"{nb_comptes} comptes" if nb_comptes > 1 else ""
            print(f"  {labo:<36} {pays or '':<3} {genre:<12} {comptes:<10} {_nombre(telech):>14}")

        print("\n🥊 Classement des chatbots LMArena (votes à l'aveugle)")
        cat = charger_config().sources()["lmarena"]["categorie_principale"]
        arene = c.arene(con, cat)
        if not arene:
            print("  (pas encore de photo LMArena)")
        for rang, modele, orga, score, votes, publie in arene:
            print(f"  {rang or '':>3}. {modele:<40} {orga or '':<14} {score:>7.1f}  ({publie})")

        print("\n📰 Articles les plus votés sur Hugging Face Daily Papers (7 jours)")
        papiers = c.papiers_populaires(con)
        if not papiers:
            print("  (pas encore de photo Daily Papers)")
        for arxiv_id, titre, votes, jour in papiers:
            print(f"  {votes or 0:>4} votes  {arxiv_id:<11} {(titre or '')[:70]}")

        for mesure, titre in (
            ("etoiles", "⭐ Projets GitHub qui gagnent le plus d'étoiles"),
            ("likes", "❤️  Modèles qui gagnent le plus de likes"),
        ):
            prog = c.progression(con, mesure, jours=args.jours)
            print(f"\n{titre} en {args.jours} jours")
            if not prog:
                print("  (il faut au moins deux jours de photos)")
            for p in prog:
                print(f"  {p.nom:<45} +{_nombre(p.gain)}  ({p.depuis} → {p.jusqu_a})")

        print("\n🌍 Pays qui signent le plus d'articles IA (30 derniers jours, OpenAlex)")
        pays = c.pays_qui_publient(con)
        if not pays:
            print("  (pas encore de données : OpenAlex renseigne les articles après 4 jours)")
        for code, nb in pays:
            print(f"  {code:<6} {nb:>6} articles")

        print("\n🏛️  Labos et universités qui signent le plus d'articles IA (30 derniers jours)")
        for nom, code, type_, nb in c.labos_qui_publient(con):
            print(f"  {nom or '?':<55} {code or '':<4} {type_ or '':<12} {nb:>5}")

        print("\n📄 Nouveaux articles annoncés sur arXiv (par catégorie)")
        for jour, categorie, nb in c.volume_arxiv(con)[:12]:
            print(f"  {jour}  {categorie or '?':<10} {nb:>5}")
    return 0


def cmd_emploi(args) -> int:
    from fraser.core import emploi as e
    from fraser.storage.db import connecter

    with connecter(charger_config().dossier_photos) as con:
        r = e.resume_recrutement(con)
        if r is None:
            print("Aucune photo des offres des labos IA pour l'instant.")
        else:
            print(
                f"💼 Offres ouvertes le {r.jour} chez {r.nb_entreprises} labos et start-up IA : "
                f"{_nombre(r.nb_offres)}, dont {_nombre(r.nb_en_france)} en France "
                f"({_nombre(r.nb_nouvelles_7j)} nouvelles en 7 jours)"
            )
            print("\nQui recrute le plus (offres ouvertes, dont en France)")
            for entreprise, nb, fr in e.recrutement_par_entreprise(con, args.n):
                print(f"  {entreprise:<30} {nb:>5}  {fr:>5}")
            for en_france, titre in ((False, "partout"), (True, "en France")):
                print(f"\nCompétences les plus demandées ({titre})")
                for competence, nb, part in e.competences_demandees(con, args.n, en_france):
                    print(f"  {competence:<28} {nb:>5}  {part:>6.1%} des offres")
            injoignables = e.entreprises_injoignables(con)
            if injoignables:
                print("\n⚠️  Entreprises injoignables (à corriger dans config/recruteurs.csv)")
                for entreprise, ats, ident, statut in injoignables:
                    print(f"  {entreprise:<30} {ats:<10} {ident:<20} {statut}")

        ft = e.resume(con)
        if ft is None:
            print("\nFrance Travail : en veille (accès à l'API Offres d'emploi fermé).")
            return 0
        part = "" if ft.part_ia is None else f", soit {ft.part_ia:.2%} des offres"
        print(
            f"\n💼 France Travail, offres IA et data du {ft.jour} : {_nombre(ft.nb_offres_ia)}{part}"
        )
        for par, titre in (
            ("metier", "Métiers"),
            ("region", "Régions"),
            ("contrat", "Contrats"),
            ("experience", "Expérience demandée"),
            ("competence", "Compétences demandées"),
            ("mot_cle", "Mots-clés qui trouvent le plus d'offres"),
        ):
            print(f"\n{titre}")
            for valeur, nb in e.repartition(con, par, n=args.n):
                print(f"  {valeur:<55} {nb:>5}")
    return 0


def cmd_labos(args) -> int:
    from fraser.core import classements as c
    from fraser.storage.db import FICHIER_LABOS, connecter

    with connecter(charger_config().dossier_photos) as con:
        couverture = c.couverture_labos(con)
        if couverture is None:
            print("Pas encore de photo Hugging Face.")
            return 0
        print(f"Labo connu pour {couverture:.1%} des téléchargements de la dernière photo.")
        a_classer = c.comptes_a_classer(con, args.n)
        if not a_classer:
            print("Tous les comptes sont classés 🎉")
            return 0
        print(f"\nComptes à ajouter dans {FICHIER_LABOS.name} (les plus téléchargés d'abord) :")
        for compte, nb, telech in a_classer:
            print(f"  {compte:<35} {nb:>4} modèles {_nombre(telech):>14}   huggingface.co/{compte}")
    return 0


def cmd_semaine(args) -> int:
    from fraser.core.semaine import fichier_du_lundi, rediger
    from fraser.storage.db import connecter

    cfg = charger_config()
    with connecter(cfg.dossier_photos) as con:
        texte = rediger(con, cfg.sources()["lmarena"]["categorie_principale"])
    if args.ecrire:
        fichier = fichier_du_lundi(cfg.dossier_rapports)
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(texte, encoding="utf-8")
        print(f"Récap écrit dans {fichier}")
    else:
        print(texte)
    return 0


def lire_requete(requete: str) -> str:
    """Une requête écrite directement, ou le chemin d'un fichier .sql (ex. requetes/exercice_6.sql)."""
    if not requete.strip().lower().endswith(".sql"):
        return requete
    fichier = Path(requete.strip())
    if not fichier.is_file():
        raise SystemExit(
            f"Fichier SQL introuvable : {fichier} (lance la commande depuis le dossier Fraser)"
        )
    return fichier.read_text(encoding="utf-8")


def cmd_sql(args) -> int:
    from fraser.storage.db import connecter

    with connecter(charger_config().dossier_photos) as con:
        con.sql(lire_requete(args.requete)).show(max_rows=50)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fraser", description="Fraser, la course à l'IA en direct (phase 0)"
    )
    sous = parser.add_subparsers(dest="commande", required=True)
    sous.add_parser("verifier", help="teste l'accès aux sources").set_defaults(f=cmd_verifier)
    p = sous.add_parser("collecter", help="prend la photo du jour de chaque source")
    p.add_argument("sources", nargs="*", choices=SOURCES)
    p.add_argument(
        "--manquantes", action="store_true", help="ne refait que les photos absentes aujourd'hui"
    )
    p.set_defaults(f=cmd_collecter)
    p = sous.add_parser("podium", help="les classements de la course")
    p.add_argument("--jours", type=int, default=7, help="période de comparaison (défaut : 7)")
    p.set_defaults(f=cmd_podium)
    p = sous.add_parser("emploi", help="les offres d'emploi IA et data en France")
    p.add_argument("-n", type=int, default=10, help="lignes par rubrique (défaut : 10)")
    p.set_defaults(f=cmd_emploi)
    p = sous.add_parser("labos", help="les comptes Hugging Face à classer dans config/labos.csv")
    p.add_argument("-n", type=int, default=20, help="nombre de comptes (défaut : 20)")
    p.set_defaults(f=cmd_labos)
    p = sous.add_parser("semaine", help="le récap de la semaine, en Markdown")
    p.add_argument("--ecrire", action="store_true", help="l'enregistre dans rapports/")
    p.set_defaults(f=cmd_semaine)
    p = sous.add_parser("sql", help="exécute une requête SQL sur les photos")
    p.add_argument("requete", help="la requête entre guillemets, ou un fichier .sql")
    p.set_defaults(f=cmd_sql)
    args = parser.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())

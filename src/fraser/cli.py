"""Ligne de commande de Fraser (phase 0). Lance `uv run fraser --help`."""

import argparse
import sys

from fraser.config import charger_config


def _nombre(n: float | None) -> str:
    return "n/a" if n is None else f"{n:,.0f}".replace(",", " ")


def cmd_verifier(_args) -> int:
    from fraser.sources.verification import verifier_sources

    print("Vérification des sources depuis cette machine :")
    resultats = verifier_sources()
    for nom, etat in resultats.items():
        print(f"  {'✅' if etat == 'OK' else '❌'} {nom} : {etat}")
    return 0 if all(e == "OK" for e in resultats.values()) else 1


def cmd_collecter(args) -> int:
    from fraser.collecte import aujourd_hui, collecter

    cfg = charger_config()
    print(f"Photo du {aujourd_hui().isoformat()} :")
    bilan = collecter(cfg, args.sources or None)
    for nom, resultat in bilan.items():
        if resultat == 0:
            print(f"  ➖ {nom} : rien de nouveau aujourd'hui (normal le week-end pour arXiv)")
        elif isinstance(resultat, int):
            print(f"  ✅ {nom} : {_nombre(resultat)} lignes")
        else:
            print(f"  ❌ {nom} : {resultat}")
    print(f"Photos dans {cfg.dossier_photos}")
    return 0 if all(isinstance(r, int) for r in bilan.values()) else 1


def cmd_podium(args) -> int:
    from fraser.core import classements as c
    from fraser.storage.db import connecter

    with connecter(charger_config().dossier_photos) as con:
        historique = c.jours_photographies(con)
        print("Historique : " + ", ".join(f"{t} {n} jour(s)" for t, n in historique.items()))

        print("\n🏆 Modèles les plus en vogue sur Hugging Face")
        for i, (modele, tache, _score, telech, likes) in enumerate(c.podium_modeles(con), 1):
            print(f"  {i:>2}. {modele:<45} {tache or '':<22} {_nombre(telech):>12} télécharg./30 j")

        print("\n🧪 Labos les plus téléchargés (30 derniers jours)")
        for auteur, nb, telech in c.labos(con):
            print(f"  {auteur:<30} {nb:>4} modèles {_nombre(telech):>14}")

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

        print("\n📄 Nouveaux articles annoncés sur arXiv (par catégorie)")
        for jour, categorie, nb in c.volume_arxiv(con)[:12]:
            print(f"  {jour}  {categorie or '?':<10} {nb:>5}")
    return 0


def cmd_sql(args) -> int:
    from fraser.storage.db import connecter

    with connecter(charger_config().dossier_photos) as con:
        con.sql(args.requete).show(max_rows=50)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fraser", description="Fraser, la course à l'IA en direct (phase 0)"
    )
    sous = parser.add_subparsers(dest="commande", required=True)
    sous.add_parser("verifier", help="teste l'accès aux sources").set_defaults(f=cmd_verifier)
    p = sous.add_parser("collecter", help="prend la photo du jour de chaque source")
    p.add_argument("sources", nargs="*", choices=["huggingface", "arxiv", "github"])
    p.set_defaults(f=cmd_collecter)
    p = sous.add_parser("podium", help="les classements de la course")
    p.add_argument("--jours", type=int, default=7, help="période de comparaison (défaut : 7)")
    p.set_defaults(f=cmd_podium)
    p = sous.add_parser("sql", help="exécute une requête SQL sur les photos")
    p.add_argument("requete")
    p.set_defaults(f=cmd_sql)
    args = parser.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())

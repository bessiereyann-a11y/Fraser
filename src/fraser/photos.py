"""Les photos quotidiennes : un fichier par source et par jour.

    donnees/photos/<source>/<AAAA-MM-JJ>.jsonl.gz

Une ligne JSON par enregistrement, compressée. Ces fichiers sont versionnés dans git :
ils sont l'historique que les API ne fournissent pas.
"""

import gzip
import json
from datetime import date, timedelta
from pathlib import Path


def chemin(dossier: Path, source: str, jour: date) -> Path:
    return dossier / source / f"{jour.isoformat()}.jsonl.gz"


def ecrire(dossier: Path, source: str, jour: date, lignes: list[dict]) -> Path:
    fichier = chemin(dossier, source, jour)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 : le même contenu donne exactement le même fichier (pas de faux changements git)
    with open(fichier, "wb") as brut, gzip.GzipFile(fileobj=brut, mode="wb", mtime=0) as gz:
        for ligne in lignes:
            gz.write((json.dumps(ligne, ensure_ascii=False, sort_keys=True) + "\n").encode())
    return fichier


def lire(fichier: Path) -> list[dict]:
    with gzip.open(fichier, "rt", encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def jours_disponibles(dossier: Path, source: str) -> list[str]:
    return sorted(f.name.removesuffix(".jsonl.gz") for f in (dossier / source).glob("*.jsonl.gz"))


def purger(dossier: Path, source: str, jour: date, garder_jours: int) -> list[Path]:
    """Supprime les photos de plus de `garder_jours` jours ; renvoie les fichiers supprimés."""
    limite = (jour - timedelta(days=garder_jours)).isoformat()
    anciens = [f for f in (dossier / source).glob("*.jsonl.gz") if f.name[:10] < limite]
    for f in anciens:
        f.unlink()
    return anciens

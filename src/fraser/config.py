"""Réglages du projet, lus depuis les variables d'environnement (fichier .env).

Tout ce qui peut changer d'une machine à l'autre vit ici, jamais en dur dans le code.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]


def _lire_env(chemin: Path) -> None:
    """Charge un fichier .env simple (CLE=valeur) sans dépendance externe."""
    if not chemin.exists():
        return
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip())


_lire_env(RACINE / ".env")


@dataclass(frozen=True)
class Config:
    # Jeton GitHub : facultatif en local, fourni automatiquement par GitHub Actions
    jeton_github: str = field(default_factory=lambda: os.environ.get("GITHUB_TOKEN", ""))
    # Identifiants France Travail (francetravail.io) : dans .env en local, secrets GitHub la nuit.
    # strip() : un espace ou un retour à la ligne collé avec le code suffit à le faire refuser
    france_travail_id: str = field(
        default_factory=lambda: os.environ.get("FRANCE_TRAVAIL_ID", "").strip()
    )
    france_travail_secret: str = field(
        default_factory=lambda: os.environ.get("FRANCE_TRAVAIL_SECRET", "").strip()
    )
    # Clé OpenAlex (facultative, gratuite sur openalex.org/settings/api) : relève la limite du jour
    cle_openalex: str = field(
        default_factory=lambda: os.environ.get("OPENALEX_API_KEY", "").strip()
    )
    # Dossier des photos quotidiennes (versionné dans git : c'est notre historique)
    dossier_photos: Path = field(
        default_factory=lambda: Path(os.environ.get("FRASER_PHOTOS", RACINE / "donnees" / "photos"))
    )
    # Offres France Travail complètes : JAMAIS dans le dépôt public (data/ est ignoré par git).
    # La nuit, ce dossier est le dépôt privé « fraser-donnees » (voir collecte.yml).
    dossier_brut: Path = field(
        default_factory=lambda: Path(os.environ.get("FRASER_BRUT", RACINE / "data" / "brut"))
    )
    # Récaps du lundi (fraser semaine --ecrire), versionnés dans git
    dossier_rapports: Path = field(
        default_factory=lambda: Path(os.environ.get("FRASER_RAPPORTS", RACINE / "rapports"))
    )
    fichier_sources: Path = RACINE / "config" / "sources.json"

    def sources(self) -> dict:
        return json.loads(self.fichier_sources.read_text(encoding="utf-8"))


def charger_config() -> Config:
    return Config()

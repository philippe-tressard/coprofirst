"""Charger une migration Alembic comme un module, écrit une fois (#1495) ; dire celles
qu'une étiquette a livrées (#3439).

Les migrations ne sont pas un paquet importable (`alembic/versions/` n'a pas de
`__init__.py`, et leurs noms commencent par un chiffre) : un test qui veut lire
leurs constantes passe par `importlib`. Ces quatre lignes étaient recopiées dans
chaque fichier qui en avait besoin.
"""

from __future__ import annotations

import importlib.util
import pathlib
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlmodel import Session

from app.models.reglages import ConfigSite
from tests.aides_base import moteur_de_test

VERSIONS = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions"


#: La chaîne de la base `plateforme` (registre des installations), à part de celle d'une copropriété.
VERSIONS_PLATEFORME = VERSIONS.parent.parent / "alembic_plateforme" / "versions"

#: Les DEUX chaînes de migrations (#2948) : celle d'une copropriété et celle de la
#: base `plateforme`. Un contrôle qui ne lit que la première laisse la seconde
#: hors de toute garde — ce qu'il était jusqu'au 23/11/2026.
CHAINES = {"copropriete": VERSIONS, "plateforme": VERSIONS_PLATEFORME}

RACINE_DEPOT = VERSIONS.parents[2]


def sources_des_chaines() -> dict[str, str]:
    """`<chaîne>/<fichier>` → source, pour chaque migration des deux chaînes.

    Cas zéro PAR chaîne : un dossier qui a bougé fait échouer, au lieu de rendre
    une chaîne vide qu'aucun relevé ne verrait."""
    sources = {}
    for nom, dossier in CHAINES.items():
        fichiers = sorted(dossier.glob("*.py"))
        assert fichiers, f"la chaîne `{nom}` ({dossier}) ne rend aucune migration"
        sources |= {f"{nom}/{f.name}": f.read_text(encoding="utf-8") for f in fichiers}
    return sources


def chemin_migration(motif: str, dossier: pathlib.Path | None = None) -> pathlib.Path:
    """Le fichier de migration qui correspond à `motif` (`"0194_*.py"`, `"0243"`…), ou lève.

    `dossier` : la chaîne ; par défaut celle d'une copropriété, lue À L'APPEL (un test
    peut remplacer `VERSIONS`)."""
    if not motif.endswith(".py"):
        motif = f"{motif}*.py"
    trouves = sorted((dossier or VERSIONS).glob(motif))
    assert len(trouves) == 1, f"`{motif}` désigne {len(trouves)} migration(s), il en faut une."
    return trouves[0]


def charger_migration(motif: str, dossier: pathlib.Path | None = None) -> ModuleType:
    """La migration désignée par `motif`, chargée comme un module."""
    chemin = chemin_migration(motif, dossier)
    spec = importlib.util.spec_from_file_location(f"migration_{chemin.stem}", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def jouer_pas(moteur, pas) -> None:
    """Un pas de migration (`upgrade`, `downgrade`) dans sa transaction, sur CE moteur.

    Un appel de `moteur_de_test()` ouvre un schéma neuf : la base d'un test n'est
    qu'à un moteur. Trois tests de migration portaient ce corps (#2950).
    """
    with moteur.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            pas()


def forme_de_l_editeur(texte: str) -> str:
    """Un texte légal tel que l'éditeur d'Admin › Pages légales le rend."""
    return texte.replace("<li>", "<li><p>").replace("</li>", "</p></li>").replace("\xa0", "&nbsp;")


def base_au_texte(cle: str, texte: str):
    """Une base neuve dont ce texte de `config_site` est servi."""
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add(ConfigSite(cle=cle, valeur=texte))
        s.commit()
    return moteur


def texte_en_base(moteur, cle: str) -> str:
    with Session(moteur) as s:
        return s.get(ConfigSite, cle).valeur


def _git(*args: str) -> str:
    import subprocess

    return subprocess.run(
        ["git", "-C", str(RACINE_DEPOT), *args], capture_output=True, text=True, check=True
    ).stdout


def migrations_livrees(rang: int = 1) -> tuple[str, frozenset[tuple[str, str]]]:
    """L'étiquette `v*` de rang `rang` (0 : la plus récente, par ordre de version) et les
    migrations qu'elle porte, en (chaîne, numéro) — lues dans git, pas sur le disque.

    Sans étiquette (clone partiel, archive sans `.git`) : échec INCONNU, jamais un
    ensemble vide qui laisserait tout passer (#3439)."""
    etiquette = etiquette_publiee(rang)
    return etiquette, migrations_de(etiquette)


def etiquette_publiee(rang: int = 0) -> str:
    """L'étiquette `v*` de rang `rang`, ou un échec INCONNU."""
    etiquettes = _git("tag", "-l", "v*", "--sort=-v:refname").split()
    assert len(etiquettes) > rang, (
        f"INCONNU : {len(etiquettes)} étiquette(s) `v*` pour le rang {rang} — clone sans "
        "étiquettes ? Ce qui est livré n'est pas mesurable : `git fetch --tags` au "
        "poste, `fetch-depth: 0` à l'`actions/checkout` du job en CI."
    )
    return etiquettes[rang]


def migrations_de(reference: str) -> frozenset[tuple[str, str]]:
    """Les migrations que porte une révision git, en (chaîne, numéro)."""
    livrees = set()
    for nom, dossier in CHAINES.items():
        relatif = dossier.relative_to(RACINE_DEPOT).as_posix()
        for chemin in _git("ls-tree", "--name-only", reference, f"{relatif}/").split():
            fichier = chemin.rsplit("/", 1)[-1]
            if fichier[:4].isdigit():
                livrees.add((nom, fichier[:4]))
    assert livrees, f"INCONNU : {reference} ne porte aucune migration lisible"
    return frozenset(livrees)

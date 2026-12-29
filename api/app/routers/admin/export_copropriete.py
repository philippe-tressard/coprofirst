"""Admin — l'export neutre de la copropriété, et la preuve qu'elle se restaure (#1749).

La règle vit dans `utils/export_copropriete.py`. Ces routes la servent DANS le
processus de l'API : c'est ce qui rend l'export sûr pendant que le site tourne
(règle d'or, CLAUDE.md) — jamais un `docker exec` qui ouvrirait la base à côté.
"""

import json
import os
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel

from app import contexte
from app.auth.deps import require_admin
from app.models.core import Utilisateur
from app.utils import export_copropriete as ex
from app.utils import import_copropriete as im
from app.utils import demandes_uniques, horloge, tours
from app.utils.journal_securite import journaliser_securite

router = APIRouter()

#: Préfixe des archives d'export : distinct de celui des sauvegardes
#: (`backup.PREFIXE_ARCHIVE`), que leur rotation ne doit ni compter ni effacer.
PREFIXE = "export_copropriete_"
#: Les exports gardés dans le volume des sauvegardes — les plus récents.
GARDER = 3


class VerificationRestauration(BaseModel):
    restaurable: bool
    tables: int
    lignes: int
    revision: Optional[str] = None
    ignorees: list[str] = []
    ecarts: list[str] = []
    duree_secondes: float


@router.post("/export-copropriete/verifier", response_model=VerificationRestauration)
def verifier_restauration(_: Utilisateur = Depends(require_admin)):
    """Exporte la base et la réimporte dans une base jetable : se restaure-t-elle ?"""

    debut = time.monotonic()
    with tempfile.TemporaryDirectory() as dossier:
        try:
            with tours.tour(tours.ARCHIVE):
                manifeste, bilan = im.verifier_restauration(contexte.moteur(), Path(dossier))
            ecarts, restaurable = bilan.ecarts, True
        except im.ImportRefuse as refus:
            manifeste = {"tables": {}, "ignorees": [], "revision": None}
            ecarts, restaurable = [str(refus)], False
    tables = manifeste["tables"]
    return VerificationRestauration(
        restaurable=restaurable,
        tables=len(tables),
        lignes=sum(t["lignes"] for t in tables.values()),
        revision=manifeste.get("revision"),
        ignorees=manifeste.get("ignorees", []),
        ecarts=ecarts,
        duree_secondes=round(time.monotonic() - debut, 1),
    )


class ExportLance(BaseModel):
    archive: str


#: Le nom de l'export parmi les traitements qui ne se lancent pas deux fois.
EXPORT = "export_copropriete"


@demandes_uniques.en_traitement(EXPORT)
@tours.tour(tours.ARCHIVE)
def _exporter(chemin: Path) -> None:
    from app.utils.stockage import stockage

    partiel = chemin.with_suffix(".partiel")
    ex.exporter(contexte.moteur(), partiel, fichiers=stockage().racine)
    os.replace(partiel, chemin)  # l'archive n'existe sous son nom qu'entière
    anciennes = sorted(chemin.parent.glob(f"{PREFIXE}*.tar.gz"))[:-GARDER]
    for vieille in anciennes:
        vieille.unlink(missing_ok=True)


@router.post("/export-copropriete", response_model=ExportLance, status_code=202)
def lancer_export(background_tasks: BackgroundTasks, admin: Utilisateur = Depends(require_admin)):
    """Écrit l'archive complète — tables ET fichiers — dans le volume des sauvegardes.

    Un export déjà demandé et pas encore écrit : c'est lui que la réponse nomme."""
    return demandes_uniques.une_seule_fois(EXPORT, lambda: _lancer(background_tasks, admin))


def _lancer(background_tasks: BackgroundTasks, admin: Utilisateur) -> ExportLance:
    #  Le dossier de CETTE copropriété : sur une installation commune, le volume est
    #  partagé, et un administrateur listerait sinon l'export d'une autre (#2053).
    dossier = contexte.dossier_des_sauvegardes()
    dossier.mkdir(parents=True, exist_ok=True)
    nom = f"{PREFIXE}{horloge.a_paris(horloge.maintenant()):%Y%m%d_%H%M%S}_paris.tar.gz"
    background_tasks.add_task(_exporter, dossier / nom)
    #  Toute la copropriété — comptes, adresses, fichiers — tient dans cette archive :
    #  qui l'a fait écrire se relit (#2941). Un identifiant, jamais une adresse.
    #  La vérification (`/verifier`) ne journalise pas : elle réimporte dans une
    #  base jetable, rien ne sort du processus.
    journaliser_securite("export_copropriete", acteur_id=admin.id, detail=nom)
    return ExportLance(archive=nom)


class DernierExport(BaseModel):
    archive: Optional[str] = None
    octets: int = 0
    cree_le: Optional[str] = None
    tables: int = 0
    lignes: int = 0
    fichiers: int = 0


@router.get("/export-copropriete/dernier", response_model=DernierExport)
def dernier_export(_: Utilisateur = Depends(require_admin)):
    """Le dernier export ENTIER du volume des sauvegardes, lu dans son manifeste."""
    archives = sorted(contexte.dossier_des_sauvegardes().glob(f"{PREFIXE}*.tar.gz"))
    if not archives:
        return DernierExport()
    derniere = archives[-1]
    with tarfile.open(derniere, "r:gz") as a:
        manifeste = json.loads(a.extractfile("manifeste.json").read())
    return DernierExport(
        archive=derniere.name,
        octets=derniere.stat().st_size,
        cree_le=manifeste.get("cree_le"),
        tables=len(manifeste["tables"]),
        lignes=sum(t["lignes"] for t in manifeste["tables"].values()),
        fichiers=len(manifeste.get("fichiers", [])),
    )

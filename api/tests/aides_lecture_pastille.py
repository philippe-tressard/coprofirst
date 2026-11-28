"""Le corpus de la pastille de lecture et ses fabriques — lus par plusieurs tests.

`donnees/lecture_pastille.json` dit, cas par cas, QUI lit un objet dans son périmètre et
hors de lui. `test_lecture_pastille.py` le tient contre les règles du serveur ;
`test_ecrans_fil.py` et `test_ecrans_communaute.py` y jugent ce qu'un écran de hall peut
montrer (#3159, #3160). Les fabriques vivent ici, jamais dans un test (`test_aides_de_tests_source_unique.py`).
"""

from __future__ import annotations

import json
import pathlib
import uuid
from datetime import datetime

from app.models.communaute import Idee, PetiteAnnonce, Sondage
from app.models.core import StatutTicket, StatutUtilisateur, Ticket
from app.utils.visibility import ticket_visible
from app.utils.visibility.objets import annonce_visible, idee_visible, sondage_accessible

CAS = json.loads(
    (pathlib.Path(__file__).parent / "donnees" / "lecture_pastille.json").read_text(
        encoding="utf-8"
    )
)["cas"]

#  Les statuts que la pastille nomme — dans l'ordre de `PROFILS` côté écran.
#  Le conseil syndical et l'admin lisent toujours : ils ne sont pas un profil.
STATUTS = (
    StatutUtilisateur.copropriétaire_résident,
    StatutUtilisateur.copropriétaire_bailleur,
    StatutUtilisateur.mandataire,
    StatutUtilisateur.locataire,
)


def ticket_du_cas(cas: dict, batiment: int, auteur_id: int) -> Ticket:
    """L'objet tel que la règle le lit — jamais enregistré : seul le verdict compte."""
    perimetre = ["résidence"] if cas["perimetre"] == "global" else [f"bat:{batiment}"]
    return Ticket(
        numero=f"L-{uuid.uuid4().hex[:6]}",
        titre="Lecture",
        description="…",
        categorie="actualite" if cas["actualite"] else cas["categorie"],
        auteur_id=auteur_id,
        perimetre_cible=json.dumps(perimetre, ensure_ascii=False),
        public_cible=json.dumps(cas["public_cible"], ensure_ascii=False),
        reserve_perimetre=cas["reserve_perimetre"],
        confidentiel=cas["confidentiel"],
        debut=datetime(2026, 10, 1, 9, 0) if cas.get("datee") else None,
        statut=StatutTicket(cas["statut"])
        if cas.get("statut")
        else StatutTicket.en_ag
        if cas.get("en_ag")
        else StatutTicket.ouvert,
    )


#  Un objet CIBLÉ (#1373) : sa fabrique et SA règle — jamais `ticket_visible`,
#  qui ne dit rien de lui.
CIBLES = {
    "annonce": (
        lambda per, pub, a: PetiteAnnonce(
            titre="L", description="…", auteur_id=a, perimetre_cible=per, public_cible=pub
        ),
        annonce_visible,
    ),
    "idee": (
        lambda per, pub, a: Idee(
            titre="L", description="…", auteur_id=a, perimetre_cible=per, public_cible=pub
        ),
        idee_visible,
    ),
    "sondage": (
        lambda per, pub, a: Sondage(
            question="L", auteur_id=a, perimetre_cible=per, public_cible=pub
        ),
        sondage_accessible,
    ),
}


def objet_et_regle_du_cas(cas: dict, batiment: int):
    """L'objet du cas et la règle du serveur qui en décide."""
    if "objet" not in cas:
        return ticket_du_cas(cas, batiment, auteur_id=-1), ticket_visible
    fabrique, regle = CIBLES[cas["objet"]]
    perimetre = ["résidence"] if cas["perimetre"] == "global" else [f"bat:{batiment}"]
    objet = fabrique(
        json.dumps(perimetre, ensure_ascii=False),
        json.dumps(cas["public_cible"], ensure_ascii=False),
        -1,
    )
    return objet, regle

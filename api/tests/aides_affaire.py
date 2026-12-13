"""Les aides des tests d'affaire — créer, corriger, une Suite, un compte, une session.

Elles vivaient dans `test_intervenant_affaire.py`, et trois autres fichiers les
importaient DEPUIS un fichier de tests (`test_equipement_affaire`,
`test_suite_conseil`, `test_trace_droits`) : fusionner ou découper ce fichier-là
aurait cassé les trois. Elles vivent ici, comme `aides_badges.py`, plutôt que
d'être recopiées. `session` est une fixture : un fichier de tests l'IMPORTE
pour que pytest la trouve.

Elles passent par les VRAIES routes de création, de correction et de Suite.
La Suite était écrite deux fois (`test_suite_conseil`, `test_trace_droits`),
au texte du commentaire près (#1495).
"""

from __future__ import annotations

import itertools

import pytest
from fastapi import BackgroundTasks
from sqlmodel import Session, select

from app.database import engine
from app.models.core import StatutUtilisateur, Ticket
from app.models.prestataires import ContratEntretien, Prestataire
from app.routers.tickets import crud, evolutions, mise_a_jour
from app.schemas import TicketCreate, TicketUpdate
from app.schemas_tickets import TicketEvolutionCreate
from app.seed import equipements_par_defaut
from app.utils.horloge import maintenant
from app.utils.perimetres import arbre
from tests.aides_base import compte
from app.routers.tickets.commun import OPTIONS_TICKET


@pytest.fixture()
def session(monkeypatch, batiments):
    monkeypatch.setattr(crud, "_notifier_cs_creation", lambda *a, **k: None, raising=False)
    arbre()
    with Session(engine) as s:
        #  Les équipements de départ, comme le seed les pose en production (#2442) :
        #  une affaire ne désigne qu'un équipement qui existe.
        equipements_par_defaut(s)
        s.commit()
        yield s
        #  Les contrats partent AVANT le patrimoine : la fixture `batiments`
        #  supprime la copropriété, et SQLAlchemy dénouerait alors leur
        #  `copropriete_id` (NOT NULL) — le test suivant tombait au montage.
        for c in s.exec(select(ContratEntretien)).all():
            s.delete(c)
        s.commit()


def _compte(session, *, role=None):
    """Un copropriétaire résident actif ; `role` le fait conseil, admin…"""
    return compte(
        session,
        prefixe="int",
        statut=StatutUtilisateur.copropriétaire_résident,
        roles_json=role.value if role else "résident",
    )


#: Le numéro du prochain prestataire sans nom donné : unique dans la session de tests.
_NUMEROS_PRESTATAIRE = itertools.count(1)


def nom_de_prestataire() -> str:
    """Un nom neuf, UNIQUE par construction — jamais tiré au sort (#3198) : quatre
    caractères hexadécimaux au hasard donnaient deux fois le même nom une fois sur 65 536.
    À largeur fixe, aucun nom n'en contient un autre (les tests cherchent par `in`)."""
    return f"Ascenseurs {next(_NUMEROS_PRESTATAIRE):06d}"


def _prestataire(session, nom: str | None = None) -> Prestataire:
    """Un prestataire de l'annuaire — nom neuf (`nom_de_prestataire`) sauf s'il est donné."""
    p = Prestataire(nom=nom or nom_de_prestataire(), specialite="ascenseur")
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


def _contrat(session, p: Prestataire, **champs) -> ContratEntretien:
    """Un contrat d'entretien en cours de ce prestataire, sur l'ascenseur."""
    defaut = dict(
        copropriete_id=1,
        prestataire_id=p.id,
        libelle="Ascenseur",
        numero_contrat="C-42",
        type_equipement="ascenseur",
        frequence_type="mois",
        frequence_valeur=3,
        actif=True,
    )
    c = ContratEntretien(**{**defaut, **champs})
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def _creer(session, user, **champs):
    corps = TicketCreate(titre="Visite ascenseur", description="Visite trimestrielle.", **champs)
    return crud.create_ticket(corps, BackgroundTasks(), session=session, user=user)


def _corriger(session, user, ticket_id, **champs):
    return mise_a_jour.update_ticket(
        ticket_id,
        TicketUpdate(**champs),
        BackgroundTasks(),
        session=session,
        user=user,
    )


def _suite(session, user, ticket_id, **champs):
    #  `type` se remplace : une Suite d'ÉTAT passe par la même aide.
    corps = TicketEvolutionCreate(
        **{"type": "commentaire", "contenu": "<p>Point d'étape.</p>", "notifier": False, **champs}
    )
    return evolutions.add_evolution(ticket_id, corps, BackgroundTasks(), session=session, user=user)


def affaire_en_base(moteur, auteur_id: int) -> int:
    """Une affaire « Porte du hall » écrite DIRECTEMENT dans la base d'un client HTTP
    (`aides_http.base_http`) — sans route, quand le test juge ce qui vient après sa
    création. `test_fil_messages_auteur.py` et `test_message_ticket_correction.py`
    portaient chacun ce corps (#2950)."""
    with Session(moteur) as s:
        t = Ticket(
            numero=f"TK-{auteur_id:06d}",
            titre="Porte du hall",
            description="Elle ne ferme plus.",
            categorie="panne",
            auteur_id=auteur_id,
            cree_le=maintenant(),
            mis_a_jour_le=maintenant(),
        )
        s.add(t)
        s.commit()
        return t.id


class CorpsOptions:
    """Un corps de requête minimal — seuls comptent les attributs présents (#3441)."""

    def __init__(self, **champs):
        for cle in OPTIONS_TICKET:
            setattr(self, cle, champs.get(cle))

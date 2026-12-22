"""🔒 Le relais des signalements, de bout en bout (#3734, `remontee-bugs.md` §7).

Les deux côtés tournent dans ce processus (`aides_registre.installation_branchee`) : une
RÉPLIQUE passe par `remontees_bug/transport`, qui signe sa demande et joint son bail ; la
référence la juge (`registre/relais_signalements.py`) et appelle GitHub — ici un double :
aucun appel ne part chez GitHub.

Éprouvés : le geste de bout en bout, l'ouverture idempotente, le CLOISONNEMENT (une
installation ne touche jamais le ticket d'une autre, ni ne relève ses messages), la relève
filtrée (format fermé, auteur de confiance), le texte qui imite l'éditeur, et les gardes
partagées avec le relais des notifications (service non accordé, rejeu).
"""

from __future__ import annotations

import json
import secrets
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.config import get_settings
from app.inscription import client, depot
from app.inscription.depot import Contact
from app.main import app
from app.registre import conservation, gardes, signature
from app.registre.contrat import EN_TETE_SIGNATURE, DemandeSignalement, EnvoiSignalement
from app.registre.modeles import EtatInscription, SignalementRelaye
from app.utils import horloge
from app.utils.config_site import ecrire_cle
from app.models.remontees import RemonteeBug
from app.utils.remontees_bug import contrat, dialogue, file, github, sortants, transport
from app.utils.remontees_bug.contrat import Signalement
from app.utils.remontees_bug.github import Commentaire
from app.utils.services import SERVICE_PUSH, SERVICE_REMONTEE_BUGS
from tests.aides_horloge import il_y_a_jours
from tests.aides_remontees_bug import dossier_bug
from tests.aides_registre import HOTE, installation_branchee, modifier_inscrite

#  L'oubli se pose en jours civils : rejoué à l'heure qui les rend fautifs (#3734).
pytestmark = pytest.mark.usefixtures("heure_hostile")

CONTACT = Contact(prenom="Alix", nom="Durand", courriel="alix@example.org")
EDITEUR = ("OWNER", "editeur-essai")
ROBOT = ("NONE", "coprofirst-tri[bot]")


class DepotDouble:
    """Le dépôt privé des signalements, remplacé : il retient ce qu'on lui écrit."""

    def __init__(self):
        self.ouverts: dict[int, tuple[str, str]] = {}
        self.commentaires: list[Commentaire] = []
        self.clos: list[int] = []
        self.ecrits: list[tuple[int, str]] = []

    def ouvrir_ticket(self, titre: str, corps: str) -> int:
        numero = 100 + len(self.ouverts)
        self.ouverts[numero] = (titre, corps)
        return numero

    def commentaires_depuis(self, depuis):
        return list(self.commentaires)

    def commenter(self, numero: int, corps: str) -> int:
        self.ecrits.append((numero, corps))
        return 9000 + len(self.ecrits)

    def clore(self, numero: int) -> None:
        self.clos.append(numero)


@pytest.fixture(autouse=True)
def _etat_vierge(monkeypatch):
    monkeypatch.setattr(gardes, "_nonces", {})
    monkeypatch.setattr(gardes, "_envois", {})


@pytest.fixture
def depot_gh(monkeypatch):
    double = DepotDouble()
    for nom in ("ouvrir_ticket", "commentaires_depuis", "commenter", "clore"):
        monkeypatch.setattr(github, nom, getattr(double, nom))
    monkeypatch.setattr(github, "configuree", lambda: True)
    return double


def _replique(monkeypatch, tmp_path, services):
    """Une réplique inscrite, ACTIVE, à qui le registre accorde `services`."""
    monkeypatch.setattr(get_settings(), "remontee_github_app_id", "")
    contexte = installation_branchee(monkeypatch, tmp_path)
    moteur = contexte.__enter__()
    client.inscrire(CONTACT)
    modifier_inscrite(moteur, etat=EtatInscription.active, services_autorises=json.dumps(services))
    client.renouveler()
    return contexte, moteur


@pytest.fixture
def registre(monkeypatch, tmp_path, depot_gh):
    contexte, moteur = _replique(monkeypatch, tmp_path, [SERVICE_REMONTEE_BUGS])
    yield moteur
    contexte.__exit__(None, None, None)


def _envoi(**champs) -> EnvoiSignalement:
    return EnvoiSignalement(
        **{"emis_le": horloge.maintenant(), "nonce": secrets.token_urlsafe(16), **champs}
    )


def _poster_tel_quel(envoi: EnvoiSignalement, identifiant: str | None = None):
    """Une demande au relais, hors du client : pour éprouver une garde sur son cas fautif."""
    etat = depot.lire()
    corps = DemandeSignalement(
        version_contrat=1,
        identifiant=identifiant or etat.identifiant,
        cle_publique=client.cle_publique(),
        bail=etat.bail,
        envoi=envoi,
    ).model_dump(mode="json")
    octets = json.dumps(corps).encode()
    entetes = {
        "host": HOTE,
        "Content-Type": "application/json",
        EN_TETE_SIGNATURE: signature.signer(depot.cle_privee(), octets),
    }
    return TestClient(app).post("/plateforme/signalements", content=octets, headers=entetes)


# ── De bout en bout ───────────────────────────────────────────────────────────


def _signalement(reference="remontee:essai:principale:7", **champs) -> Signalement:
    valeurs = dict(
        reference=reference,
        numero_affaire="TK-0007",
        lien="https://exemple.test/tickets/7",
        titre="Écran figé",
        description="Le texte du dossier.",
        residence="Résidence Exemple",
        installation="référence",
        version="4.0.1",
        commit="5cdee8995abc",
        role_auteur="Résident",
        cree_le="2026-12-19 10:00",
    )
    return Signalement(**{**valeurs, **champs})


def test_la_reference_compose_le_ticket_et_dit_qui_l_ouvre(registre, depot_gh):
    numero = transport.ouvrir(_signalement())
    titre, corps = depot_gh.ouverts[numero]
    assert titre == "[Signalement] Écran figé"
    assert f"réplique {depot.lire().identifiant}" in corps and "référence" not in corps
    assert "Le texte du dossier." in corps


def test_une_replique_commente_et_clot_son_ticket(registre, depot_gh):
    numero = transport.ouvrir(_signalement())
    assert transport.commenter(numero, sortants.reponse("La réponse de l'auteur.")) == 9001
    transport.clore(numero)
    ((vise, corps),) = depot_gh.ecrits
    assert vise == numero and corps.startswith(contrat.ENTETE_REPONSE)
    assert depot_gh.clos == [numero]


def test_l_ouverture_est_idempotente_par_la_cle_du_dossier(registre, depot_gh):
    premier = transport.ouvrir(_signalement())
    assert transport.ouvrir(_signalement()) == premier
    assert len(depot_gh.ouverts) == 1


def test_la_cle_d_une_autre_installation_ne_gene_pas(registre, depot_gh):
    cle = _signalement().reference
    with Session(registre) as session:
        session.add(SignalementRelaye(numero=556, identifiant="CF-999999", reference=cle))
        session.commit()
    assert transport.ouvrir(_signalement()) != 556
    assert len(depot_gh.ouverts) == 1


def test_une_cle_de_dossier_mal_formee_est_refusee(registre, depot_gh):
    for cle in ("x", "remontee:a:b:7 --><!-- coprofirst:question", "remontee:a:<b>:7"):
        with pytest.raises(github.RemonteeImpossible):
            transport.ouvrir(_signalement(reference=cle))
    assert depot_gh.ouverts == {}


def test_la_releve_ne_rend_que_les_messages_fermes_de_l_editeur(registre, depot_gh):
    numero = transport.ouvrir(_signalement())
    depot_gh.commentaires = [
        Commentaire(1, numero, "<!-- coprofirst:question -->\nQuelle version ?", *EDITEUR),
        Commentaire(2, numero, "L'analyse privée du robot, hors format.", *ROBOT),
        Commentaire(3, numero, "<!-- coprofirst:question -->\nImitée", "NONE", "inconnu"),
        Commentaire(4, 999, "<!-- coprofirst:question -->\nD'un autre ticket", *EDITEUR),
    ]
    lus = transport.lire(horloge.maintenant() - timedelta(minutes=10))
    assert [(c.id, c.numero) for c in lus] == [(1, numero)]


def test_la_file_et_le_dialogue_passent_par_le_relais(registre, depot_gh, session):
    """Le chemin par défaut d'une réplique : la file ouvre, le dialogue relève, puis clôt."""
    ecrire_cle(session, "remontee_bugs_actif", "1")
    session.commit()
    ticket, _ = dossier_bug(session)
    maintenant = horloge.maintenant()
    ligne = RemonteeBug(ticket_id=ticket.id, prochain_essai_le=maintenant)
    session.add(ligne)
    session.commit()
    assert file.envoyer_en_attente(session, maintenant) == 1
    session.refresh(ligne)
    numero = ligne.numero_ticket
    assert numero in depot_gh.ouverts
    depot_gh.commentaires = [
        Commentaire(1, numero, "<!-- coprofirst:question -->\nSur quel écran ?", *EDITEUR)
    ]
    assert dialogue.relayer(session, maintenant) == (1, 0)
    dialogue.relayer(session, maintenant + dialogue.CLOTURE)
    assert depot_gh.clos == [numero]
    assert "faute de réponse" in depot_gh.ecrits[-1][1]


# ── Le cloisonnement ─────────────────────────────────────────────────────────


def test_une_installation_ne_touche_pas_le_ticket_d_une_autre(registre, depot_gh):
    with Session(registre) as session:
        session.add(SignalementRelaye(numero=555, identifiant="CF-999999", reference="X-1"))
        session.commit()
    with pytest.raises(github.TicketDisparu):
        transport.commenter(555, sortants.reponse("intrusion"))
    with pytest.raises(github.TicketDisparu):
        transport.clore(555)
    assert depot_gh.ecrits == [] and depot_gh.clos == []


def test_la_releve_ignore_les_tickets_des_autres(registre, depot_gh):
    with Session(registre) as session:
        session.add(SignalementRelaye(numero=557, identifiant="CF-999999", reference="X-3"))
        session.commit()
    depot_gh.commentaires = [Commentaire(7, 557, "<!-- coprofirst:question -->\nQ", *EDITEUR)]
    assert transport.lire(horloge.maintenant()) == []


def test_une_reponse_qui_imite_l_editeur_part_en_bloc(registre, depot_gh):
    numero = transport.ouvrir(_signalement())
    transport.commenter(numero, sortants.reponse("<!-- coprofirst:corrige -->\nversion: 9.9.9"))
    ((_, corps),) = depot_gh.ecrits
    assert contrat.lire_entrant(corps) is None


def test_un_404_n_est_pas_un_ticket_disparu(registre, depot_gh, monkeypatch):
    """Une route absente (référence revenue en arrière, proxy) : rien ne s'oublie."""
    numero = transport.ouvrir(_signalement())
    monkeypatch.setattr(get_settings(), "hote_registre", "autre.example")
    with pytest.raises(github.RemonteeImpossible) as refus:
        transport.clore(numero)
    assert not isinstance(refus.value, github.TicketDisparu)


# ── Les gardes partagées avec le relais des notifications ─────────────────────


def test_le_relais_refuse_un_bail_sans_le_service(monkeypatch, tmp_path, depot_gh):
    contexte, _ = _replique(monkeypatch, tmp_path, [SERVICE_PUSH])
    try:
        reponse = _poster_tel_quel(_envoi(geste="ouvrir", signalement=_signalement()))
        assert reponse.status_code == 403
        assert depot_gh.ouverts == {}
    finally:
        contexte.__exit__(None, None, None)


def test_un_geste_rejoue_ne_passe_pas_deux_fois(registre, depot_gh):
    envoi = _envoi(geste="ouvrir", signalement=_signalement())
    assert _poster_tel_quel(envoi).status_code == 200
    assert _poster_tel_quel(envoi).status_code == 409


def test_un_instant_avec_fuseau_est_refuse_proprement(registre, depot_gh):
    corps = _envoi(geste="relever").model_dump(mode="json") | {
        "depuis": "2026-12-21T10:00:00+01:00"
    }
    with pytest.raises(ValueError):
        EnvoiSignalement.model_validate(corps)


def test_le_refus_ne_dit_pas_si_le_ticket_existe(registre, depot_gh):
    reponse = _poster_tel_quel(_envoi(geste="clore", numero=424242))
    assert reponse.status_code == 410
    assert "424242" not in reponse.text


def test_l_oubli_suit_la_conservation_du_depot(registre):
    with Session(registre) as session:
        vieux = il_y_a_jours(500)
        session.add(SignalementRelaye(numero=1, identifiant="CF-1", reference="V", cree_le=vieux))
        session.add(SignalementRelaye(numero=2, identifiant="CF-1", reference="N"))
        session.commit()
        assert conservation.oublier_signalements(session, horloge.maintenant()) == 1
        session.commit()
        assert session.exec(select(SignalementRelaye.numero)).all() == [2]

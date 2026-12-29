"""Ce qu'un même compte peut envoyer, demander et déposer — d'où qu'il se connecte.

Chaque borne s'éprouve à une valeur courte : la vraie, large, est écrite avec sa mesure dans
`utils/limiter`.
"""

from __future__ import annotations

import itertools

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.auth.jwt import hash_password
from app.models.core import CommandeAcces, Lot, TypeLien, TypeLot, UserLot
from app.models.fichiers_recus import FichierRecu
from app.models.jetons import EmailVerificationToken, PasswordResetToken
from app.models.roles import RoleUtilisateur
from app.models.validations import StatutCommande
from app.routers import partage
from app.routers.acces import resident
from app.utils import depots, email, fichiers, tours, verification_adresse
from app.utils.limiter import LIMITE_COURRIEL_PAR_DESTINATAIRE
from app.utils.mots_de_passe import VALIDITE_LIEN_MOT_DE_PASSE
from tests.aides_base import compte, poser
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

_reseaux = (f"198.51.100.{i}" for i in itertools.cycle(range(1, 250)))


@pytest.fixture()
def envois(monkeypatch) -> list[dict]:
    partis: list[dict] = []
    monkeypatch.setattr(email, "send_email", lambda **champs: partis.append(champs))
    monkeypatch.setattr(email, "send_email_group", lambda **champs: partis.append(champs))
    return partis


def _ailleurs(http):
    """Le même client, depuis un autre réseau : la limite de la route ne répond pas."""
    http._transport.client = (next(_reseaux), 40000)
    return http


# ── Les courriels qu'un inconnu fait partir vers un compte ───────────────────


@pytest.mark.parametrize(
    ("route", "jeton", "verifie"),
    [
        ("/auth/mot-de-passe-oublie", PasswordResetToken, True),
        ("/auth/renvoyer-verification", EmailVerificationToken, False),
    ],
)
def test_un_destinataire_ne_recoit_pas_plus_que_sa_borne(
    moteur, envois, monkeypatch, route, jeton, verifie
):
    monkeypatch.setattr(verification_adresse, "LIMITE_COURRIEL_PAR_DESTINATAIRE", "2/hour")
    with Session(moteur) as s:
        visee = compte(s, prefixe="visee", email_verifie=verifie).email
        autre = compte(s, prefixe="autre", email_verifie=verifie).email
    http, _ = client_http(moteur, None)
    codes = [_ailleurs(http).post(route, json={"email": visee}).status_code for _ in range(5)]
    assert codes == [204] * 5, "la réponse ne dit jamais qu'une demande est restée sans effet"
    assert [e["to"] for e in envois] == [visee] * 2
    with Session(moteur) as s:
        assert [j.used for j in s.exec(select(jeton).order_by(jeton.id))] == [True, False], (
            "le dernier lien envoyé vaut toujours"
        )
    assert _ailleurs(http).post(route, json={"email": autre}).status_code == 204
    assert envois[-1]["to"] == autre


def test_le_dernier_lien_vit_aussi_longtemps_que_la_fenetre():
    """Sans quoi quelqu'un priverait la personne de tout lien valable en épuisant sa borne."""
    from limits import parse_many

    fenetre = max(une.get_expiry() for une in parse_many(LIMITE_COURRIEL_PAR_DESTINATAIRE))
    for validite in (
        VALIDITE_LIEN_MOT_DE_PASSE,
        verification_adresse.VALIDITE_VERIFICATION_EMAIL,
    ):
        assert validite.total_seconds() >= fenetre


def test_les_changements_d_adresse_d_un_compte_sont_bornes(moteur, envois, monkeypatch):
    monkeypatch.setattr(verification_adresse, "LIMITE_CHANGEMENT_ADRESSE", "2/day")
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    with Session(moteur) as s:
        from app.models.core import Utilisateur

        u = s.exec(select(Utilisateur)).one()
        cible = u.id

        def demander(i: int):
            from tests.conftest import requete_de_test

            return verification_adresse.demander_changement_adresse(
                s,
                cible=u,
                acteur=u,
                nouvelle_adresse=f"neuve{i}@exemple.test",
                mot_de_passe="Essai-Borne-1",
                background_tasks=_Taches(),
                request=requete_de_test(),
            )

        u.hashed_password = hash_password("Essai-Borne-1")
        s.add(u)
        s.commit()
        assert [demander(0), demander(1)] == ["neuve0@exemple.test", "neuve1@exemple.test"]
        with pytest.raises(HTTPException) as refus:
            demander(2)
        assert refus.value.status_code == 429
        dernier = s.exec(
            select(EmailVerificationToken)
            .where(EmailVerificationToken.user_id == cible)
            .order_by(EmailVerificationToken.id.desc())
        ).first()
        assert dernier.used is False, "le dernier changement demandé reste confirmable"


class _Taches:
    def add_task(self, *_a, **_k) -> None:
        """Rien ne part."""


# ── Partager, commander ──────────────────────────────────────────────────────


def test_les_partages_d_un_compte_se_comptent_d_un_reseau_a_l_autre(moteur, envois, monkeypatch):
    monkeypatch.setattr(partage, "LIMITE_PARTAGE_PAR_COMPTE", "2/hour")
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    objet = next(iter(partage.OBJETS_TRANSMISSIBLES))
    corps = {"objet": objet, "id": 1, "email": "ami@example.com"}
    codes = [_ailleurs(http).post("/partage", json=corps).status_code for _ in range(3)]
    assert codes == [204, 204, 429]
    assert len(envois) == 2
    autre, _ = client_http(moteur, RoleUtilisateur.résident)
    assert _ailleurs(autre).post("/partage", json=corps).status_code == 204


def _un_lot(moteur, http_ident: int) -> int:
    (lot_id,) = poser(moteur, Lot(numero="490", type=TypeLot.parking))
    poser(
        moteur,
        UserLot(user_id=http_ident, lot_id=lot_id, type_lien=TypeLien.locataire, actif=True),
    )
    return lot_id


@pytest.mark.parametrize(
    ("quantite", "attendu"), [(0, 422), (-1, 422), (1, 201), (5, 201), (6, 422)]
)
def test_la_quantite_d_une_demande_est_celle_du_formulaire(moteur, envois, quantite, attendu):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    corps = {"lot_id": _un_lot(moteur, ident), "type": "vigik", "quantite": quantite}
    assert http.post("/acces/commandes", json=corps).status_code == attendu


def test_trop_de_demandes_en_attente_attendent_les_reponses(moteur, envois, monkeypatch):
    monkeypatch.setattr(resident, "COMMANDES_EN_ATTENTE_MAX", 2)
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    corps = {"lot_id": _un_lot(moteur, ident), "type": "vigik"}
    assert [http.post("/acces/commandes", json=corps).status_code for _ in range(3)] == [
        201,
        201,
        409,
    ]
    with Session(moteur) as s:
        une = s.exec(select(CommandeAcces)).first()
        une.statut = StatutCommande.acceptee
        s.add(une)
        s.commit()
    assert http.post("/acces/commandes", json=corps).status_code == 201


def test_les_demandes_d_un_compte_ont_un_debit(moteur, envois, monkeypatch):
    monkeypatch.setattr(resident, "LIMITE_COMMANDE_ACCES", "1/hour")
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    corps = {"lot_id": _un_lot(moteur, ident), "type": "vigik"}
    assert [http.post("/acces/commandes", json=corps).status_code for _ in range(2)] == [201, 429]


# ── Déposer des fichiers ─────────────────────────────────────────────────────

PDF = b"%PDF-1.4\n" + b"x" * 1_200_000


def _deposer(session, user):
    return fichiers.enregistrer_fichier_recu(
        PDF, "a.pdf", "application/pdf", "document", "fichiers", user=user, session=session
    )


@pytest.mark.parametrize(
    ("borne", "valeur"),
    [("LIMITE_FICHIERS_PAR_COMPTE", "2/day"), ("LIMITE_MEGAOCTETS_PAR_COMPTE", "4/day")],
)
def test_un_compte_a_sa_part_de_depots_par_jour(
    session, disque_jetable, tmp_path, monkeypatch, borne, valeur
):
    monkeypatch.setattr(depots, borne, valeur)
    user, autre = compte(session), compte(session)
    with tours.visite("192.0.2.1", None):
        for _ in range(2):
            _deposer(session, user)
        with pytest.raises(HTTPException) as refus:
            _deposer(session, user)
        assert (refus.value.status_code, refus.value.detail) == (429, depots.TROP_DE_FICHIERS)
        assert len(list((tmp_path / "fichiers").glob("*"))) == 2, "refusé AVANT d'être écrit"
        assert len(session.exec(select(FichierRecu)).all()) == 2
        _deposer(session, autre)
    #  Une pièce jointe relevée d'un courriel, une tâche de fond : jamais refusée.
    _deposer(session, user)

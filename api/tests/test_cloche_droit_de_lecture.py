"""🔒 La cloche d'un nouveau dossier ne le cite, et n'y mène, que chez qui peut l'ouvrir (#4327).

Le syndic était prévenu de tout dossier créé urgent, début du texte compris, même quand la
fiche lui était refusée. Il garde sa cloche pour tous (Philippe, 29/12/2026), mais celle d'un
dossier qu'il ne lit pas est NEUTRE. Pour chaque dossier — ordinaire, ouvert à tous, réservé
au conseil, confidentiel, urgent ou non —, ce fichier rapproche la cloche et la fiche, par les
vraies routes et avec le compte de chaque rôle.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import Notification, RoleUtilisateur, StatutUtilisateur, Utilisateur
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

ROLES = {
    "conseil": (RoleUtilisateur.conseil_syndical, StatutUtilisateur.copropriétaire_résident),
    "administrateur": (RoleUtilisateur.admin, StatutUtilisateur.copropriétaire_résident),
    "syndic": (RoleUtilisateur.externe, StatutUtilisateur.syndic),
    "copropriétaire": (RoleUtilisateur.propriétaire, StatutUtilisateur.copropriétaire_résident),
    "locataire": (RoleUtilisateur.résident, StatutUtilisateur.locataire),
    "mandataire": (RoleUtilisateur.externe, StatutUtilisateur.mandataire),
}

#: Ce que l'auteur, membre du conseil, choisit → le syndic lit-il ce dossier ?
DOSSIERS = {
    "ordinaire": ({"categorie": "panne"}, False),
    "ouvert à tous": ({"categorie": "panne", "public_cible": ["résidents"]}, True),
    "espaces verts": ({"categorie": "espaces_verts"}, True),
    "nuisance": ({"categorie": "nuisance"}, False),
    "réservé au conseil": ({"categorie": "panne", "public_cible": ["conseil_syndical"]}, False),
    "confidentiel": (
        {"categorie": "panne", "public_cible": ["résidents"], "confidentiel": True},
        False,
    ),
}


@pytest.fixture
def comptes(moteur):
    """{rôle: (client, identifiant)} — et l'auteur, à part."""
    ouverts = {}
    for nom, (role, statut) in ROLES.items():
        http, ident = client_http(moteur, role)
        with Session(moteur) as s:
            compte = s.get(Utilisateur, ident)
            compte.statut = statut
            s.add(compte)
            s.commit()
        ouverts[nom] = (http, ident)
    return ouverts


TITRE, TEXTE = "Fuite chez Zorglub", "<p>De l'eau coule au troisième.</p>"


def _creer(moteur, http, **champs) -> tuple[dict, list[Notification]]:
    """Le dossier, et toutes les notifications que sa création a posées."""
    r = http.post("/tickets", json={"titre": TITRE, "description": TEXTE} | champs)
    assert r.status_code == 201, r.text
    with Session(moteur) as s:
        return r.json(), list(s.exec(select(Notification)).all())


@pytest.mark.parametrize("urgente", [True, False], ids=["urgent", "non urgent"])
@pytest.mark.parametrize("dossier", DOSSIERS)
def test_la_cloche_ne_cite_le_dossier_que_chez_qui_peut_l_ouvrir(moteur, comptes, dossier, urgente):
    champs, lu_par_le_syndic = DOSSIERS[dossier]
    auteur, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    cree, avis = _creer(moteur, auteur, urgente=urgente, **champs)
    fiche = f"/tickets/{cree['id']}"

    lecteurs = {r for r, (http, _) in comptes.items() if http.get(fiche).is_success}
    recus = {role: [n for n in avis if n.destinataire_id == c] for role, (_, c) in comptes.items()}
    assert ("syndic" in lecteurs) is lu_par_le_syndic
    #  Un dossier ordinaire ne prévient pas le syndic ; urgent, il l'est toujours, une fois.
    prevenus = {"conseil", "administrateur"} | ({"syndic"} if urgente else set())
    assert {role: len(siens) for role, siens in recus.items() if siens} == dict.fromkeys(
        prevenus, 1
    )
    #  Qui n'ouvre pas la fiche n'en lit rien, et n'y est pas envoyé.
    assert {role for role in prevenus if recus[role][0].lien == fiche} == prevenus & lecteurs


@pytest.mark.parametrize("dossier", [d for d, (_, lu) in DOSSIERS.items() if not lu])
def test_l_avis_neutre_du_syndic_ne_dit_rien_du_dossier(moteur, comptes, dossier):
    http, _ = comptes["syndic"]
    auteur, ident_auteur = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        s.get(Utilisateur, ident_auteur).nom = "Blondel"
        s.commit()
    cree, _ = _creer(moteur, auteur, urgente=True, **DOSSIERS[dossier][0])

    #  Tel que l'écran et les apps le reçoivent, et champ par champ : un champ de plus se voit.
    [recu] = http.get("/notifications").json()
    neutre = {
        "type": "ticket_update",  # jamais « urgence », le seul type qui fait sonner un téléphone
        "titre": "Dossier urgent de la résidence",
        "corps": "Dossier urgent de la résidence.",
        "lien": None,
        "lue": False,
        "urgente": True,
        "etiquettes": [],
    }
    assert {
        c: v for c, v in recu.items() if c not in ("id", "cree_le", "destinataire_id")
    } == neutre
    for secret in ("Zorglub", "eau coule", "Blondel", cree["numero"]):
        assert secret not in str(recu)


def test_l_avis_neutre_se_dit_en_anglais(moteur, comptes):
    _, syndic = comptes["syndic"]
    with Session(moteur) as s:
        s.get(Utilisateur, syndic).langue = "en"
        s.commit()
    auteur, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _, avis = _creer(moteur, auteur, categorie="nuisance", urgente=True)
    assert [(n.titre, n.corps) for n in avis if n.destinataire_id == syndic] == [
        ("Urgent case in the residence", "Urgent case in the residence.")
    ]


def test_rien_au_syndic_quand_un_dossier_ferme_devient_urgent(moteur, comptes):
    _, syndic = comptes["syndic"]
    auteur, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    cree, _ = _creer(moteur, auteur, categorie="nuisance")
    assert auteur.patch(f"/tickets/{cree['id']}", json={"urgente": True}).is_success
    with Session(moteur) as s:
        assert syndic not in {n.destinataire_id for n in s.exec(select(Notification)).all()}


@pytest.mark.parametrize("dossier", ["ouvert à tous", "confidentiel"])
def test_un_compte_syndic_ferme_n_est_pas_prevenu(moteur, comptes, dossier):
    _, syndic = comptes["syndic"]
    with Session(moteur) as s:
        s.get(Utilisateur, syndic).actif = False
        s.commit()
    auteur, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _, avis = _creer(moteur, auteur, urgente=True, **DOSSIERS[dossier][0])
    assert syndic not in {n.destinataire_id for n in avis}

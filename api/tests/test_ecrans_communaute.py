"""La communauté à la une d'un écran de hall (#3160) — ce qui est REÇU, et « lu de tous ».

Un lieu lu par tous (`standards/03` §2 bis) : chaque test lit la réponse — clés,
valeurs, absences (`standards/04` §14). La règle de sortie (`ecran_communaute.lu_de_tous`)
se juge aussi contre le corpus de la pastille de lecture, que `test_lecture_pastille.py`
tient contre `annonce_visible`, `idee_visible` et `sondage_accessible`.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.models.communaute import FluxMasque
from app.models.core import Idee, OptionSondage, PetiteAnnonce, Sondage, VoteIdee, VoteSondage
from app.models.ecrans import Ecran
from app.utils import ecran_communaute, horloge
from tests.aides_appareils import jeton_d_ecran
from tests.aides_base import compte
from tests.aides_http import base_http
from tests.test_lecture_pastille import CAS, STATUTS, _objet_et_regle

AUTEUR = "Zorglubienne"
#: Le début de l'adresse de l'auteur (`compte` la complète d'un suffixe unique).
ADRESSE = "zorglubienne-tuile"
REPONSE_LIBRE = "Réponse libre très personnelle"
TOUS = [s.value for s in STATUTS]
CHAMPS = {
    "sondage": {"id", "question", "cloture_le", "nb_votants", "options", "lien"},
    "idee": {"id", "titre", "statut", "statut_libelle", "nb_votes", "lien"},
    "annonce": {"id", "titre", "type_annonce", "prix", "gratuit", "negociable", "photos", "lien"},
}


@pytest.fixture()
def moteur(batiments):
    with base_http() as m:
        yield m


@pytest.fixture()
def bat(batiments):
    return f"bat:{batiments[0]}", f"bat:{batiments[1]}"


def _ecran(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _ajouter(moteur, *objets) -> list[int]:
    with Session(moteur) as s:
        for o in objets:
            s.add(o)
        s.commit()
        return [o.id for o in objets]


def _auteur(moteur) -> int:
    with Session(moteur) as s:
        return compte(s, prefixe=ADRESSE, nom=AUTEUR, prenom="Test").id


def _sondage(moteur, auteur: int, perimetres: list[str], votes: int = 0, **champs) -> int:
    (sid,) = _ajouter(
        moteur,
        Sondage(
            question=champs.pop("question", "Fête des voisins ?"),
            auteur_id=auteur,
            perimetre_cible=json.dumps(perimetres, ensure_ascii=False),
            **champs,
        ),
    )
    oui, libre = _ajouter(
        moteur,
        OptionSondage(sondage_id=sid, libelle="Oui", ordre=0),
        OptionSondage(sondage_id=sid, libelle="Autre", ordre=1, champ_libre=True),
    )
    with Session(moteur) as s:
        for n in range(votes):
            votant = compte(s, prefixe="votant").id
            option = libre if n == 0 else oui
            s.add(
                VoteSondage(
                    sondage_id=sid,
                    option_id=option,
                    user_id=votant,
                    reponse_libre=REPONSE_LIBRE if n == 0 else None,
                )
            )
        s.commit()
    return sid


def _idee(moteur, auteur: int, perimetres: list[str], votes: int = 0, **champs) -> int:
    (iid,) = _ajouter(
        moteur,
        Idee(
            titre=champs.pop("titre", "Composteur partagé"),
            description="…",
            auteur_id=auteur,
            perimetre_cible=json.dumps(perimetres, ensure_ascii=False),
            **champs,
        ),
    )
    with Session(moteur) as s:
        for _ in range(votes):
            s.add(VoteIdee(idee_id=iid, user_id=compte(s, prefixe="soutien").id))
        s.commit()
    return iid


def _annonce(moteur, auteur: int, perimetres: list[str], **champs) -> int:
    valeurs = {"titre": "Lave-linge presque neuf", "description": "<p>Contactez-moi</p>"}
    valeurs.update(champs)
    (aid,) = _ajouter(
        moteur,
        PetiteAnnonce(
            auteur_id=auteur,
            perimetre_cible=json.dumps(perimetres, ensure_ascii=False),
            contact_visible=True,
            **valeurs,
        ),
    )
    return aid


# ── La règle, contre le corpus de la pastille ───────────────────────────────


def test_un_objet_servi_est_lu_de_chaque_profil_du_perimetre(batiments):
    ecran = Ecran(
        nom="Hall", perimetre=f"bat:{batiments[0]}", empreinte="x", expire_le=horloge.maintenant()
    )
    servis, refuses = [], []
    for cas in (c for c in CAS if "objet" in c):
        objet, _regle = _objet_et_regle(cas, batiments[0])
        (servis if ecran_communaute.lu_de_tous(objet, ecran) else refuses).append(cas)
    #  Le corpus n'a pas de sondage « à tous, copropriété entière » : ses trois sondages
    #  sont ciblés, et aucun ne doit sortir. Celui qui sort est éprouvé plus bas, en HTTP.
    assert {c["objet"] for c in servis} == {"annonce", "idee"}, servis
    assert any(c["objet"] == "sondage" for c in refuses)
    assert refuses, "aucun cas refusé : la règle ne ferme rien"
    fautifs = [c["nom"] for c in servis if c["lecteurs"] != TOUS]
    assert not fautifs, f"servis au hall sans être lus de tous les profils : {fautifs}"


# ── Ce que l'écran reçoit ───────────────────────────────────────────────────


def test_la_une_est_choisie_par_le_serveur_sans_auteur_ni_contact(moteur, bat):
    auteur = _auteur(moteur)
    en_cours = _sondage(moteur, auteur, ["résidence"], votes=3)
    _sondage(moteur, auteur, [bat[1]], question="Ciblé sur un bâtiment")
    _sondage(moteur, auteur, ["résidence"], question="Clos", cloture_forcee=True)
    _idee(moteur, auteur, ["résidence"], votes=1, titre="Moins soutenue")
    soutenue = _idee(moteur, auteur, ["résidence"], votes=2)
    _idee(moteur, auteur, [bat[0]], votes=5, titre="Autre bâtiment")
    _idee(moteur, auteur, ["résidence"], votes=9, titre="Rejetée", statut="rejetee")
    _idee(
        moteur,
        auteur,
        ["résidence"],
        votes=9,
        titre="Aux copropriétaires",
        public_cible='["copropriétaires"]',
    )
    annonce = _annonce(moteur, auteur, [bat[1]], prix_centimes=18000, negotiable=True)
    _annonce(moteur, auteur, ["résidence"], titre="Vendue", statut="vendu")

    r = _ecran(jeton_d_ecran(moteur, perimetre=bat[1])).get("/ecrans/moi/communaute")
    assert r.status_code == 200, r.text
    une = r.json()
    assert {k: set(v) for k, v in une.items()} == CHAMPS, une
    assert une["sondage"]["id"] == en_cours and une["sondage"]["nb_votants"] == 3
    assert une["idee"]["id"] == soutenue and une["idee"]["nb_votes"] == 2
    assert une["annonce"] == {
        "id": annonce,
        "titre": "Lave-linge presque neuf",
        "type_annonce": "vente",
        "prix": 180.0,
        "gratuit": False,
        "negociable": True,
        "photos": [],
        "lien": f"/annonces#annonce-{annonce}",
    }
    for interdit in (AUTEUR, ADRESSE, "auteur", "contact", "Contactez-moi", REPONSE_LIBRE):
        assert interdit not in r.text, f"« {interdit} » servi à l'écran du hall"


def test_les_resultats_ne_sortent_que_si_le_sondage_le_permet(moteur):
    auteur = _auteur(moteur)
    _sondage(moteur, auteur, ["résidence"], votes=3, resultats_publics=False)
    ecran = _ecran(jeton_d_ecran(moteur))
    sondage = ecran.get("/ecrans/moi/communaute").json()["sondage"]
    assert sondage["options"] is None and sondage["nb_votants"] == 3


def test_les_resultats_publics_sortent_sans_reponse_libre(moteur):
    auteur = _auteur(moteur)
    _sondage(moteur, auteur, ["résidence"], votes=3, resultats_publics=True)
    r = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/communaute")
    assert r.json()["sondage"]["options"] == [
        {"libelle": "Oui", "nb_votes": 2},
        {"libelle": "Autre", "nb_votes": 1},
    ]
    assert REPONSE_LIBRE not in r.text


def test_une_tuile_sans_contenu_est_absente_et_le_masquage_compte(moteur):
    auteur = _auteur(moteur)
    masquee = _idee(moteur, auteur, ["résidence"], votes=3)
    with Session(moteur) as s:
        s.add(FluxMasque(item_id=f"idee_{masquee}"))
        s.commit()
    une = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/communaute").json()
    assert une == {"sondage": None, "idee": None, "annonce": None}


def test_l_ecran_lit_les_photos_de_l_annonce_a_la_une_et_aucune_autre(moteur, bat, disque_jetable):
    (disque_jetable / "annonces").mkdir()
    (disque_jetable / "annonces" / "lave.jpg").write_bytes(b"\xff\xd8\xff\xe0jpeg")
    (disque_jetable / "annonces" / "facture.pdf").write_bytes(b"%PDF-1.4 secret")
    photos = json.dumps(["/uploads/annonces/lave.jpg", "/uploads/annonces/facture.pdf"])
    auteur = _auteur(moteur)
    ailleurs = _annonce(moteur, auteur, [bat[0]], photos_json=photos, titre="Ailleurs")
    une = _annonce(moteur, auteur, [bat[1]], photos_json=photos, type_annonce="don")
    ecran = _ecran(jeton_d_ecran(moteur, perimetre=bat[1]))
    annonce = ecran.get("/ecrans/moi/communaute").json()["annonce"]
    assert annonce["id"] == une and annonce["gratuit"] is True and annonce["prix"] is None
    assert annonce["photos"] == [f"/ecrans/moi/communaute/annonces/{une}/photos/0"]
    r = ecran.get(annonce["photos"][0])
    assert r.status_code == 200 and r.content == b"\xff\xd8\xff\xe0jpeg"
    for refuse in (
        f"/ecrans/moi/communaute/annonces/{une}/photos/1",
        f"/ecrans/moi/communaute/annonces/{ailleurs}/photos/0",
    ):
        assert ecran.get(refuse).status_code == 404, refuse

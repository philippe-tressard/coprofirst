"""Le Fil public d'un écran de hall (#3159) — ce qui est REÇU, et la règle « lu de tous ».

Un écran de hall est un lieu lu par tous (`standards/03` §2 bis) : chaque test lit la
réponse — clés, valeurs, absences (`standards/04` §14) —, jamais le seul 200. Le jeton
vient du vrai parcours d'appairage (`aides_appareils.jeton_d_ecran`).

La règle de sortie (`ecran_fil.lue_de_tous`) se juge aussi contre le corpus de la
pastille de lecture (`donnees/lecture_pastille.json`), que `test_lecture_pastille.py`
tient contre `ticket_visible` : une affaire que l'écran servirait sans être lue de
chaque profil résident du périmètre fait échouer ici.
"""

from __future__ import annotations

import json
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.models.communaute import FluxMasque
from app.models.core import RoleUtilisateur, Ticket
from app.models.tickets import TicketEvolution
from app.models.ecrans import Ecran
from app.routers.flux import _FENETRE_JOURS
from app.utils import ecran_fil, horloge
from tests.aides_appareils import jeton_d_ecran
from tests.aides_base import compte
from tests.aides_http import base_http, client_http
from tests.aides_lecture_pastille import CAS, STATUTS, ticket_du_cas

#: Ce qui ne doit JAMAIS paraître dans le hall : l'auteur, son adresse (son début :
#: `compte` la complète d'un suffixe unique).
AUTEUR = "Zorglubienne"
ADRESSE = "zorglubienne-hall"
#: La liste blanche de ce qu'un écran reçoit d'un élément du Fil — exacte.
CHAMPS = {
    "id",
    "rubrique",
    "rubrique_libelle",
    "registre",
    "titre",
    "detail",
    "date",
    "jour",
    "echeance",
    "perimetre_libelle",
    "photos",
    "lien",
}
TOUS = [s.value for s in STATUTS]


@pytest.fixture()
def moteur(batiments):
    with base_http() as m:
        yield m


@pytest.fixture()
def bat(batiments):
    return f"bat:{batiments[0]}", f"bat:{batiments[1]}"


def _ecran(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _affaire(moteur, titre: str, perimetres: list[str], **champs) -> int:
    valeurs = {
        "categorie": "actualite",
        "description": "<p>Coupure <b>d'eau</b> au niveau -1</p>",
        "public_cible": json.dumps(["résidents"], ensure_ascii=False),
    }
    valeurs.update(champs)
    with Session(moteur) as s:
        auteur = compte(s, prefixe=ADRESSE, nom=AUTEUR, prenom="Test")
        t = Ticket(
            numero=f"H-{uuid.uuid4().hex[:8]}",
            titre=titre,
            auteur_id=auteur.id,
            perimetre_cible=json.dumps(perimetres, ensure_ascii=False),
            **valeurs,
        )
        s.add(t)
        s.commit()
        return t.id


# ── La règle, contre le corpus de la pastille ───────────────────────────────


def test_une_affaire_servie_est_lue_de_chaque_profil_du_perimetre(batiments):
    """Le corpus dit qui lit chaque cas dans son périmètre ; l'écran ne sert que « tous »."""
    ecran = Ecran(
        nom="Hall", perimetre=f"bat:{batiments[0]}", empreinte="x", expire_le=horloge.maintenant()
    )
    servis, refuses = [], []
    for cas in (c for c in CAS if "objet" not in c):
        ticket = ticket_du_cas(cas, batiments[0], auteur_id=-1)
        (servis if ecran_fil.lue_de_tous(ticket, ecran) else refuses).append(cas)
    #  Cas zéro (`standards/04` §2) : une règle qui refuse tout passerait sans rien prouver.
    assert len(servis) >= 3 and len(refuses) >= 10, (len(servis), len(refuses))
    fautifs = [c["nom"] for c in servis if c["lecteurs"] != TOUS]
    assert not fautifs, f"servis au hall sans être lus de tous les profils : {fautifs}"
    #  Le sens inverse : rien de ce que la pastille réserve n'y va.
    assert all(not c["confidentiel"] and not c["reserve_perimetre"] for c in servis)


def test_la_fenetre_est_celle_du_fil():
    assert ecran_fil.FENETRE_JOURS == _FENETRE_JOURS


# ── Ce que l'écran reçoit ───────────────────────────────────────────────────


def test_l_ecran_ne_recoit_que_ce_que_tout_resident_de_son_perimetre_lit(moteur, bat):
    pour_tous = _affaire(moteur, "Coupure d'eau", ["résidence"])
    pour_son_bat = _affaire(moteur, "Ascenseur", [bat[1]])
    _affaire(moteur, "Autre bâtiment", [bat[0]])
    _affaire(moteur, "Confidentielle", ["résidence"], confidentiel=True)
    _affaire(moteur, "Réservée au périmètre", [bat[1]], reserve_perimetre=True)
    _affaire(moteur, "Aux copropriétaires", ["résidence"], public_cible='["copropriétaires"]')
    _affaire(moteur, "Au conseil", ["résidence"], public_cible='["conseil_syndical"]')
    _affaire(moteur, "Illisible", ["résidence"], public_cible="pas du json")
    _affaire(moteur, "Archivée", ["résidence"], archive_manuel=True)
    _affaire(moteur, "Annulée", ["résidence"], categorie="panne", statut="annulé")
    masquee = _affaire(moteur, "Masquée par l'admin", ["résidence"])
    with Session(moteur) as s:
        s.add(FluxMasque(item_id=f"tk_{masquee}"))
        s.commit()

    r = _ecran(jeton_d_ecran(moteur, perimetre=bat[1])).get("/ecrans/moi/fil")
    assert r.status_code == 200, r.text
    recus = r.json()
    assert sorted(e["id"] for e in recus) == sorted([f"tk_{pour_tous}", f"tk_{pour_son_bat}"])
    for e in recus:
        assert set(e) == CHAMPS, e
        assert e["detail"] == "Coupure d'eau au niveau -1", "le texte sort sans balise"
        assert e["rubrique"] == "actualite" and e["lien"] == f"/tickets/{e['id'][3:]}"
    for interdit in (AUTEUR, ADRESSE, "auteur", "me_concerne", "public_cible", "peut_"):
        assert interdit not in r.text, f"« {interdit} » servi à l'écran du hall"


@pytest.mark.parametrize("type_suite", ["commentaire", "reponse"])
def test_une_carte_de_suite_masquee_au_fil_ne_parait_pas_au_hall(moteur, type_suite):
    """#3173 : la carte d'une affaire SUIVIE porte au Fil l'identifiant de sa suite
    (`tk_com_<n>`, `tk_rep_<n>`) ; l'administrateur qui la masque retire l'affaire du hall."""
    suivie = _affaire(moteur, "Panne suivie", ["résidence"], categorie="panne")
    visible = _affaire(moteur, "Panne visible", ["résidence"], categorie="panne")
    with Session(moteur) as s:
        suite = TicketEvolution(ticket_id=suivie, type=type_suite, contenu="Demain.")
        s.add(suite)
        s.commit()
        s.refresh(suite)
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    (carte,) = [
        i for i in conseil.get("/flux").json()["items"] if i["meta"].get("ticket_id") == suivie
    ]
    assert carte["id"] != f"tk_{suivie}", (
        "la carte d'une affaire suivie porte l'identifiant de sa suite"
    )
    with Session(moteur) as s:
        s.add(FluxMasque(item_id=carte["id"]))
        s.commit()
    assert carte["id"] not in {i["id"] for i in conseil.get("/flux").json()["items"]}
    recus = {e["id"] for e in _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()}
    assert recus == {f"tk_{visible}"}, recus


def test_les_identifiants_sont_ceux_du_fil(moteur, bat):
    """L'app connaît les cartes par leur identifiant du Fil : le même, pour le même objet."""
    tid = _affaire(moteur, "Coupure d'eau", ["résidence"])
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fil = {i["id"] for i in conseil.get("/flux").json()["items"]}
    (recu,) = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()
    assert recu["id"] == f"tk_{tid}" and recu["id"] in fil, (recu["id"], fil)


def test_le_registre_est_servi_et_le_plus_grave_l_emporte(moteur):
    urgente_epinglee = _affaire(moteur, "Fuite", ["résidence"], priorite="haute", epingle=True)
    epinglee = _affaire(moteur, "AG le 15", ["résidence"], epingle=True)
    ordinaire = _affaire(moteur, "Encombrants", ["résidence"])
    resolue = _affaire(moteur, "Panne réparée", ["résidence"], priorite="haute", statut="résolu")
    recus = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()
    registres = {e["id"]: e["registre"] for e in recus}
    assert registres == {
        f"tk_{urgente_epinglee}": "urgent",
        f"tk_{epinglee}": "epingle",
        f"tk_{ordinaire}": "fil",
        f"tk_{resolue}": "fil",
    }
    #  L'ordre servi : urgences, épinglés, puis le reste.
    assert [e["registre"] for e in recus] == ["urgent", "epingle", "fil", "fil"]


def test_le_fil_et_l_ecran_rendent_le_meme_registre_pour_le_meme_objet(moteur):
    """Une règle, deux lecteurs (#3169) : la carte du Fil et l'élément de l'écran d'un même
    objet ont le même registre — dont les deux cas où l'écran divergeait (v3.129.0)."""
    panne = {"categorie": "panne"}
    actualite_urgente = _affaire(
        moteur, "Actu urgente", ["résidence"], priorite="haute", epingle=True
    )
    actualite_epinglee = _affaire(moteur, "Actu épinglée", ["résidence"], epingle=True)
    panne_urgente = _affaire(moteur, "Panne urgente", ["résidence"], priorite="haute", **panne)
    panne_suivie = _affaire(moteur, "Panne suivie", ["résidence"], priorite="haute", **panne)
    panne_epinglee = _affaire(moteur, "Panne épinglée", ["résidence"], epingle=True, **panne)
    with Session(moteur) as s:
        s.add(TicketEvolution(ticket_id=panne_suivie, type="commentaire", contenu="Demain."))
        s.commit()
    attendus = {
        f"tk_{actualite_urgente}": "urgent",
        f"tk_{actualite_epinglee}": "epingle",
        f"tk_{panne_urgente}": "urgent",
        #  Les deux cas où l'écran divergeait du site : une suite sort une affaire du
        #  bandeau des urgences ; une affaire suivie épinglée reste au fil.
        f"tk_{panne_suivie}": "fil",
        f"tk_{panne_epinglee}": "fil",
    }
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    #  Au Fil, la carte d'une affaire SUIVIE porte l'identifiant de sa suite (`tk_com_<n>`) :
    #  la carte se retrouve par l'affaire qu'elle raconte.
    au_fil = {
        f"tk_{i['meta']['ticket_id']}": i["registre"]
        for i in conseil.get("/flux").json()["items"]
        if i["meta"].get("ticket_id")
    }
    ecran = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()
    a_l_ecran = {e["id"]: e["registre"] for e in ecran}
    assert {k: au_fil.get(k) for k in attendus} == attendus, au_fil
    assert {k: a_l_ecran.get(k) for k in attendus} == attendus, a_l_ecran


def test_au_dela_de_trois_urgences_les_plus_anciennes_retombent(moteur):
    maintenant = horloge.maintenant()
    ids = [
        _affaire(
            moteur,
            f"Urgence {n}",
            ["résidence"],
            priorite="haute",
            cree_le=maintenant - timedelta(hours=n),
        )
        for n in range(4)
    ]
    recus = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()
    registres = {e["id"]: e["registre"] for e in recus}
    assert [registres[f"tk_{i}"] for i in ids] == ["urgent", "urgent", "urgent", "fil"]


def test_l_echeance_et_le_jour_sont_servis(moteur):
    debut = horloge.maintenant() + timedelta(days=8)
    _affaire(moteur, "Ravalement", ["résidence"], debut=debut)
    (recu,) = _ecran(jeton_d_ecran(moteur)).get("/ecrans/moi/fil").json()
    assert recu["echeance"]["etat"] == "a_venir" and recu["echeance"]["libelle"].startswith("J-")
    assert recu["jour"] == horloge.jour_civil(horloge.maintenant()).isoformat()


# ── Les photos, par leur rang ───────────────────────────────────────────────


def test_l_ecran_lit_les_photos_d_un_element_servi_et_aucune_autre(moteur, bat, disque_jetable):
    (disque_jetable / "tickets").mkdir()
    (disque_jetable / "tickets" / "fuite.jpg").write_bytes(b"\xff\xd8\xff\xe0jpeg")
    (disque_jetable / "tickets" / "devis.pdf").write_bytes(b"%PDF-1.4 secret")
    pieces = json.dumps(["/uploads/tickets/fuite.jpg", "/uploads/tickets/devis.pdf"])
    visible = _affaire(moteur, "Visible", [bat[1]], photos_urls=pieces)
    ailleurs = _affaire(moteur, "Ailleurs", [bat[0]], photos_urls=pieces)
    confidentielle = _affaire(
        moteur, "Confidentielle", [bat[1]], photos_urls=pieces, confidentiel=True
    )
    ecran = _ecran(jeton_d_ecran(moteur, perimetre=bat[1]))
    (recu,) = ecran.get("/ecrans/moi/fil").json()
    #  Le document n'est pas une photo : il n'a pas de rang.
    assert recu["photos"] == [f"/ecrans/moi/fil/tk_{visible}/photos/0"]
    r = ecran.get(recu["photos"][0])
    assert r.status_code == 200 and r.content == b"\xff\xd8\xff\xe0jpeg"
    assert r.headers["content-type"].startswith("image/")
    for refuse in (
        f"/ecrans/moi/fil/tk_{visible}/photos/1",
        f"/ecrans/moi/fil/tk_{ailleurs}/photos/0",
        f"/ecrans/moi/fil/tk_{confidentielle}/photos/0",
        f"/ecrans/moi/fil/ann_{visible}/photos/0",
        "/ecrans/moi/fil/tk_abc/photos/0",
        "/ecrans/moi/fil/tk_²/photos/0",
    ):
        assert ecran.get(refuse).status_code == 404, refuse


def test_sans_jeton_ni_session_rien_ne_se_lit(moteur):
    _affaire(moteur, "Coupure d'eau", ["résidence"])
    assert TestClient(app).get("/ecrans/moi/fil").status_code == 401
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    #  La route est celle d'un écran : une session de personne n'y lit rien.
    assert conseil.get("/ecrans/moi/fil").status_code in (401, 403)

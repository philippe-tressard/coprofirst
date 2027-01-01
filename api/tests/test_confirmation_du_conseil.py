"""Ce qui attend le conseil, et ce qu'il en lit (#4456).

- le nom saisi sur un bail se compare de la même façon sur chaque chemin du rattachement ;
- ce que la règle fait attendre se décide à l'écran, ou l'alerte nomme le geste qui existe ;
- avant la validation, la carte dit ce que la validation fera.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.core import LotImport, RoleUtilisateur, StatutUtilisateur, TypeLot, Utilisateur
from app.utils.annonce_compte import annonce_validation
from app.utils.auto_match_service import auto_match_pour_utilisateur
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_second_locataire import (
    ROUTE,
    alertes,
    bailleur,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    gestionnaire,
    lire,
    locataire,
    logement,
    lots_de,
    nouveau,
    refs,
)
from tests.aides_sources import modules_app

pytestmark = pytest.mark.usefixtures("heure_hostile")

ECRAN = "Deux locataires sur un même lot"
AU_FICHIER = "Admin › Imports"
A_LA_MAIN = "Locataire à rattacher à la main"

#: Ce qui rapproche deux noms (`utils/rapprochement_noms`, `utils/nom_valide`).
COMPARENT = (
    "_matches_user",
    "_user_keys",
    "cles_de(",
    "meme_famille",
    "nomme_la_personne",
    "rien_que_son_nom",
)

#: Nom et prénom saisis sur le bail, face à Zoé Leroy : le conseil répond-il d'abord ?
SAISIS = [
    ("Leroy", "Zoé", False),
    ("Leroy", None, False),
    ("LEROY Zoé", None, False),
    ("M. et Mme Leroy", None, False),
    ("Le Roy", "Zoé", False),
    ("Martin-Leroy", "Zoé", False),
    ("Durand et Leroy", None, False),
    ("Durand", "Leroy", True),
    ("Durand", "Zoé", True),
    ("Durand Leroy", None, True),
    ("Zoé", None, True),
    ("—", None, True),
]


def _bail(s, lot, nom=None, prenom=None, bailleur_id=None) -> LocationBail:
    bail = LocationBail(
        lot_id=lot.id, locataire_nom=nom, locataire_prenom=prenom, bailleur_id=bailleur_id
    )
    s.add(bail)
    s.commit()
    return bail


def _repondre(moteur, lots: list[int]):
    """Zoé Leroy, inscrite, répond dans « Mes lots »."""
    http, ident = client_http(
        moteur,
        RoleUtilisateur.résident,
        nom="Leroy",
        prenom="Zoé",
        statut=StatutUtilisateur.locataire,
        nom_proprietaire="Martin",
    )
    return http.post("/lots/ma-location", json={"lot_ids": lots}), ident


@pytest.mark.parametrize(("nom", "prenom", "attend"), SAISIS)
@pytest.mark.parametrize("inscrit", [True, False])
def test_le_nom_du_bail_decide_a_la_validation(moteur, nom, prenom, attend, inscrit):
    """Que son bailleur soit inscrit, ou seulement au fichier des lots."""
    with Session(moteur) as s:
        lot = logement(s)
        bail = _bail(s, lot, nom, prenom, bailleur(s, lot) if inscrit else None)
        second = nouveau(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        s.refresh(bail)
        assert fait["rattache"] + fait["lots_d_office"] == int(not attend)
        assert bail.locataire_id == (None if attend else second.id)
        assert bail.locataire_nom == (nom if attend else None)
        assert not (attend and lots_de(s, second.id))


@pytest.mark.parametrize(("nom", "prenom", "attend"), SAISIS)
def test_le_nom_du_bail_decide_dans_mes_lots(moteur, nom, prenom, attend):
    with Session(moteur) as s:
        lot = logement(s)
        bail_id, lot_id = _bail(s, lot, nom, prenom).id, lot.id
    reponse, ident = _repondre(moteur, [lot_id])
    assert reponse.status_code == (409 if attend else 200), reponse.text
    with Session(moteur) as s:
        assert lots_de(s, ident) == (set() if attend else {lot_id})
        assert s.get(LocationBail, bail_id).locataire_id == (None if attend else ident)


def test_une_seule_reponse_pour_les_deux_logements(moteur):
    """Ce qui attend le conseil attend sur tous les chemins."""
    with Session(moteur) as s:
        lot, autre = logement(s), logement(s, "14")
        ligne = s.exec(select(LotImport).where(LotImport.lot_id == lot.id)).one()
        ligne.nom_coproprietaire = "MOREL Anne"
        s.add(ligne)
        _bail(s, lot, "Durand", "Luc", bailleur(s, lot, autre))
        second = nouveau(s)
        fait = auto_match_pour_utilisateur(second, s)
        assert (fait["rattache"], fait["lots_d_office"]) == (0, 0)
        assert lots_de(s, second.id) == set()


def test_le_conseil_confirme_depuis_l_ecran(moteur, cs):
    """Du rattachement qui attend à « Même foyer »."""
    with Session(moteur) as s:
        lot = logement(s)
        gestionnaire(s)
        bail = _bail(s, lot, bailleur_id=bailleur(s, lot))
        locataire(s, "Durand", "Luc", lot)
        second = nouveau(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        s.refresh(bail)
        assert (fait["rattache"], bail.locataire_id) == (0, None)
        (alerte,) = alertes(s)
        assert ECRAN in alerte
        qui, lot_id = second.id, lot.id
    (cas,) = [
        c
        for c in lire(cs)
        if (c["ancien"]["nom_affiche"], c["nouveau"]["ref"]) == ("Luc DURAND", f"compte:{qui}")
    ]
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}


def test_l_alerte_du_bail_se_dit_une_fois(moteur):
    with Session(moteur) as s:
        lot = logement(s)
        gestionnaire(s)
        _bail(s, lot, "Durand", "Luc", bailleur(s, lot))
        second = nouveau(s)
        for _ in range(2):
            auto_match_pour_utilisateur(second, s)
            s.commit()
        assert len(alertes(s, A_LA_MAIN)) == 1


def _un_seul_logement(s) -> list[int]:
    lot = logement(s)
    locataire(s, "Durand", "Luc", lot)
    return [lot.id]


def _deux_logements(s) -> list[int]:
    lot, _ = logement(s), logement(s, "14")
    locataire(s, "Durand", "Luc", lot)
    return [lot.id]


def _logement_libre_et_cave_louee(s) -> list[int]:
    lot, cave = logement(s), logement(s, "14", TypeLot.cave)
    locataire(s, "Durand", "Luc", cave)
    return [lot.id, cave.id]


def _deux_lots_deux_locataires(s) -> list[int]:
    lot, cave = logement(s), logement(s, "14", TypeLot.cave)
    locataire(s, "Durand", "Luc", lot)
    locataire(s, "Morel", "Anne", cave)
    return [lot.id, cave.id]


def _un_logement_partage_et_deux_caves(s) -> list[int]:
    """Aucun des deux ne loue tout ce qu'elle demande."""
    lot = logement(s)
    caves = [logement(s, n, TypeLot.cave) for n in ("14", "15")]
    locataire(s, "Durand", "Luc", lot, caves[0])
    locataire(s, "Morel", "Anne", lot, caves[1])
    return [lot.id, *(c.id for c in caves)]


@pytest.mark.parametrize(
    ("situation", "a_l_ecran"),
    [
        (_un_seul_logement, True),
        (_deux_logements, False),
        (_logement_libre_et_cave_louee, False),
        (_deux_lots_deux_locataires, False),
        (_un_logement_partage_et_deux_caves, False),
    ],
)
def test_ce_qui_attend_se_decide_quelque_part(moteur, cs, situation, a_l_ecran):
    """L'alerte ne nomme l'écran que si le cas y est, et s'y décide ; sinon, le geste qui existe."""
    with Session(moteur) as s:
        gestionnaire(s)
        lots = situation(s)
    reponse, ident = _repondre(moteur, lots)
    assert reponse.status_code == 409
    with Session(moteur) as s:
        (alerte,) = alertes(s)
        assert all(n in alerte for n in ("12", "14", "15")[: len(lots)])
    assert (ECRAN in alerte, AU_FICHIER in alerte) == (a_l_ecran, not a_l_ecran)
    siens = [c for c in lire(cs) if c["nouveau"]["ref"] == f"compte:{ident}" and c["a_decider"]]
    if a_l_ecran:
        (cas,) = siens
        assert cas["ancien"]["nom_affiche"]
        assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    else:
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        lignes = admin.get("/lots/admin/imports").json()
        for ligne in lignes:
            if ligne["lot_id"] not in lots:
                continue
            chemin = f"/lots/admin/imports/{ligne['id']}"
            occupant = {"user_id": ident, "type_lien": "locataire"}
            assert admin.patch(chemin, json={"utilisateurs": [occupant]}).status_code == 200
            assert admin.post(f"{chemin}/resoudre").status_code == 200
    with Session(moteur) as s:
        assert lots_de(s, ident) == set(lots)


def test_un_bail_parmi_plusieurs_logements_nomme_le_bail(moteur):
    with Session(moteur) as s:
        lot, autre = logement(s), logement(s, "14")
        gestionnaire(s)
        bail = _bail(s, lot, bailleur_id=bailleur(s, lot, autre))
        locataire(s, "Durand", "Luc", lot)
        auto_match_pour_utilisateur(nouveau(s), s)
        s.commit()
        (alerte,) = alertes(s)
        assert ECRAN not in alerte and f"sur le bail {bail.id}" in alerte


@pytest.mark.parametrize(
    ("bail", "compte", "inscrit", "donne"),
    [
        (None, "Durand", True, False),
        (None, "Durand", False, False),
        (None, "Leroy", True, True),
        #  Par le fichier seul, un logement déjà loué ne se donne pas d'office.
        (None, "Leroy", False, False),
        ("Durand", None, True, False),
        ("Leroy", None, True, True),
        ("", None, True, True),
        ("", None, False, False),
    ],
)
def test_la_carte_dit_ce_que_la_validation_fera(moteur, cs, bail, compte, inscrit, donne):
    with Session(moteur) as s:
        lot = logement(s)
        b = bailleur(s, lot) if inscrit else None
        if bail is not None:
            _bail(s, lot, bail or None, "Luc" if bail else None, b)
        if compte:
            locataire(s, compte, "Luc", lot)
        qui = nouveau(s, actif=False).id
    cas = [c for c in lire(cs) if c["nouveau"]["ref"] == f"compte:{qui}"]
    assert all(c["ancien"]["nom_affiche"] for c in cas)
    assert {c["rattache_a_la_validation"] for c in cas} <= {donne}
    assert cas or donne
    with Session(moteur) as s:
        second = s.get(Utilisateur, qui)
        second.actif = True
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert bool(fait["rattache"] or fait["lots_d_office"]) is donne
        assert " à  " not in annonce_validation(fait, second).texte


@pytest.mark.parametrize("en_place", ["Durand", "Leroy"])
def test_valider_le_compte_fait_ce_que_la_carte_disait(moteur, cs, en_place):
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        locataire(s, en_place, "Luc", lot)
        qui, lot_id = nouveau(s, actif=False).id, lot.id
    (cas,) = lire(cs)
    reponse = cs.post(f"/admin/comptes/{qui}/traiter", json={"action": "valider"})
    assert reponse.status_code == 200, reponse.text
    donne = en_place == "Leroy"
    assert cas["rattache_a_la_validation"] is donne
    assert (ECRAN in reponse.json()["annonce"]["texte"]) is not donne
    with Session(moteur) as s:
        assert lots_de(s, qui) == ({lot_id} if donne else set())


def test_le_nom_d_un_bail_ne_se_compare_qu_en_un_lieu():
    """Un second rapprochement du nom saisi répondrait autrement (`utils/nom_du_bail`)."""
    lisent = {
        m.rel
        for m in modules_app()
        if "locataire_nom" in m.source and any(c in m.source for c in COMPARENT)
    }
    assert lisent == {"utils/nom_du_bail.py"}

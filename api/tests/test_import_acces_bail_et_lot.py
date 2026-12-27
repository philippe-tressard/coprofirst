"""Une ligne d'import corrigée ou rattachée : le bail qui avait remis le badge, le copropriétaire
du lot où il va et le locataire qui l'a en main sont ceux d'aujourd'hui (#4169)."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.acces import RemiseAcces
from app.models.bailleur import LocationBail
from app.models.core import Lot, StatutImport, UserLot, Utilisateur
from app.models.ventes import Vente
from app.utils.acces_bail import remettre
from app.utils.fin_de_bail import mettre_fin
from app.utils.rattachement_locataire import lier_locataire, rendre_acces_declares
from app.utils.vente_annulation import motif_de_refus
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_vente import BAILLEUR, vendre, vente_enregistree
from tests.aides_import_acces import (
    REPRENDRE,
    ROUTES,
    bail_de,
    corriger,
    ligne_a_rattacher,
    main_du_badge,
)
from tests.aides_import_acces import cas_fixture, http_fixture  # noqa: F401 — `cas`, `http`


def _remis_par_un_bail(moteur, cas, *, autre_bail=False) -> tuple[int, int | None]:
    """Nouveau a le badge par le bail du lot ; `autre_bail` : il loue aussi l'autre lot."""
    t = cas["type"]
    with Session(moteur) as s:
        s.get(t.modele_import, cas["ligne"]).user_proprietaire_id = cas["Durand"]
        bail = bail_de(s, cas, "Nouveau", "lot")
        second = bail_de(s, cas, "Nouveau", "autre") if autre_bail else None
        remettre(s, t.cle, s.get(t.modele, cas["badge"]), bail, cas["Durand"])
        s.commit()
        return bail.id, second.id if second else None


def _bail_et_gestes(moteur, cas) -> tuple:
    """Le bail qui compte le badge, et ce que disent les traces : (geste, bail)."""
    with Session(moteur) as s:
        traces = s.exec(select(RemiseAcces).order_by(RemiseAcces.id)).all()
        return (
            s.get(cas["type"].modele, cas["badge"]).bail_id,
            [(r.geste, r.bail_id) for r in traces],
        )


def _seconde_ligne(moteur, cas, *, lot="autre", **champs) -> str:
    """Une autre ligne du fichier porte le même code ; rend sa route."""
    t = cas["type"]
    with Session(moteur) as s:
        ligne = t.modele_import(
            nom_proprietaire="MARTIN",
            lot_id=cas[lot],
            statut=StatutImport.en_attente,
            **{t.colonne_code_import: "B1"},
            **champs,
        )
        s.add(ligne)
        s.commit()
        return f"/acces/admin/{ROUTES[t.cle]}/{ligne.id}/resoudre"


def _lier(moteur, cas, compte="Nouveau", lot="autre", nature="locataire") -> None:
    with Session(moteur) as s:
        _coproprietaire(s, cas[compte], cas[lot], nature)


@pytest.mark.parametrize("sur_l_autre", ["bail", "lien"])
def test_le_badge_passe_a_l_autre_lot_du_locataire(moteur, http, cas, sur_l_autre):
    """« Le badge d'un lot suit le bail de CE lot » (#3968) : le bail d'avant ne le compte plus."""
    premier, second = _remis_par_un_bail(moteur, cas, autre_bail=sur_l_autre == "bail")
    if sur_l_autre == "lien":
        _lier(moteur, cas)
    corriger(http, cas, lot_id=cas["autre"])
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)
    suite = [("remis", second)] if second else []
    traces = [("remis", premier), ("rendu", premier), *suite]
    assert _bail_et_gestes(moteur, cas) == (second, traces)


@pytest.mark.parametrize("fin", ["bail d'avant", "lien"])
def test_corrige_vers_l_autre_lot_il_en_suit_le_sort(moteur, http, cas, fin):
    """La fin du bail d'avant ne le reprend plus ; celle du lien au nouveau lot, si."""
    premier, _ = _remis_par_un_bail(moteur, cas)
    _lier(moteur, cas)
    corriger(http, cas, lot_id=cas["autre"])
    with Session(moteur) as s:
        if fin == "lien":
            rendre_acces_declares(s, cas["Nouveau"], cas["autre"])
        else:
            mettre_fin(s, s.get(LocationBail, premier), None, s.get(Utilisateur, cas["Durand"]))
        s.commit()
    main, chez_locataire = main_du_badge(moteur, cas)
    assert (main == cas["Nouveau"], chez_locataire) == (fin != "lien",) * 2


def test_remis_avec_le_logement_il_reste_au_bail_s_il_ne_loue_pas_l_autre_lot(moteur, http, cas):
    """La télécommande d'un parking : aucun autre lien ne la compterait."""
    premier, _ = _remis_par_un_bail(moteur, cas)
    corriger(http, cas, lot_id=cas["autre"], chez_locataire=True)
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)
    assert _bail_et_gestes(moteur, cas) == (premier, [("remis", premier)])


def _bail_sans_compte(moteur, cas) -> int:
    """Le badge est remis au locataire d'un bail dont on ne sait que le nom."""
    t = cas["type"]
    with Session(moteur) as s:
        bail = bail_de(s, cas, None, "lot")
        bail.locataire_nom, bail.locataire_prenom = "Nouveau", "Paul"
        remettre(s, t.cle, s.get(t.modele, cas["badge"]), bail, cas["Durand"])
        s.commit()
        return bail.id


@pytest.mark.parametrize("nomme", [None, "Ancien", "Nouveau"])
def test_une_seconde_ligne_ne_le_retire_pas_au_bail_sans_compte(moteur, http, cas, nomme):
    """La ligne ne nomme personne, quelqu'un qui est parti, ou ce locataire lui-même."""
    bail = _bail_sans_compte(moteur, cas)
    route = _seconde_ligne(
        moteur, cas, lot="lot", chez_locataire=True, user_locataire_id=cas.get(nomme)
    )
    assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (cas["Nouveau"] if nomme == "Nouveau" else None, True)
    assert _bail_et_gestes(moteur, cas) == (bail, [("remis", bail)])


def test_donner_son_compte_au_locataire_du_bail_ne_le_rend_pas(moteur, http, cas):
    bail = _bail_sans_compte(moteur, cas)
    corriger(http, cas, user_locataire_id=cas["Nouveau"])
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)
    assert _bail_et_gestes(moteur, cas) == (bail, [("remis", bail)])


def test_sans_changer_de_lot_il_ne_change_pas_de_bail(moteur, http, cas):
    """Remis avec le logement, pour un lot loué à part : une seconde ligne n'écrit aucun geste."""
    premier, _ = _remis_par_un_bail(moteur, cas, autre_bail=True)
    with Session(moteur) as s:
        s.get(cas["type"].modele, cas["badge"]).lot_id = cas["autre"]
        s.commit()
    route = _seconde_ligne(moteur, cas, chez_locataire=True, user_locataire_id=cas["Nouveau"])
    assert http.post(route).status_code == 200
    assert _bail_et_gestes(moteur, cas) == (premier, [("remis", premier)])


@pytest.mark.parametrize("proprietaire", ["Durand", None])
def test_rattacher_une_seconde_ligne_du_meme_code_le_rend_a_son_bail(
    moteur, http, cas, proprietaire
):
    premier, _ = _remis_par_un_bail(moteur, cas)
    route = _seconde_ligne(moteur, cas, user_proprietaire_id=cas.get(proprietaire))
    assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (cas.get(proprietaire), False)
    assert _bail_et_gestes(moteur, cas) == (None, [("remis", premier), ("rendu", premier)])


def _coproprietaire(s, compte_id, lot_id, nature="bailleur") -> None:
    s.add(UserLot(user_id=compte_id, lot_id=lot_id, type_lien=nature))
    s.commit()


def _repris(moteur, http, cas, geste, *, liens, lot) -> tuple:
    """La ligne nomme Durand ; Nouveau a le badge, au lot `lot`. On le lui reprend."""
    t = cas["type"]
    with Session(moteur) as s:
        for compte, au_lot, nature in liens:
            _coproprietaire(s, cas[compte], cas[au_lot], nature)
        s.get(t.modele_import, cas["ligne"]).user_proprietaire_id = cas["Durand"]
        badge = s.get(t.modele, cas["badge"])
        badge.lot_id, badge.user_id, badge.chez_locataire = cas[lot], cas["Nouveau"], True
        s.commit()
    corriger(http, cas, **geste)
    return main_du_badge(moteur, cas)


@pytest.mark.parametrize("geste", REPRENDRE)
@pytest.mark.parametrize(
    "liens, lot, a_durand",
    [
        pytest.param(
            [("Durand", "lot", "bailleur"), ("Ancien", "autre", "bailleur")],
            "autre",
            False,
            id="badge-passe-au-lot-d-un-autre",
        ),
        pytest.param(
            [("Durand", "lot", "locataire"), ("Ancien", "lot", "propriétaire")],
            "lot",
            False,
            id="vendeur-reste-locataire",
        ),
        pytest.param([("Durand", "lot", "bailleur")], "lot", True, id="son-lot"),
        pytest.param(
            [("Durand", "lot", "mandataire"), ("Ancien", "lot", "bailleur")],
            "lot",
            True,
            id="gestionnaire-du-lot",
        ),
        pytest.param([], "autre", True, id="lot-sans-coproprietaire-inscrit"),
    ],
)
def test_repris_au_locataire_il_va_a_qui_est_du_lot(moteur, http, cas, geste, liens, lot, a_durand):
    apres = _repris(moteur, http, cas, geste, liens=liens, lot=lot)
    assert apres == (cas["Durand"] if a_durand else None, False)


def test_le_proprietaire_choisi_dans_le_geste_est_celui_qui_le_recoit(moteur, http, cas):
    """Le conseil le nomme : son choix vaut, même s'il n'est pas encore rattaché au lot."""
    geste = {"user_proprietaire_id": cas["Nouveau"], "chez_locataire": False}
    assert _repris(moteur, http, cas, geste, liens=[("Durand", "lot", "bailleur")], lot="lot") == (
        cas["Nouveau"],
        False,
    )


@pytest.mark.parametrize("en_place", ["locataire", "bail", "bailleur", None])
def test_lier_un_locataire_ne_prend_pas_le_badge_d_un_autre_en_place(moteur, cas, en_place):
    """Deux colocataires : chacun garde le sien. Celui d'un locataire parti, ou devenu
    propriétaire du lot qu'il loue à son tour, passe au nouveau."""
    with Session(moteur) as s:
        badge = s.get(cas["type"].modele, cas["badge"])
        badge.user_id, badge.chez_locataire = cas["Nouveau"], True
        if en_place == "bail":
            bail_de(s, cas, "Nouveau", "lot")
        elif en_place:
            s.add(UserLot(user_id=cas["Nouveau"], lot_id=cas["lot"], type_lien=en_place))
        s.commit()
        remis = lier_locataire(s, cas["Durand"], [s.get(Lot, cas["lot"])])
        s.commit()
    garde = en_place in ("locataire", "bail")
    assert remis[cas["type"].cle] == (0 if garde else 1)
    assert main_du_badge(moteur, cas) == (cas["Nouveau" if garde else "Durand"], True)


def test_revenu_par_un_bail_sur_un_lot_vendu_il_recoit_le_badge(moteur, http, cas):
    """Son lien d'avant est éteint et le lot s'est vendu : c'est le bail qui dit qu'il est là."""
    route = ligne_a_rattacher(moteur, cas)
    with Session(moteur) as s:
        lot, vendeur = s.get(Lot, cas["lot"]), s.get(Utilisateur, cas["Durand"])
        vente_enregistree(s, [lot], vendeurs=[vendeur])
        bail_de(s, cas, "Ancien", "lot")
        s.commit()
    assert http.post(route).json()["deja_partis"] == []
    assert main_du_badge(moteur, cas) == (cas["Ancien"], True)


@pytest.mark.parametrize("geste", ["autre lot", "chez un locataire"])
def test_l_annulation_d_une_vente_voit_qu_une_ligne_a_deplace_le_badge(moteur, http, cas, geste):
    """Une correction d'import ne date pas le geste : c'est la place du badge qui le dit."""
    t = cas["type"]
    with Session(moteur) as s:
        vendeur = s.get(Utilisateur, cas["Durand"])
        vendeur.statut = BAILLEUR
        s.add(UserLot(user_id=cas["Durand"], lot_id=cas["lot"], type_lien="bailleur"))
        s.add(UserLot(user_id=cas["Ancien"], lot_id=cas["autre"], type_lien="bailleur"))
        for chose in (s.get(t.modele, cas["badge"]), s.get(t.modele_import, cas["ligne"])):
            chose.chez_locataire = False
        s.get(t.modele, cas["badge"]).user_id = cas["Durand"]
        s.get(t.modele_import, cas["ligne"]).user_proprietaire_id = cas["Durand"]
        s.commit()
        vente = vendre(s, [s.get(Lot, cas["lot"])], [vendeur], [("Martin", "Zoé")]).id
        assert motif_de_refus(s, s.get(Vente, vente)) is None
    corriger(
        http,
        cas,
        **({"lot_id": cas["autre"]} if geste == "autre lot" else {"chez_locataire": True}),
    )
    with Session(moteur) as s:
        assert "badge" in motif_de_refus(s, s.get(Vente, vente))

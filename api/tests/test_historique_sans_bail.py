"""Ce qui se fait sur un lot loué SANS bail se lit : son bailleur, le conseil, le locataire (#4485).

La politique de confidentialité promet aux trois l'historique « des baux et des lots loués »
(`CONSERVATION_HISTORIQUE_LOCATIONS`). Un bail a sa page ; un lot loué sans bail n'en a pas, et ce
que le conseil y décidait — « Même foyer », le compte qu'il y rattache — ne se lisait nulle part.

Ce que le test tient :

- chaque geste, joué par sa vraie route, se lit des trois, avec son auteur et sa date ;
- chaque nature de `NatureGeste`, même à venir, a son lecteur — et sa phrase ;
- seul un lot rendu ou retiré se range parmi les lots rendus ;
- personne d'autre ne lit, et le locataire n'y apprend le nom d'aucun autre ;
- une écriture sans bail ajoutée au code se joue ici, ou le test échoue.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import pytest
from sqlmodel import Session, col, select

from app.models.bailleur import GesteBail, NatureGeste
from app.models.copropriete import Lot, TypeLot
from app.models.core import RoleUtilisateur, TypeLien, Utilisateur
from app.utils.noms import nom_auteur
from tests.aides_http import (
    client_du_compte,
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import rattacher_au_lot
from tests.aides_second_locataire import ROUTE, lire, locataire, logement, nouveau, refs
from tests.aides_sources import appelants
from tests.aides_vente import BAILLEUR, compte_de, vendre

pytestmark = pytest.mark.usefixtures("heure_hostile")

#: Les deux listes de chaque lecteur : les lots rendus ou retirés, puis tout le reste.
LISTES = {
    "bailleur": ("/bailleur/lots-rendus", "/bailleur/lots-sans-bail"),
    "conseil": ("/bailleur/lots-rendus-du-conseil", "/bailleur/lots-sans-bail-du-conseil"),
    "locataire": ("/bailleur/mes-lots-rendus", "/bailleur/mes-lots-sans-bail"),
}
#: Les deux natures qui rendent ou retirent un lot — écrites ici, pas lues dans le code.
RETOURS = {"rendu_par_locataire", "retire"}


@dataclass
class Scene:
    """Un logement et une cave sans bail : Luc y loue le logement ; Zoé les deux, ou rien encore."""

    moteur: object
    logement: int
    cave: int
    bailleurs: list[int]
    luc: int
    zoe: int
    cs: object
    membre: int

    def lignes(self) -> list[GesteBail]:
        """Ce que la base garde de ces lots, sans bail."""
        with Session(self.moteur) as s:
            return list(s.exec(select(GesteBail).where(col(GesteBail.bail_id).is_(None))).all())

    def lecteurs(self) -> list[tuple[str, object]]:
        """Ceux que la politique nomme, chaque copropriétaire du lot compris."""
        return [
            *[("bailleur", client_du_compte(b)) for b in self.bailleurs],
            ("conseil", self.cs),
            ("locataire", client_du_compte(self.zoe)),
        ]


def _scene(moteur, *, zoe_au_lot: bool, bailleurs: int = 1) -> Scene:
    cs, membre = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        appartement, cave = logement(s, "12"), logement(s, "40", TypeLot.cave)
        proprietaires = [
            compte_de(s, "Martin", BAILLEUR, prenom=prenom) for prenom in ("Paul", "Anne")
        ][:bailleurs]
        for p in proprietaires:
            for lot in (appartement, cave):
                rattacher_au_lot(s, p, lot, TypeLien.bailleur)
        luc = locataire(s, "Durand", "Luc", appartement)
        zoe = nouveau(s)
        if zoe_au_lot:
            for lot in (appartement, cave):
                rattacher_au_lot(s, zoe, lot, TypeLien.locataire)
        ids = [p.id for p in proprietaires]
        return Scene(moteur, appartement.id, cave.id, ids, luc.id, zoe.id, cs, membre)


def _listes(qui: str, http, langue: str = "fr") -> list[list[dict]]:
    """Ses deux listes, lot par lot."""
    lues = []
    for route in LISTES[qui]:
        reponse = http.get(route, headers={"Accept-Language": langue})
        assert reponse.status_code == 200, f"{qui} ne lit pas {route} : {reponse.text}"
        lues.append(reponse.json())
    return lues


def _dites(lots: list[dict]) -> list[tuple]:
    return sorted(
        (lot["lot_id"], ligne["auteur"], datetime.fromisoformat(ligne["le"]).replace(tzinfo=None))
        for lot in lots
        for ligne in lot["historique"]
    )


def _textes(listes: list[list[dict]]) -> set[str]:
    return {ligne["texte"] for lots in listes for lot in lots for ligne in lot["historique"]}


# ── Les gestes, par leurs vraies routes ──────────────────────────────────────


def _meme_foyer(scene: Scene) -> None:
    (cas,) = lire(scene.cs)
    reponse = scene.cs.post(f"{ROUTE}/meme-foyer", json=refs(cas))
    assert reponse.status_code == 200, reponse.text


def _depart_de_luc(scene: Scene) -> None:
    (cas,) = lire(scene.cs)
    corps = {**refs(cas), "parti": f"compte:{scene.luc}"}
    assert scene.cs.post(f"{ROUTE}/depart", json=corps).status_code == 200


def _rendre_la_cave(scene: Scene) -> None:
    reponse = client_du_compte(scene.zoe).post(
        f"/bailleur/mes-lots-loues/{scene.cave}/rendre", json={"motif": "rendu"}
    )
    assert reponse.status_code == 204, reponse.text


def _retirer_la_cave(scene: Scene) -> None:
    reponse = client_du_compte(scene.bailleurs[0]).post(
        f"/bailleur/lots/{scene.cave}/locataires/{scene.zoe}/retirer", json={}
    )
    assert reponse.status_code == 204, reponse.text


@dataclass(frozen=True)
class Geste:
    faire: Callable[[Scene], None]
    zoe_au_lot: bool
    #: Ce qu'il écrit sans bail.
    natures: set[str]
    #: Les fonctions de `app/` qui l'écrivent.
    ecrit_par: set[tuple[str, str]]


_GESTES = "utils/second_locataire/gestes.py"
ENTREE, FOYER = (_GESTES, "_faire_entrer"), (_GESTES, "meme_foyer")
RETOUR = ("utils/retour_lot.py", "defaire_le_lien")
GESTES = {
    "même foyer, déjà au lot": Geste(_meme_foyer, True, {"meme_foyer"}, {FOYER}),
    "même foyer, sans lot encore": Geste(
        _meme_foyer, False, {"locataire_inscrit", "meme_foyer"}, {ENTREE, FOYER}
    ),
    "départ du premier, le second entre": Geste(
        _depart_de_luc, False, {"locataire_inscrit"}, {ENTREE}
    ),
    "lot rendu par le locataire": Geste(_rendre_la_cave, True, {"rendu_par_locataire"}, {RETOUR}),
    "lot retiré par le bailleur": Geste(_retirer_la_cave, True, {"retire"}, {RETOUR}),
}


@pytest.mark.parametrize("bailleurs", [1, 2])
@pytest.mark.parametrize("nom", GESTES)
def test_chaque_geste_se_lit_du_bailleur_du_conseil_et_du_locataire(moteur, nom, bailleurs):
    geste = GESTES[nom]
    scene = _scene(moteur, zoe_au_lot=geste.zoe_au_lot, bailleurs=bailleurs)
    geste.faire(scene)
    ecrites = scene.lignes()
    assert {g.geste for g in ecrites} == geste.natures
    with Session(moteur) as s:
        attendues = [
            sorted(
                (g.lot_id, nom_auteur(s.get(Utilisateur, g.acteur_id)), g.le)
                for g in ecrites
                if (g.geste in RETOURS) is retour
            )
            for retour in (True, False)
        ]
    for qui, http in scene.lecteurs():
        rendus, reste = _listes(qui, http)
        assert [_dites(rendus), _dites(reste)] == attendues, f"{qui} ne lit pas tout"
        nommes = {lot["locataire"] for lot in [*rendus, *reste]}
        assert nommes == ({None} if qui == "locataire" else {"Zoé LEROY"})
        #  Il n'y a pas de bail : aucune ligne n'en annonce un, dans aucune des deux langues.
        francais, anglais = _textes([rendus, reste]), _textes(_listes(qui, http, "en"))
        assert not [t for t in francais | anglais if re.search(r"\b(bail|lease)\b", t)]
        assert anglais and not anglais & francais, "une phrase n'est pas traduite"


@pytest.mark.parametrize("nom", GESTES)
def test_personne_d_autre_ne_le_lit_et_le_locataire_n_apprend_aucun_nom(moteur, nom):
    geste = GESTES[nom]
    scene = _scene(moteur, zoe_au_lot=geste.zoe_au_lot)
    with Session(moteur) as s:
        ailleurs = logement(s, "99")
        voisin = compte_de(s, "Voisin", BAILLEUR, prenom="Jean")
        rattacher_au_lot(s, voisin, ailleurs, TypeLien.bailleur)
        autre = locataire(s, "Morel", "Anne", ailleurs)
        autres = [("bailleur", voisin.id), ("locataire", autre.id)]
    geste.faire(scene)
    #  Luc partage le logement : la ligne est celle de Zoé, il ne la lit pas.
    for qui, ident in [*autres, ("locataire", scene.luc)]:
        assert _listes(qui, client_du_compte(ident)) == [[], []], qui
    anonyme, _ = client_http(moteur, None)
    zoe = client_du_compte(scene.zoe)
    for qui, routes in LISTES.items():
        for route in routes:
            assert anonyme.get(route).status_code == 401
            lue = zoe.get(route)
            if qui != "locataire":
                assert lue.status_code == 403, route
                continue
            assert lue.status_code == 200
            assert "DURAND" not in lue.text.upper() and "compte:" not in lue.text


def test_chaque_nature_de_geste_a_ses_trois_lecteurs_et_sa_phrase(moteur):
    """Une nature ajoutée à `NatureGeste` se lit ici dès son premier jour."""
    scene = _scene(moteur, zoe_au_lot=True)
    with Session(moteur) as s:
        s.add_all(
            GesteBail(
                lot_id=scene.logement,
                geste=nature.value,
                acteur_id=scene.membre,
                bailleur_id=scene.bailleurs[0],
                locataire_id=scene.zoe,
            )
            for nature in NatureGeste
        )
        s.commit()
    for qui, http in scene.lecteurs():
        (rendu,), (reste,) = _listes(qui, http)
        textes = [[ligne["texte"] for ligne in lot["historique"]] for lot in (rendu, reste)]
        assert sorted(textes[0]) == ["Lot rendu par le locataire", "Lot retiré au locataire"]
        assert len(textes[1]) == len(NatureGeste) - len(RETOURS), qui
        assert "Autre geste" not in textes[1]


def test_celui_qui_achete_le_lot_ne_lit_rien_d_avant_la_vente(moteur):
    scene = _scene(moteur, zoe_au_lot=True)
    _meme_foyer(scene)
    with Session(moteur) as s:
        lots = [s.get(Lot, i) for i in (scene.logement, scene.cave)]
        vendeur = s.get(Utilisateur, scene.bailleurs[0])
        acheteur = compte_de(s, "Nouveau", BAILLEUR)
        vendre(s, lots, [vendeur], [acheteur])
        ident = acheteur.id
    assert _listes("bailleur", client_du_compte(ident)) == [[], []]
    assert [len(x) for x in _listes("conseil", scene.cs)] == [0, 1]


def test_chaque_ecriture_sans_bail_est_jouee_ici():
    """Le lot, son bailleur, son locataire s'assemblent à une seule porte, qui dit à qui la ligne
    se lit ; qui l'emploie s'ajoute à `GESTES`, et ses trois lecteurs s'éprouvent."""
    #  Aucune ligne ne s'écrit à côté de `tracer`, qui demande un bail ou ce repère.
    assert set(appelants("GesteBail")) == {("utils/historique_bail.py", "tracer")}
    assert set(appelants("SansBail")) == {("utils/bailleur_du_lot.py", "lot_sans_bail")}
    jouees = {qui for geste in GESTES.values() for qui in geste.ecrit_par}
    assert set(appelants("lot_sans_bail")) == jouees

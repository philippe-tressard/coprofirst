"""Qui lit, après une vente, la fiche de la personne à qui un badge est confié (#4181).

Par de vraies requêtes, sur « Mes lots & accès », « Ma fiche » et son PDF : qui entre par la
vente d'une part lit que le badge est confié, sans la fonction, le nom ni les coordonnées ; le
copropriétaire resté et le conseil lisent tout ; une fiche d'après la vente se lit de tous.

Personnes, codes et coordonnées fictifs.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.acces import PersonneExterieure
from app.models.core import RoleUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.copropriete import Lot
from app.models.ventes import Vente
from app.routers.admin.fiches_assemblage import fiche_de_soi
from app.routers.admin.fiches_pdf import html_fiche_personne
from app.utils import horloge
from app.utils.purge_ventes import effacer_les_ventes_echues
from app.utils.vente_annulation import annuler
from tests.aides_badges import TYPES, _badge, _compte, _lier, _lot
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import conseil
from tests.aides_vente import vendre

INFIRMIERE = {
    "fonction": "Infirmière",
    "nom": "Odile MERCIER",
    "telephone": "06 00 00 00 00",
    "courriel": "infirmiere@exemple.test",
}
FILS = {"fonction": "Fils", "nom": "Luc FAURE", "telephone": None, "courriel": None}
NEUTRE = {
    "fonction": "Confié avant la vente",
    "nom": "nom connu du conseil syndical",
    "telephone": None,
    "courriel": None,
    "masquee": True,
}
_MES = {"vigik": "mes-vigiks", "telecommande": "mes-telecommandes"}


class Cas:
    """Un lot à deux copropriétaires, son badge confié, et de quoi en vendre une part."""

    def __init__(self, moteur, type_acces):
        self.moteur, self.type = moteur, type_acces
        roles = RoleUtilisateur
        self.cs, _ = client_http(moteur, roles.conseil_syndical)
        self.reste, self.reste_id = client_http(moteur, roles.propriétaire)
        self.acheteur, self.acheteur_id = client_http(moteur, roles.propriétaire)
        with Session(moteur) as s:
            lot, vendeur = _lot(s, type_acces), _compte(s, "DUPONT")
            _lier(s, vendeur, lot)
            _lier(s, s.get(Utilisateur, self.reste_id), lot)
            self.lot_id, self.vendeur_id = lot.id, vendeur.id
            self.badge = _badge(s, type_acces, code="PE-1", lot=lot).id
        self.chemin = f"/acces/{type_acces.cle}/{self.badge}/personne-exterieure"
        assert self.cs.put(self.chemin, json=INFIRMIERE).status_code == 200

    def vendre(self, acheteur_id=None) -> int:
        with Session(self.moteur) as s:
            vend = s.get(Utilisateur, self.vendeur_id)
            achete = s.get(Utilisateur, acheteur_id or self.acheteur_id)
            return vendre(s, [s.get(Lot, self.lot_id)], [vend], [achete]).id

    def lue(self, http, **entetes) -> dict | None:
        """La personne servie sur « Mes lots & accès », sans son numéro."""
        lus = http.get(f"/acces/{_MES[self.type.cle]}", headers=entetes).json()
        personne = next(a for a in lus if a["id"] == self.badge)["personne_exterieure"]
        return personne and {k: v for k, v in personne.items() if k != "id"}

    def fiche(self, http) -> dict:
        (acces,) = http.get("/ma-fiche").json()["acces"]
        return acces["personne_exterieure"]


@pytest.fixture(name="cas", params=TYPES)
def cas_fixture(request, moteur):
    return Cas(moteur, request.param)


def _entiere(personne) -> dict:
    return {**personne, "masquee": False}


def test_l_acheteur_d_une_part_lit_que_le_badge_est_confie_et_rien_de_la_personne(cas):
    cas.vendre()
    assert cas.lue(cas.acheteur) == NEUTRE
    anglais = cas.lue(cas.acheteur, **{"Accept-Language": "en"})
    assert anglais["fonction"] == "Handed over before the sale"
    assert cas.fiche(cas.acheteur) == {k: NEUTRE[k] for k in ("fonction", "nom")}
    with Session(cas.moteur) as s:
        soi = fiche_de_soi(s, s.get(Utilisateur, cas.acheteur_id), "fr")
        html = html_fiche_personne(soi, site_nom="Résidence", logo_png=None, langue="fr")
    assert "Confié avant la vente" in html
    for lu in (
        html,
        cas.acheteur.get("/ma-fiche").text,
        cas.acheteur.get(f"/acces/{_MES[cas.type.cle]}").text,
    ):
        assert not [v for v in INFIRMIERE.values() if v in lu]


def test_le_coproprietaire_reste_et_le_conseil_lisent_tout(cas):
    cas.vendre()
    assert cas.lue(cas.reste) == _entiere(INFIRMIERE)
    assert cas.fiche(cas.reste) == {k: INFIRMIERE[k] for k in ("fonction", "nom")}
    parc = cas.cs.get(f"/acces/admin/{_MES[cas.type.cle].removeprefix('mes-')}").json()
    assert parc[0]["personne_exterieure"]["nom"] == INFIRMIERE["nom"]
    for chemin in (
        f"/admin/fiches/personnes/{cas.acheteur_id}",
        f"/admin/fiches/lots/{cas.lot_id}",
    ):
        lu = cas.cs.get(chemin)
        assert lu.status_code == 200 and INFIRMIERE["telephone"] in lu.text


def test_un_acheteur_membre_du_conseil_lit_tout(cas):
    with Session(cas.moteur) as s:
        s.get(Utilisateur, cas.acheteur_id).roles_json = "propriétaire,conseil_syndical"
        s.commit()
    cas.vendre()
    assert cas.lue(cas.acheteur) == _entiere(INFIRMIERE)


def test_une_fiche_d_apres_la_vente_se_lit_de_tous(cas):
    cas.vendre()
    assert cas.reste.delete(cas.chemin).status_code == 204
    assert cas.lue(cas.acheteur) is None
    assert cas.reste.put(cas.chemin, json=FILS).status_code == 200
    assert cas.lue(cas.acheteur) == cas.lue(cas.reste) == _entiere(FILS)


def test_corriger_la_fiche_d_avant_ne_l_ouvre_pas_a_l_acheteur(cas):
    cas.vendre()
    corrigee = {**INFIRMIERE, "telephone": "06 00 00 00 09"}
    assert cas.reste.put(cas.chemin, json=corrigee).status_code == 200
    assert (cas.lue(cas.acheteur), cas.lue(cas.reste)) == (NEUTRE, _entiere(corrigee))


def test_l_acheteur_confie_a_quelqu_un_d_autre_sans_rien_lire_de_la_precedente(cas):
    cas.vendre()
    remis = cas.acheteur.put(cas.chemin, json=FILS)
    assert remis.status_code == 200 and "MERCIER" not in remis.text
    assert cas.lue(cas.acheteur) == cas.lue(cas.reste) == _entiere(FILS)
    with Session(cas.moteur) as s:
        assert [p.nom for p in s.exec(select(PersonneExterieure))] == ["Luc FAURE"]


@pytest.mark.parametrize("langue", ["fr", "en"])
@pytest.mark.parametrize(
    "retouche",
    [{}, {"telephone": "06 00 00 00 07"}, {"fonction": "Fils"}, {"nom": "Luc FAURE"}],
    ids=["telle quelle", "téléphone ajouté", "fonction changée", "nom changé"],
)
def test_le_libelle_neutre_renvoye_par_une_app_laisse_la_fiche_intacte(cas, langue, retouche):
    """Android 0.8.378 et 0.8.400 préremplissent les quatre champs de ce qui leur est servi, et
    les renvoient tous (`FeuilleConfier`) ; iOS 1.4 n'a pas ce geste."""
    cas.vendre()
    entetes = {"Accept-Language": langue}
    servie = cas.lue(cas.acheteur, **entetes)
    del servie["masquee"]
    refus = cas.acheteur.put(cas.chemin, json={**servie, **retouche}, headers=entetes)
    #  Les apps affichent cette phrase telle quelle : elle dit quoi faire.
    consigne = {
        "fr": "Remplacez la fonction et le nom affichés",
        "en": "Replace the role and the name shown",
    }
    assert refus.status_code == 422 and refus.json()["detail"].startswith(consigne[langue])
    assert cas.lue(cas.reste) == _entiere(INFIRMIERE)
    assert cas.lue(cas.acheteur) == NEUTRE


def test_l_acheteur_reprend_le_badge(cas):
    cas.vendre()
    assert cas.acheteur.delete(cas.chemin).status_code == 204
    assert cas.lue(cas.acheteur) is None


def test_sans_vente_enregistree_rien_ne_change(cas):
    """Rattaché au lot par l'administration : son arrivée n'a pas de date connue."""
    with Session(cas.moteur) as s:
        _lier(s, s.get(Utilisateur, cas.acheteur_id), s.get(Lot, cas.lot_id))
    assert cas.lue(cas.acheteur) == _entiere(INFIRMIERE)


def test_qui_est_relie_apres_la_vente_ne_lit_pas_davantage_que_l_acheteur(cas):
    """L'agence ou le conjoint de l'acheteur, rattaché ensuite."""
    cas.vendre()
    agence, agence_id = client_http(cas.moteur, RoleUtilisateur.propriétaire)
    with Session(cas.moteur) as s:
        _lier(s, s.get(Utilisateur, agence_id), s.get(Lot, cas.lot_id), TypeLien.mandataire)
    assert cas.lue(agence) == NEUTRE


def test_qui_rachete_la_part_de_l_autre_lisait_deja(cas):
    cas.vendre(cas.reste_id)
    assert cas.lue(cas.reste) == _entiere(INFIRMIERE)


def test_une_vente_annulee_ne_borne_plus_rien(cas):
    with Session(cas.moteur) as s:
        #  Rattaché avant : l'annulation lui laisse son lien.
        _lier(s, s.get(Utilisateur, cas.acheteur_id), s.get(Lot, cas.lot_id), TypeLien.locataire)
    vente_id = cas.vendre()
    assert cas.lue(cas.acheteur) == NEUTRE
    with Session(cas.moteur) as s:
        annuler(s, s.get(Vente, vente_id), conseil(s))
        lien = s.exec(select(UserLot).where(UserLot.user_id == cas.acheteur_id)).one()
        lien.type_lien, lien.actif = TypeLien.propriétaire, True
        s.commit()
    assert cas.lue(cas.acheteur) == _entiere(INFIRMIERE)


@pytest.mark.parametrize("d_abord_repris", [False, True])
def test_deux_ans_apres_la_fiche_d_avant_reste_au_conseil(cas, d_abord_repris):
    """La vente ne dit plus qui est entré : l'acheteur n'y gagne rien. Le copropriétaire resté
    perd la lecture, pas les gestes."""
    cas.vendre()
    with Session(cas.moteur) as s:
        effacer_les_ventes_echues(s, horloge.maintenant() + timedelta(days=2 * 365))
        s.commit()
    assert cas.lue(cas.acheteur) == cas.lue(cas.reste) == NEUTRE
    parc = cas.cs.get(f"/acces/admin/{_MES[cas.type.cle].removeprefix('mes-')}").json()
    assert parc[0]["personne_exterieure"]["nom"] == INFIRMIERE["nom"]
    if d_abord_repris:
        assert cas.reste.delete(cas.chemin).status_code == 204
        assert cas.lue(cas.acheteur) is cas.lue(cas.reste) is None
    assert cas.reste.put(cas.chemin, json=FILS).status_code == 200
    assert cas.lue(cas.acheteur) == cas.lue(cas.reste) == _entiere(FILS)

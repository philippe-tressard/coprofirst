"""Les routes de la vente (#4129) : le droit, le récapitulatif, les avis, la fiche du lot."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.acces import Vigik
from app.models.bailleur import LocationBail
from app.models.core import Lot, Notification, RoleUtilisateur, StatutUtilisateur, TypeLien, UserLot
from app.models.validations import CommandeAcces
from app.models.ventes import Vente
from app.routers.admin.fiches_pdf import html_fiche_lot
from app.routers.admin.fiches_schemas import FicheLot
from app.utils import horloge
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)

ANGLAIS = {"Accept-Language": "en"}


@pytest.fixture()
def ids(moteur) -> dict:
    """Un logement loué et une place, au même bailleur ; le badge de la place est en sa main."""
    with Session(moteur) as s:
        bailleur = StatutUtilisateur.copropriétaire_bailleur
        vendeur = compte(s, nom="Ancien", prenom="Luc", statut=bailleur, roles_json="propriétaire")
        acheteur = compte(s, nom="Nouveau", prenom="Zoé", statut=bailleur, langue="en")
        locataire = compte(s, nom="Durand", prenom="Alix", statut=StatutUtilisateur.locataire)
        logement, place = Lot(numero="12"), Lot(numero="112")
        s.add_all([logement, place])
        s.flush()
        s.add_all(
            [
                UserLot(user_id=vendeur.id, lot_id=lot.id, type_lien=TypeLien.bailleur)
                for lot in (logement, place)
            ]
        )
        s.add(UserLot(user_id=locataire.id, lot_id=logement.id, type_lien=TypeLien.locataire))
        s.add(
            LocationBail(
                lot_id=logement.id,
                bailleur_id=vendeur.id,
                locataire_id=locataire.id,
                date_entree=horloge.aujourd_hui(),
            )
        )
        s.add(Vigik(code="V-1", lot_id=place.id, user_id=vendeur.id))
        s.add(CommandeAcces(user_id=vendeur.id, lot_id=place.id, type="vigik"))
        s.commit()
        return {
            "vendeur": vendeur.id,
            "acheteur": acheteur.id,
            "locataire": locataire.id,
            "logement": logement.id,
            "place": place.id,
        }


def _saisie(ids, *lots) -> dict:
    return {
        "lot_ids": [ids[nom] for nom in lots],
        "date_vente": horloge.aujourd_hui().isoformat(),
        "vendeur_ids": [ids["vendeur"]],
        "acheteurs": [{"compte_id": ids["acheteur"]}],
    }


def _vendre(http, ids, *lots) -> int:
    saisie = _saisie(ids, *lots)
    empreinte = http.post("/admin/ventes/apercu", json=saisie).json()["empreinte"]
    reponse = http.post("/admin/ventes", json={**saisie, "empreinte": empreinte})
    assert reponse.status_code == 201, reponse.text
    return reponse.json()["id"]


def test_seul_le_conseil_enregistre_ou_annule_une_vente(moteur, ids):
    for role, code in (
        (RoleUtilisateur.résident, 403),
        (RoleUtilisateur.propriétaire, 403),
        (None, 401),
    ):
        http, _ = client_http(moteur, role)
        assert http.get(f"/admin/ventes/lots/{ids['place']}").status_code == code
        for route in ("/admin/ventes/apercu", "/admin/ventes", "/admin/ventes/1/annuler"):
            assert http.post(route, json=_saisie(ids, "place")).status_code == code, route


def test_le_recapitulatif_dit_tout_et_n_ecrit_rien(moteur, ids):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    lots = http.get(f"/admin/ventes/lots/{ids['place']}").json()
    assert [(li["id"], li["coproprietaires"][0]["nom"]) for li in lots] == [
        (ids["place"], "Luc ANCIEN"),
        (ids["logement"], "Luc ANCIEN"),
    ]
    apercu = http.post("/admin/ventes/apercu", json=_saisie(ids, "place", "logement")).json()
    dit = "\n".join(apercu["changements"])
    assert "de Luc ANCIEN à Zoé NOUVEAU" in dit
    assert "Le bail de Alix DURAND" in dit and "Zoé NOUVEAU en devient le bailleur" in dit
    assert "Luc ANCIEN n'a plus de lot" in dit and "La demande de badge de Luc ANCIEN" in dit
    assert apercu["a_reprendre"] == ["Vigik V-1, en main de Luc ANCIEN"]
    assert apercu["prevenus"] == ["Luc ANCIEN", "Zoé NOUVEAU", "Alix DURAND"]
    assert apercu["pret"] and apercu["vendeurs"][0]["sans_lot"]
    seule = http.post("/admin/ventes/apercu", json=_saisie(ids, "place")).json()
    assert any(p.startswith("Luc ANCIEN garde : ") for p in seule["inchange"])
    assert seule["prevenus"] == ["Luc ANCIEN", "Zoé NOUVEAU"]
    with Session(moteur) as s:
        assert s.exec(select(Vente)).all() == []


def test_le_recapitulatif_se_lit_en_anglais(moteur, ids):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    saisie = _saisie(ids, "place", "logement") | {"date_vente": "2099-01-01"}
    apercu = http.post("/admin/ventes/apercu", json=saisie, headers=ANGLAIS).json()
    textes = [
        t for cle in ("blocages", "changements", "inchange", "a_reprendre") for t in apercu[cle]
    ]
    assert "The sale is recorded on the day of signing, or later." in textes
    assert not [t for t in textes if " le " in t or " de " in t or "é" in t.replace("Zoé", "")]


def test_chacun_l_apprend_une_fois_dans_sa_langue(moteur, ids, courriels):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    vente_id = _vendre(http, ids, "place", "logement")
    assert [code for code, _, _ in courriels] == ["vente_lot"] * 3
    par_nom = {c["destinataire"]["nom"]: c for _, _, c in courriels}
    assert {nom: c["role"] for nom, c in par_nom.items()} == {
        "Ancien": "vendeur",
        "Nouveau": "acheteur",
        "Durand": "locataire",
    }
    #  La demande refusée se dit dans CE courriel : aucun autre ne part.
    assert par_nom["Ancien"]["demande_refusee"] and par_nom["Ancien"]["a_rendre"]
    assert not par_nom["Nouveau"]["demande_refusee"] and not par_nom["Nouveau"]["a_rendre"]
    with Session(moteur) as s:
        cloches = {n.destinataire_id: n.corps for n in s.exec(select(Notification)).all()}
    assert cloches[ids["acheteur"]].startswith("You are the new co-owner of: ")
    assert cloches[ids["vendeur"]].startswith("Vous n'êtes plus copropriétaire de : ")
    courriels.clear()
    assert http.post(f"/admin/ventes/{vente_id}/annuler").status_code == 204
    assert {c["destinataire"]["nom"] for _, _, c in courriels} == set(par_nom)
    assert all(c["annulee"] for _, _, c in courriels)


@pytest.mark.parametrize(
    ("role", "annulee", "dit", "ne_dit_pas"),
    [
        ("vendeur", False, "À remettre au nouveau copropriétaire", "Votre bailleur"),
        ("acheteur", False, "Mes lots", "À remettre"),
        ("locataire", False, "seul votre bailleur change", "Zoé"),
        ("vendeur_locataire", False, "vous y restez comme locataire", "À remettre"),
        ("vendeur", True, "Tout redevient comme avant", "À remettre"),
    ],
)
def test_le_courriel_dit_a_chacun_ce_qui_le_concerne(role, annulee, dit, ne_dit_pas):
    from app.models.exploitation import ModeleEmail
    from app.seed.emails import EMAIL_TEMPLATES
    from app.utils.email import composer_email

    _c, libelle, sujet, corps, _d = next(t for t in EMAIL_TEMPLATES if t[0] == "vente_lot")
    contexte = {
        "annee": 2026,
        "app": {"url": "https://exemple.test"},
        "residence": {"nom": "Les Tilleuls"},
        "reference_copro": "",
        "prefixe_copro": "",
        "destinataire": {"prenom": "Alix", "nom": "Durand"},
        "role": role,
        "lots": "Logement 12",
        "date_vente": "26 décembre 2026",
        "annulee": annulee,
        "a_rendre": "Vigik V-1" if role == "vendeur" and not annulee else "",
        "demande_refusee": role == "vendeur" and not annulee,
    }
    objet, rendu = composer_email(
        ModeleEmail(code="vente_lot", libelle=libelle, sujet=sujet, corps_html=corps),
        contexte,
        site_nom="Les Tilleuls",
        site_url="https://exemple.test",
        email_footer="",
        langue="fr",
    )[:2]
    assert objet.startswith("Vente annulée" if annulee else "Vente enregistrée")
    assert dit in rendu and ne_dit_pas not in rendu


def test_la_fiche_du_lot_montre_la_vente_et_dit_pourquoi_elle_ne_s_annule_plus(moteur, ids):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    vente_id = _vendre(http, ids, "place")
    route = f"/admin/fiches/lots/{ids['place']}"
    fiche = http.get(route).json()
    (vente,) = fiche["ventes"]
    assert (vente["id"], vente["vendeurs"], vente["acheteurs"]) == (
        vente_id,
        ["Luc ANCIEN"],
        ["Zoé NOUVEAU"],
    )
    assert vente["annulable"] and vente["a_reprendre"] == ["Vigik V-1, en main de Luc ANCIEN"]
    html = html_fiche_lot(FicheLot.model_validate(fiche), site_nom="R", logo_png=None, langue="fr")
    assert "Zoé NOUVEAU" in html and "À récupérer" in html
    with Session(moteur) as s:
        badge = s.exec(select(Vigik)).one()
        badge.user_id, badge.modifie_le = ids["acheteur"], horloge.maintenant()
        s.add(badge)
        s.commit()
    (vente,) = http.get(route).json()["ventes"]
    assert (vente["annulable"], vente["a_reprendre"]) == (False, [])
    assert vente["motif"] == "Un badge a été remis à quelqu'un depuis la vente."
    assert http.post(f"/admin/ventes/{vente_id}/annuler").status_code == 409


def test_une_vente_ne_se_lit_pas_sur_ma_fiche(moteur, ids):
    """Le vendeur et l'acheteur ne lisent ni le nom de l'autre ni la liste des ventes."""
    from app.routers.admin.fiches_soi_schemas import MaFiche

    assert "ventes" not in MaFiche.model_fields

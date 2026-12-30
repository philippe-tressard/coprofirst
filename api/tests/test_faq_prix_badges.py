"""La FAQ cite les prix des badges, elle ne les recopie pas (#4370)."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import RoleUtilisateur
from app.models.reglages import ConfigSite
from app.models.residence import FaqItem
from app.utils.demandes_acces.prix_faq import SANS_PRIX, afficher, relever
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_migrations import charger_migration, jouer_pas

#: La forme de la réponse que la production sert (30/12/2026), les montants inventés.
SERVIE = (
    "<p>En cas de perte/vol d’une clé Vigik ou télécommande Parking, celui-ci vous sera facturé "
    "par le syndic ;</p><p>- clé Vigik : 9€</p><p>- télécommande Parking : 21€50</p>"
)
CITEE = SERVIE.replace("9€", "{prix_vigik}").replace("21€50", "{prix_telecommande}")


def test_les_deux_prix_se_relevent():
    assert relever(SERVIE) == (CITEE, {"vigik": 900, "telecommande": 2150})
    assert relever("Vigik 9,5 €, télécommande 21.50 euros")[1] == {
        "vigik": 950,
        "telecommande": 2150,
    }


@pytest.mark.parametrize(
    "texte",
    [
        "Le tarif d'un badge Vigik est fixé par la copropriété.",
        "Vigik : 9 €",
        "Vigik : 9 €, ou 12 € après une perte",
        "9 € et 21 €",
        "Vigik : 9 €, télécommande : 21 €, caution 30 €",
    ],
)
def test_au_moindre_doute_rien_ne_se_releve(texte):
    assert relever(texte) is None


def test_un_prix_non_regle_ne_s_invente_pas():
    assert afficher("Vigik : {prix_vigik}", {}) == f"Vigik : {SANS_PRIX}"


def test_le_fil_dit_le_prix_pas_son_repere(moteur):
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _semer(moteur, ("Quel prix ?", CITEE))
    r = conseil.get("/flux")
    assert r.status_code == 200, r.text
    assert SANS_PRIX in r.text and "{prix_" not in r.text


def _semer(moteur, *questions: tuple[str, str]) -> None:
    with Session(moteur) as s:
        for question, reponse in questions:
            s.add(FaqItem(categorie="Accès", question=question, reponse=reponse))
        s.commit()


def _reponse(moteur) -> str:
    with Session(moteur) as s:
        return s.exec(select(FaqItem.reponse).order_by(FaqItem.id)).first()


def _prix(moteur) -> dict[str, str]:
    with Session(moteur) as s:
        lignes = s.exec(select(ConfigSite)).all()
        return {li.cle: li.valeur for li in lignes if li.cle.startswith("acces_prix_")}


def test_la_migration_reprend_les_prix_et_les_rend(moteur):
    _semer(moteur, ("Quel prix pour ces badges ?", SERVIE), ("Le prix d'un badge ?", "Voir le CS."))
    migration = charger_migration("0456")
    for _ in range(2):  # un redémarrage la rejoue
        jouer_pas(moteur, migration.upgrade)
        assert _reponse(moteur) == CITEE
        assert _prix(moteur) == {"acces_prix_vigik": "900", "acces_prix_telecommande": "2150"}
    jouer_pas(moteur, migration.downgrade)
    assert "9\u202f€" in _reponse(moteur) and "21,50\u202f€" in _reponse(moteur)
    assert _prix(moteur) == {}


def test_la_migration_ne_choisit_pas_entre_deux_reponses(moteur):
    _semer(moteur, ("Quel prix pour ces badges ?", SERVIE), ("Prix d'un badge ?", SERVIE))
    jouer_pas(moteur, charger_migration("0456").upgrade)
    assert (_reponse(moteur), _prix(moteur)) == (SERVIE, {})


def test_la_faq_suit_le_prix_regle(moteur):
    _semer(moteur, ("Quel prix pour ces badges ?", CITEE))
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    reglages = {"prix_vigik_centimes": 1100, "stock_vigik": "commun", "seuil": 2}
    assert admin.put("/acces/reglages", json=reglages).status_code == 200

    (lue,) = http.get("/faq").json()
    assert "11\u202f€" in lue["reponse"] and SANS_PRIX in lue["reponse"]
    assert lue["reponse_source"] is None
    (editee,) = http.get("/faq/all").json()
    assert (editee["reponse"], editee["reponse_source"]) == (lue["reponse"], CITEE)

    #  Une app publiée renvoie ce qu'elle a lu : la réponse garde ses repères.
    r = http.patch(f"/faq/{lue['id']}", json={"question": "Le prix ?", "reponse": lue["reponse"]})
    assert r.json()["reponse_source"] == CITEE
    r = http.patch(f"/faq/{lue['id']}", json={"reponse": "Vigik : {prix_vigik}."})
    assert r.json()["reponse"] == "Vigik : 11\u202f€."

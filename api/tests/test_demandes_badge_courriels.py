"""Les courriels d'une demande de badge (#4370) : ce qu'ils disent, et à qui.

- Le syndic reçoit de quoi facturer LE PROPRIÉTAIRE, même quand un locataire demande.
- Le demandeur — et son bailleur — reçoivent UN courriel, leur récap, le badge neuf surligné.
- 🔒 Un locataire n'y lit jamais les badges que son bailleur garde, et aucun des deux
  commentaires n'y figure.
"""

from __future__ import annotations

import re

import pytest

from app.models.core import Utilisateur
from app.seed.emails.fragments import SURLIGNE
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_demandes_acces import corps_rendu, louer, regler, scene_fixture  # noqa: F401
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`


def _adresse(scene, user_id: int) -> str:
    with scene.session() as s:
        return s.get(Utilisateur, user_id).email


def _lignes_surlignees(corps: str) -> list[str]:
    """Les rangées du tableau qui portent le fond du surlignage."""
    return [r for r in re.findall(r"<tr[^>]*>.*?</tr>", corps, re.S) if SURLIGNE in r]


def _tout(scene) -> str:
    return "".join(corps_rendu(code, ctx) for code, _, ctx in scene.courriels)


def test_le_recap_surligne_le_badge_achete_et_lui_seul(scene):
    regler(scene)
    scene.badge(VIGIK, "V-ANCIEN", lot=scene.logement, a=scene.proprio_id)
    scene.badge(TELECOMMANDE, "TC-NEUVE")
    demande = scene.demander(lot=scene.place, type="telecommande")["id"]
    scene.jusqu_a_la_remise(demande, "TC-NEUVE")
    scene.geste(demande, "facturation", montant_centimes=3267)

    ((adresse, ctx),) = scene.recus("badge_recap")
    assert adresse == _adresse(scene, scene.proprio_id)
    corps = corps_rendu("badge_recap", ctx)
    assert "V-ANCIEN" in corps and "TC-NEUVE" in corps
    (surlignee,) = _lignes_surlignees(corps)
    assert "TC-NEUVE" in surlignee and "V-ANCIEN" not in surlignee
    assert "32,67" in corps


def test_le_locataire_et_son_bailleur_ont_chacun_leur_recap(scene):
    regler(scene)
    louer(scene)
    scene.badge(VIGIK, "V-BAILLEUR", lot=scene.logement, a=scene.proprio_id)
    scene.badge(VIGIK, "V-NEUF", batiment=scene.batiment)
    demande = scene.demander(scene.locataire, motif="Commentaire du demandeur")["id"]
    scene.conseil.put(
        f"/acces/demandes/{demande}/commentaire", json={"commentaire": "Commentaire du conseil"}
    )
    lue = scene.jusqu_a_la_remise(demande, "V-NEUF")
    assert len(lue["recap_a"]) == 2
    scene.geste(demande, "facturation", montant_centimes=1200)

    recaps = {a: corps_rendu("badge_recap", ctx) for a, ctx in scene.recus("badge_recap")}
    assert len(scene.recus("badge_recap")) == 2  # un par personne, pas un de plus
    locataire = recaps[_adresse(scene, scene.locataire_id)]
    bailleur = recaps[_adresse(scene, scene.proprio_id)]
    for corps in (locataire, bailleur):
        (surlignee,) = _lignes_surlignees(corps)
        assert "V-NEUF" in surlignee
    assert "V-BAILLEUR" in bailleur
    assert "V-BAILLEUR" not in locataire

    #  Le syndic facture le propriétaire, et sait pour quel locataire.
    ((_, facture),) = scene.recus("badge_facturation_syndic")
    corps = corps_rendu("badge_facturation_syndic", facture)
    assert re.search(r"martin", facture["proprietaire"], re.I)
    assert re.search(r"bernard", facture["locataire"], re.I)
    assert "V-NEUF" in corps and "214" in corps
    #  Aucun commentaire ne sort, vers personne.
    assert "Commentaire" not in _tout(scene)


@pytest.mark.parametrize(
    ("raison", "dit", "tu"),
    [
        ("supplementaire", "Badge supplémentaire", "remplacement"),
        #  Une app publiée n'envoie pas de motif : le syndic ne lit pas ce que personne n'a dit.
        (None, "Merci de facturer", "Badge supplémentaire"),
    ],
)
def test_le_syndic_ne_lit_que_le_motif_donne(scene, raison, dit, tu):
    regler(scene)
    scene.badge(VIGIK, "V-NEUF", batiment=scene.batiment)
    demande = scene.demander(raison=raison)["id"]
    scene.jusqu_a_la_remise(demande, "V-NEUF")
    scene.geste(demande, "facturation", montant_centimes=1200)
    ((_, ctx),) = scene.recus("badge_facturation_syndic")
    corps = corps_rendu("badge_facturation_syndic", ctx)
    assert dit in corps and tu not in corps


def test_une_facturation_faite_autrement_envoie_quand_meme_le_recap(scene):
    regler(scene)
    demande = scene.demander()["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    scene.geste(demande, "facturation", sans_envoi=True)
    assert [c for c, _, _ in scene.courriels] == ["badge_recap"]


def test_les_apercus_montrent_ce_qui_partira(scene):
    regler(scene)
    demande = scene.demander()["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    for chemin in ("facturation", "recap"):
        r = scene.conseil.get(
            f"/acces/demandes/{demande}/{chemin}/apercu", params={"montant_centimes": 1200}
        )
        assert r.status_code == 200, r.text
    assert scene.courriels == []


# ── La liste à vérifier ──────────────────────────────────────────────────────


def test_la_liste_se_demande_sans_rien_bloquer(scene):
    regler(scene)
    louer(scene)
    scene.badge(VIGIK, "V-BAILLEUR", lot=scene.logement, a=scene.proprio_id)
    scene.badge(VIGIK, "V-LOCATAIRE", a=scene.locataire_id)
    demande = scene.demander(scene.locataire)["id"]
    lue = scene.geste(demande, "liste")
    assert (lue["etape"], lue["liste_envoyee_le"] is not None) == ("stock", True)
    #  Le conseil voit aussi les badges du lot ; la personne ne reçoit que les siens.
    assert {b["code"] for b in lue["badges"]} == {"V-BAILLEUR", "V-LOCATAIRE"}
    ((_, ctx),) = scene.recus("badge_liste_a_verifier")
    corps = corps_rendu("badge_liste_a_verifier", ctx)
    assert "V-LOCATAIRE" in corps and "V-BAILLEUR" not in corps
    assert _lignes_surlignees(corps) == []

    #  Sans réponse, la suite avance ; la réponse arrive quand elle veut.
    scene.geste(demande, "codes", codes=["V-9"])
    assert scene.locataire.get("/acces/mes-commandes").json()[0]["a_verifier"] is True
    chemin = f"/acces/mes-commandes/{demande}/liste-verifiee"
    assert scene.proprio.post(chemin).status_code == 404  # la demande d'un autre
    assert scene.locataire.post(chemin).json()["a_verifier"] is False
    assert scene.lire(demande)["liste_verifiee_le"] is not None

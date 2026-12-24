"""La recherche du conseil : des filtres combinés, une liste de personnes ou de lots (#3780).

Sorti de `test_fiches_cs.py` (points 5 et 6), qui passait le seuil de modularité :

5. **« à vérifier »** : la ligne de la recherche compte ce que la fiche liste ;
6. **la recherche** : les filtres se cumulent, un lot se classe par son copropriétaire
   (#3883), et son nombre de requêtes ne croît pas avec le nombre de lignes.

⚠️ Limite de la mesure du point 6 : elle fait varier les lots et les comptes à parc de
badges constant. Les règles d'un badge (`acces_constats._ouverture`) lisent les lots de
chaque badge — le coût du constat du parc, que la fiche réemploie sans le recopier.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import (
    LocationBail,
    RoleUtilisateur,
    TypeLien,
    UserLot,
)
from tests.aides_badges import _copro_du_fichier
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai, lignes_recherche
from tests.aides_http import (
    base_http,
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_requetes import compteur, repetees

# ── 5 et 6. La recherche ───────────────────────────────────────────────────────


def test_les_filtres_se_cumulent(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    lots = lignes_recherche(http, objet="lots")
    assert {"Logement (lot\u00a0214)", "Parking (lot\u00a0450)"} <= {
        ligne["titre"] for ligne in lots
    }
    assert [ligne["id"] for ligne in lignes_recherche(http, objet="lots", bail="true")] == [
        ids["logement"]
    ]
    assert [
        ligne["id"]
        for ligne in lignes_recherche(http, objet="lots", batiment=1, etage=3, lien="bailleur")
    ] == [ids["logement"]]
    #  Le même lot, un filtre de trop : il sort.
    assert lignes_recherche(http, objet="lots", batiment=1, etage=3, lien="locataire") == []
    assert lignes_recherche(http, objet="lots", batiment=2, bail="true") == []
    assert [ligne["id"] for ligne in lignes_recherche(http, objet="lots", badge="true")] == [
        ids["logement"]
    ]

    #  Les personnes : un compte par son lot, et ceux qu'un lot nomme sans compte.
    au_batiment_1 = lignes_recherche(http, objet="personnes", batiment=1)
    assert [(ligne["titre"], ligne["type"], ligne["sans_compte"]) for ligne in au_batiment_1] == [
        ("Claire MERCIER", "personne", False),
        ("Paul ROUSSEL", "lot", True),
    ]
    locataires = lignes_recherche(http, objet="personnes", lien="locataire")
    assert [(ligne["titre"], ligne["id"]) for ligne in locataires] == [
        ("Paul ROUSSEL", ids["logement"])
    ]
    #  Paul, sans compte, n'a aucun badge remis ; le lot de Sophie n'en porte pas (#3972).
    avec_badge = lignes_recherche(http, objet="personnes", badge="true")
    assert [ligne["titre"] for ligne in avec_badge] == ["Claire MERCIER"]


def test_une_personne_sans_compte_sort_une_fois(moteur):
    """Une ligne par nom, ses lots réunis comme ceux d'un compte, classée par nom de famille
    (#3921) : le fichier des lots la nommait une fois par lot, rangée à son prénom."""
    with Session(moteur) as s:

        def lot(numero, nature, batiment):
            nouveau = Lot(
                numero=numero, type=TypeLot.appartement, nature=nature, batiment_id=batiment
            )
            s.add(nouveau)
            s.flush()
            return nouveau

        logement = lot("301", NatureLot.logement, 1)
        cave = lot("330", NatureLot.cave, 1)
        place = lot("460", NatureLot.parking, 2)
        autre = lot("120", NatureLot.logement, 1)
        s.add(
            LocationBail(
                lot_id=autre.id,
                locataire_prenom="Marcel",
                locataire_nom="ROBIN",
                date_entree=date(2026, 9, 1),
            )
        )
        s.commit()
        _copro_du_fichier(s, "ZELLER Odile", place, logement, cave)
        _copro_du_fichier(s, "DELMAS Zoé", autre)
        ids = {"logement": logement.id, "place": place.id, "autre": autre.id}
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    def resume(**filtres):
        return [
            (ligne["titre"], ligne["id"], ligne["liens"])
            for ligne in lignes_recherche(http, objet="personnes", **filtres)
            if ligne["sans_compte"]  # le compte du lecteur sort aussi
        ]

    tous = ["Logement (lot\u00a0301)", "Cave (lot\u00a0330)", "Parking (lot\u00a0460)"]
    assert resume() == [
        ("Zoé DELMAS", ids["autre"], ["Logement (lot\u00a0120)"]),
        ("Marcel ROBIN", ids["autre"], ["Logement (lot\u00a0120)"]),
        ("Odile ZELLER", ids["logement"], tous),
    ]
    #  Retenue par un seul de ses lots : la ligne mène à celui-là, et dit tous les autres.
    assert resume(batiment=2) == [("Odile ZELLER", ids["place"], tous)]
    #  Le bail se dit de la personne, comme pour un compte.
    assert [titre for titre, *_ in resume(bail="true")] == ["Marcel ROBIN"]
    assert [titre for titre, *_ in resume(bail="false")] == ["Zoé DELMAS", "Odile ZELLER"]


def test_un_lot_se_classe_par_son_coproprietaire(moteur):
    """Le choix des lots d'un nouvel arrivant se reclasse par copropriétaire (#3883) : le
    serveur sert le RANG, nom puis prénom — inscrit d'abord, sinon le fichier des lots."""
    dossier_d_essai(moteur)
    with Session(moteur) as s:
        s.add(Lot(numero="999", type=TypeLot.cave, nature=NatureLot.cave, batiment_id=1))
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    lots = {ligne["titre"]: ligne for ligne in lignes_recherche(http, objet="lots")}
    rangs = {titre: ligne["rang_coproprietaire"] for titre, ligne in lots.items()}
    #  LAMBERT (fichier, la place) avant MERCIER (inscrite, bailleresse ou propriétaire).
    assert (
        rangs["Parking (lot\u00a0450)"]
        < rangs["Logement (lot\u00a0214)"]
        == rangs["Cave (lot\u00a0412)"]
    )
    assert lots["Parking (lot\u00a0450)"]["coproprietaire"] == "Sophie LAMBERT"
    assert lots["Logement (lot\u00a0214)"]["coproprietaire"] == "Claire MERCIER"
    assert (rangs["Cave (lot\u00a0999)"], lots["Cave (lot\u00a0999)"]["coproprietaire"]) == (
        None,
        "",
    )


def test_a_verifier_compte_ce_que_la_fiche_liste(moteur):
    dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    for objet, route in (("lots", "lots"), ("personnes", "personnes")):
        toutes = lignes_recherche(http, objet=objet)
        a_verifier = lignes_recherche(http, objet=objet, a_verifier="true")
        assert a_verifier, "le dossier d'essai ne produit rien à vérifier : mesure muette"
        assert all(ligne["nb_a_verifier"] > 0 for ligne in a_verifier)
        for ligne in toutes:
            if ligne["sans_compte"]:
                continue
            fiche = http.get(f"/admin/fiches/{route}/{ligne['id']}").json()
            assert len(fiche["a_verifier"]) == ligne["nb_a_verifier"], ligne["titre"]


def test_une_alerte_de_lot_se_dit_au_conseil_pas_au_proprietaire(moteur):
    """« Mes lots » dit « il ne vous ouvre… signalez-le au conseil » : la fiche, lue par le
    conseil, garde le constat et perd l'adresse (`alertes_lot.pour_le_conseil`)."""
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    for langue, debut, adresses in (
        ("fr", "Aucune circulation", (" vous ", "Signalez")),
        ("en", "No access route", (" for you", "Tell the")),
    ):
        fiche = http.get(
            f"/admin/fiches/personnes/{ids['claire']}", headers={"Accept-Language": langue}
        ).json()
        messages = [c["message"] for c in fiche["a_verifier"] if c["code"] == "sans_circulation"]
        assert messages and all(m.startswith(debut) for m in messages), fiche["a_verifier"]
        assert not [m for m in messages for mot in adresses if mot in m], messages


def test_la_fiche_et_la_liste_des_utilisateurs_disent_les_memes_manques(moteur):
    """Loti, TC, Vigik, Bail : UNE lecture (`utils/liaisons_comptes`), que la liste des
    utilisateurs sert en étiquettes et la fiche en constats « à vérifier »."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        sans_lot = compte(s, prefixe="ines", prenom="Ines", nom="DUPONT").id
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    liste = {u["id"]: u for u in http.get("/admin/utilisateurs").json()}
    assert liste[ids["claire"]]["has_lots"] and liste[ids["claire"]]["has_bail"]
    assert liste[ids["claire"]]["has_vigik"] and not liste[sans_lot]["has_lots"]
    for ident in (ids["claire"], sans_lot):
        manques = {nom for nom, etat in liste[ident]["etiquettes"].items() if etat == "manque"}
        fiche = http.get(f"/admin/fiches/personnes/{ident}").json()
        constats = {c["code"] for c in fiche["a_verifier"] if c["code"].startswith("compte_sans_")}
        assert constats == {f"compte_sans_{nom}" for nom in manques}
    assert "loti" in manques, "le compte sans lot ne manque de rien : mesure muette"


def test_une_valeur_de_filtre_inconnue_est_refusee(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert http.get("/admin/fiches/recherche", params={"objet": "badges"}).status_code == 422
    assert http.get("/admin/fiches/recherche", params={"lien": "voisin"}).status_code == 422


def _requetes(objet: str, n: int) -> list[str]:
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            for i in range(n):
                lot = Lot(numero=str(100 + i), type=TypeLot.appartement, etage=i % 4)
                s.add(lot)
                s.flush()
                u = compte(s, prefixe=f"copro{i}", prenom="Alice", nom=f"MARTIN{i}")
                s.add(
                    UserLot(
                        user_id=u.id, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=True
                    )
                )
                #  Un bail par lot, son locataire sans compte : les lignes « sans compte »
                #  et le filtre du bail entrent dans la mesure.
                s.add(
                    LocationBail(
                        lot_id=lot.id,
                        bailleur_id=u.id,
                        locataire_prenom="Paul",
                        locataire_nom=f"ROUSSEL{i}",
                        date_entree=date(2026, 9, 1),
                    )
                )
            s.commit()
        with compteur(moteur) as vues:
            lignes = lignes_recherche(http, objet=objet)
        assert len(lignes) >= n, "la recherche ne rend pas ce qu'on a peuplé : mesure muette"
        return vues


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("objet", ["personnes", "lots"])
def test_la_recherche_ne_lit_rien_par_ligne(objet):
    peu, beaucoup = _requetes(objet, 5), _requetes(objet, 40)
    assert len(peu) == len(beaucoup), (
        f"{len(peu)} requêtes pour 5 lignes, {len(beaucoup)} pour 40 — une lecture se fait "
        f"ligne par ligne. Les plus répétées, pour 40 :\n{repetees(beaucoup)}"
    )

"""Le suivi des affaires à l'écran, les constats et l'explication des lots dans la langue
du lecteur (#3495, suite de #3392).

Trois textes que le serveur composait en français pour tout lecteur :

- le relevé du Suivi des affaires (`GET /suivi-affaires`) — la catégorie et l'état de
  chaque affaire, les barres « Par catégorie » / « Par bâtiment » et leurs tranches. Le
  PDF les traduisait au rendu ; l'écran les traduit désormais par la MÊME règle
  (`suivi_affaires/libelles`), le relevé restant français pour l'assistant et le compte
  rendu du conseil ;
- les constats de l'onglet Lots (`GET /lots/admin/constats`) ;
- la phrase qui explique ce qu'un lot emporte (`explication` de `GET /lots/admin/tous`).

Ces tests passent par HTTP : la langue voyage de la requête à la réponse. En français, le
texte servi est celui d'avant, au caractère près.
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Copropriete, Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur
from app.models.perimetre import LotPerimetre, Perimetre
from app.utils import perimetres as P
from app.utils.acces_perimetre import code_batiment
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_suivi import affaire_ouverte

FINE = "\u202f"  # espace fine insécable, comme `montants.montant_fr`


@pytest.fixture(autouse=True)
def _patrimoine(moteur, batiments):
    """L'arbre des périmètres vit dans la base de la copropriété (`batiments`, que lit
    `perimetres.arbre`) ; la base du test reçoit la même copropriété et les mêmes
    bâtiments, aux mêmes identifiants, sans lettre de l'acte."""
    from app.database import engine

    with Session(engine) as s:
        lus = [(b.id, b.numero) for b in s.exec(select(Batiment).order_by(Batiment.id)).all()]
    with Session(moteur) as s:
        copro = Copropriete(nom="Test", adresse="1 rue Test")
        s.add(copro)
        s.flush()
        for ident, numero in lus:
            s.add(Batiment(id=ident, copropriete_id=copro.id, numero=numero))
        s.commit()


def _batiments(moteur) -> list[Batiment]:
    with Session(moteur) as s:
        return list(s.exec(select(Batiment).order_by(Batiment.id)).all())


# ── 1. Le suivi des affaires, à l'écran ────────────────────────────────────────


def _suivi(moteur, langue: str) -> dict:
    un, deux, *_ = _batiments(moteur)
    affaire_ouverte(moteur, "Interphone muet", jours=3, statut="en_cours")
    affaire_ouverte(
        moteur,
        "Dégât des eaux",
        jours=5,
        categorie="sinistre",
        perimetre_cible=json.dumps([code_batiment(un.id), code_batiment(deux.id)]),
    )
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/suivi-affaires")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _libelles(barres: list[dict]) -> set[str]:
    return {b["libelle"] for b in barres}


def _tranches(barres: list[dict]) -> set[str]:
    return {t["libelle"] for b in barres for t in b["tranches"]}


def test_le_suivi_a_l_ecran_en_francais_ne_change_pas(moteur):
    lu = _suivi(moteur, "fr")
    assert {(a["titre"], a["libelle_categorie"], a["libelle_statut"]) for a in lu["affaires"]} == {
        ("Interphone muet", "Panne", "Chez le syndic"),
        ("Dégât des eaux", "Sinistre", "Ouvert"),
    }
    assert _libelles(lu["par_categorie"]) == {"Panne", "Sinistre"}
    assert "Plusieurs bâtiments" in _tranches(lu["par_categorie"])
    assert {"Bât. 1", "Bât. 2"} <= _libelles(lu["par_batiment"])
    assert _tranches(lu["par_batiment"]) == {"Panne", "Sinistre"}


def test_le_suivi_a_l_ecran_en_anglais(moteur):
    lu = _suivi(moteur, "en")
    assert {(a["titre"], a["libelle_categorie"], a["libelle_statut"]) for a in lu["affaires"]} == {
        ("Interphone muet", "Fault", "With the managing agent"),
        ("Dégât des eaux", "Insurance claim", "Open"),
    }
    assert _libelles(lu["par_categorie"]) == {"Fault", "Insurance claim"}
    assert "Several blocks" in _tranches(lu["par_categorie"])
    assert "Plusieurs bâtiments" not in _tranches(lu["par_categorie"])
    assert _tranches(lu["par_batiment"]) == {"Fault", "Insurance claim"}
    #  Les clés ne bougent pas : l'écran les lit, la langue n'y touche pas.
    assert {b["cle"] for b in lu["par_categorie"]} == {"panne", "sinistre"}


def test_le_releve_lu_par_l_assistant_et_le_conseil_reste_francais(moteur):
    """Le relevé (`releve`) reste français : la traduction se fait au rendu."""
    from app.utils.suivi_affaires.releve import releve

    affaire_ouverte(moteur, "Interphone muet", jours=3, statut="en_cours")
    with Session(moteur) as s:
        (a,) = releve(s, None).affaires
    assert (a.libelle_categorie, a.libelle_statut) == ("Panne", "Chez le syndic")


# ── 2. Les constats des lots ───────────────────────────────────────────────────


def _patrimoine_a_constats(moteur) -> None:
    """Un lot sans propriétaire, une cave sans circulation, une clé qui ne tombe pas juste,
    un compte copropriétaire sans lot, une fiche qui annonce quatre lots."""
    with Session(moteur) as s:
        copro = s.exec(select(Copropriete)).first()
        copro.nb_lots_total = 4
        s.add(copro)
        logement = Lot(numero="901", type=TypeLot.appartement, nature=NatureLot.logement)
        cave = Lot(numero="902", type=TypeLot.cave, nature=NatureLot.cave)
        s.add(logement)
        s.add(cave)
        cle = CleDeCharges(code="gen", libelle="Générales", denominateur=100)
        s.add(cle)
        s.flush()
        s.add(QuotePartLot(lot_id=logement.id, cle_id=cle.id, numerateur=99))
        s.commit()
        compte(s, prefixe="proprio", roles_json=RoleUtilisateur.propriétaire.value)


def _constats(moteur, langue: str) -> dict[str, str]:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/lots/admin/constats")
    assert reponse.status_code == 200, reponse.text
    return {c["code"]: c["message"] for c in reponse.json()}


def test_les_constats_en_francais_ne_changent_pas(moteur):
    _patrimoine_a_constats(moteur)
    assert _constats(moteur, "fr") == {
        "sans_proprietaire": "Lot sans propriétaire actif : personne n'y est rattaché comme "
        "copropriétaire.",
        "proprietaire_sans_lot": "1 compte copropriétaire n'a aucun lot actif "
        "(Admin › Personnes › Utilisateurs).",
        "annexe_sans_circulation": "Cave ou place sans circulation : accès direct, ou état "
        "descriptif non importé.",
        "somme_cle": "« Générales » : les tantièmes en base font 99 pour un dénominateur de 100.",
        "batiment_sans_lettre": "Bâtiment sans la lettre de l'acte : Bât. 1, Bât. 2, Bât. 3, "
        "Bât. 4.",
        "total_fiche": "2 lot(s) en base, 4 sur la fiche de la copropriété "
        "(Admin › Copropriété › Identité).",
    }


def test_les_constats_en_anglais(moteur):
    _patrimoine_a_constats(moteur)
    assert _constats(moteur, "en") == {
        "sans_proprietaire": "Unit without an active owner: no one is linked to it as a co-owner.",
        "proprietaire_sans_lot": "1 co-owner account has no active unit (Admin › People › Users).",
        "annexe_sans_circulation": "Cellar or space without an access route: direct access, "
        "or schedule of units not imported.",
        "somme_cle": "‘Générales’: the co-ownership shares recorded add up to 99 for a "
        "denominator of 100.",
        #  Le bâtiment reste tel que le relevé le nomme (consigne de #3495).
        "batiment_sans_lettre": "Block without the letter from the deed: Block 1, Block 2, "
        "Block 3, Block 4.",
        "total_fiche": "2 unit(s) recorded, 4 on the co-owned building's record "
        "(Admin › Co-owned building › Identity).",
    }


def test_un_patrimoine_vide_se_dit_dans_la_langue(moteur):
    assert _constats(moteur, "fr") == {
        "aucun_lot": "Aucun lot en base : rien ne peut se contrôler."
    }
    assert _constats(moteur, "en") == {"aucun_lot": "No units recorded: nothing can be checked."}


def test_plusieurs_comptes_sans_lot_au_pluriel_dans_chaque_langue(moteur):
    _patrimoine_a_constats(moteur)
    with Session(moteur) as s:
        compte(s, prefixe="proprio2", roles_json=RoleUtilisateur.propriétaire.value)
    assert _constats(moteur, "fr")["proprietaire_sans_lot"] == (
        "2 comptes copropriétaires n'ont aucun lot actif (Admin › Personnes › Utilisateurs)."
    )
    assert _constats(moteur, "en")["proprietaire_sans_lot"] == (
        "2 co-owner accounts have no active unit (Admin › People › Users)."
    )


# ── 3. La phrase qui explique un lot ───────────────────────────────────────────


def _desserte(moteur) -> tuple[int, str]:
    """Un nœud de circulation de l'arbre (pas un stationnement), et son libellé servi."""
    from app.database import engine

    with Session(engine) as s:
        noeud = next(
            n
            for n in s.exec(select(Perimetre).order_by(Perimetre.id)).all()
            if n.parent_id is not None and n.desserte not in (None, "", "stationnement")
        )
    return noeud.id, P.perimetre_label_un(noeud.code)


def _deux_cles(s: Session, seconde: str) -> tuple[CleDeCharges, CleDeCharges]:
    """Les Générales et une seconde clé, sur 10 000 chacune, écrites."""
    cles = (
        CleDeCharges(code="gen", libelle="Générales", denominateur=10000),
        CleDeCharges(code="asc", libelle=seconde, denominateur=10000, ordre=1),
    )
    for cle in cles:
        s.add(cle)
    s.flush()
    return cles


def _lots_lus(moteur, langue: str) -> dict[str, dict]:
    """Les lots que le conseil lit (`GET /lots/admin/tous`), par numéro."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/lots/admin/tous")
    assert reponse.status_code == 200, reponse.text
    return {lot["numero"]: lot for lot in reponse.json()}


def _explications(moteur, langue: str) -> dict[str, str | None]:
    perimetre_id, _ = _desserte(moteur)
    with Session(moteur) as s:
        place = Lot(numero="450", type=TypeLot.parking, nature=NatureLot.parking, etage=-2)
        logement = Lot(numero="15", type=TypeLot.appartement, nature=NatureLot.logement, etage=2)
        s.add(place)
        s.add(logement)
        cle, ascenseur = _deux_cles(s, "Ascenseur A")
        s.add(LotPerimetre(lot_id=place.id, perimetre_id=perimetre_id, relation="desservi_par"))
        s.add(QuotePartLot(lot_id=place.id, cle_id=cle.id, numerateur=8))
        s.add(QuotePartLot(lot_id=place.id, cle_id=ascenseur.id, numerateur=34))
        s.add(QuotePartLot(lot_id=logement.id, cle_id=cle.id, numerateur=218))
        s.commit()
    return {numero: lot["explication"] for numero, lot in _lots_lus(moteur, langue).items()}


def test_l_explication_d_un_lot_en_francais_ne_change_pas(moteur):
    _, desserte = _desserte(moteur)
    assert _explications(moteur, "fr") == {
        "450": f"Cette place (SS 2) est desservie par {desserte}. Elle contribue aux charges "
        f"Générales pour 8/10{FINE}000 et Ascenseur A pour 34/10{FINE}000.",
        "15": f"Ce logement contribue aux charges Générales pour 218/10{FINE}000.",
    }


def test_l_explication_d_un_lot_en_anglais(moteur):
    _, desserte = _desserte(moteur)
    assert _explications(moteur, "en") == {
        "450": f"This space (Basement 2) is served by {desserte}. It contributes to service "
        f"charges: Générales for 8/10{FINE}000 and Ascenseur A for 34/10{FINE}000.",
        "15": f"This dwelling contributes to service charges: Générales for 218/10{FINE}000.",
    }


# ── 4. Les alertes d'un lot et la note d'une clé (#3518) ───────────────────────


def _lots_a_alertes(moteur, langue: str) -> dict:
    """Un lot sans désignation, une cave et une place sans rien, une place numérotée (pour
    que la copropriété numérote ses places et ses caves), deux clés qui ne tombent pas
    juste."""
    with Session(moteur) as s:
        s.add(Lot(numero="700", type=TypeLot.appartement))
        cave = Lot(numero="701", type=TypeLot.cave, nature=NatureLot.cave)
        place = Lot(numero="702", type=TypeLot.parking, nature=NatureLot.parking, etage=-1)
        s.add(cave)
        s.add(place)
        s.add(Lot(numero="703", type=TypeLot.cave, nature=NatureLot.cave, numero_usage="C3"))
        s.add(Lot(numero="704", type=TypeLot.parking, nature=NatureLot.parking, numero_usage="P4"))
        manque, trop = _deux_cles(s, "Ascenseur")
        s.add(QuotePartLot(lot_id=place.id, cle_id=manque.id, numerateur=9900))
        s.add(QuotePartLot(lot_id=place.id, cle_id=trop.id, numerateur=10003))
        s.commit()
    return _lots_lus(moteur, langue)


def _alertes(lot: dict) -> dict[str, str]:
    return {a["code"]: a["message"] for a in lot["alertes"]}


def _notes(lot: dict) -> dict[str, str | None]:
    return {q["cle"]: q["note"] for q in lot["quotes_parts"]}


ALERTES = {
    "fr": {
        "designation_absente": "La désignation de ce lot selon le règlement n'est pas encore "
        "importée : porte ou place, desserte et tantièmes s'afficheront ici quand elle le sera.",
        "sans_circulation": "Aucune circulation ne dessert ce lot dans l'application : il ne "
        "vous ouvre ni ascenseur ni escalier. Signalez-le au conseil syndical si le règlement "
        "en prévoit une.",
        "sans_tantieme": "Aucun tantième n'est enregistré pour ce lot : ses charges ne peuvent "
        "pas être expliquées ici.",
        "numero_cave": "Le numéro de la cave (celui de sa porte ou de son marquage, distinct du "
        "numéro de lot) n'est pas renseigné.",
        "numero_place": "Le numéro de la place (celui de sa porte ou de son marquage, distinct "
        "du numéro de lot) n'est pas renseigné.",
        "sans_niveau": "Le niveau de ce lot n'est pas renseigné.",
        "gen": f"Les parts que le règlement attribue à l'ensemble des lots totalisent 9{FINE}900 "
        f"pour 10{FINE}000 : il en manque 100, encore à reporter depuis les actes. Votre part, "
        "elle, est celle de l'acte.",
        "asc": f"Les parts que le règlement attribue à l'ensemble des lots totalisent "
        f"10{FINE}003 pour 10{FINE}000 : il y en a 3 de trop, à vérifier dans les actes. Votre "
        "part, elle, est celle de l'acte.",
    },
    "en": {
        "designation_absente": "This unit's description under the co-ownership rules has not "
        "been imported yet: door or space, access route and co-ownership shares will appear "
        "here once it is.",
        "sans_circulation": "No access route serves this unit in the application: it opens "
        "neither a lift nor a staircase for you. Tell the co-owners' council if the "
        "co-ownership rules provide for one.",
        "sans_tantieme": "No co-ownership share is recorded for this unit: its service charges "
        "cannot be explained here.",
        "numero_cave": "The cellar number (the one on its door or marking, distinct from the "
        "unit number) is not filled in.",
        "numero_place": "The space number (the one on its door or marking, distinct from the "
        "unit number) is not filled in.",
        "sans_niveau": "This unit's level is not filled in.",
        "gen": f"The shares that the co-ownership rules allocate to all units total 9{FINE}900 "
        f"out of 10{FINE}000: 100 are missing, still to be carried over from the deeds. Your "
        "own share is the one in your deed.",
        "asc": f"The shares that the co-ownership rules allocate to all units total "
        f"10{FINE}003 out of 10{FINE}000: there are 3 too many, to be checked in the deeds. "
        "Your own share is the one in your deed.",
    },
}


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_les_alertes_et_les_notes_d_un_lot_dans_la_langue(moteur, langue):
    lots = _lots_a_alertes(moteur, langue)
    attendu = ALERTES[langue]
    assert _alertes(lots["700"]) == {"designation_absente": attendu["designation_absente"]}
    assert _alertes(lots["701"]) == {
        "sans_circulation": attendu["sans_circulation"],
        "sans_tantieme": attendu["sans_tantieme"],
        "sans_numero_usage": attendu["numero_cave"],
        "sans_niveau": attendu["sans_niveau"],
    }
    assert _alertes(lots["702"])["sans_numero_usage"] == attendu["numero_place"]
    assert _notes(lots["702"]) == {"gen": attendu["gen"], "asc": attendu["asc"]}


# ── 5. « Bât. N » dans les barres du suivi, à l'écran et au PDF (#3518) ────────


@pytest.mark.parametrize("langue, batiment", [("fr", "Bât. {n}"), ("en", "Block {n}")])
def test_le_batiment_des_barres_du_suivi_se_dit_dans_la_langue(moteur, langue, batiment):
    """Le libellé « Bât. N » est CALCULÉ (`libelle_batiment`), pas écrit par la
    copropriété : il se dit dans la langue, comme sur les autres écrans."""
    lu = _suivi(moteur, langue)
    un, deux, *_ = _batiments(moteur)
    assert {batiment.format(n=un.numero), batiment.format(n=deux.numero)} <= _libelles(
        lu["par_batiment"]
    )
    if langue == "en":
        assert not any(b.startswith("Bât.") for b in _libelles(lu["par_batiment"]))


@pytest.mark.parametrize("langue, batiment", [("fr", "Bât. {n}"), ("en", "Block {n}")])
def test_le_pdf_du_suivi_nomme_le_batiment_dans_la_langue(moteur, monkeypatch, langue, batiment):
    from app.routers import suivi_affaires as routeur

    recus = []

    def generer(r, **kw):
        recus.append((r, kw["langue"]))
        return b"%PDF-1.7"

    monkeypatch.setattr(routeur, "generer_pdf", generer)
    un, *_ = _batiments(moteur)
    affaire_ouverte(moteur, "Fuite", jours=3, perimetre_cible=json.dumps([code_batiment(un.id)]))
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    assert http.post("/suivi-affaires/pdf").status_code == 200
    ((r, lue),) = recus
    assert lue == langue
    assert batiment.format(n=un.numero) in {b.libelle for b in r.par_batiment}


@pytest.mark.parametrize(
    "langue, racine", [("fr", "Toute la copropriété"), ("en", "The whole co-owned building")]
)
def test_la_racine_sans_arbre_se_dit_dans_la_langue(moteur, monkeypatch, langue, racine):
    """Sans arbre (installation neuve), la barre de la racine porte le repli du CODE : il
    se traduit. Le libellé de l'arbre, lui, est une donnée que l'administration écrit."""
    from app.utils.suivi_affaires import releve as module

    monkeypatch.setattr(module, "perimetre_label", lambda _codes, _langue: "")
    affaire_ouverte(moteur, "Interphone muet", jours=3)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    lu = http.get("/suivi-affaires").json()
    assert racine in _libelles(lu["par_batiment"])

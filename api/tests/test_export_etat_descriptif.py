"""L'export de l'état descriptif, prouvé en le réappliquant (#4030).

Le pendant de `test_export_imports.py`, pour l'import d'une autre forme : la table de
passage, puis « Appliquer ». Réappliquer un export ne change ni lot, ni clé, ni tantième.

Tout est fictif.
"""

from __future__ import annotations

from sqlmodel import select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Lot, TypeLot
from app.utils.etat_descriptif import FEUILLE_CLES, lire, lire_descriptions
from app.utils.etat_descriptif_application import appliquer, poser
from app.utils.etat_descriptif_export import xlsx_de_l_etat_descriptif
from app.utils.import_xlsx import feuille_du_classeur, lignes_du_classeur
from tests.aides_badges import lot_seme
from tests.conftest import poser_quatre_batiments


def _rejouer(session, contenu):
    poser(
        session,
        lignes_du_classeur(contenu),
        lire_descriptions(feuille_du_classeur(contenu, FEUILLE_CLES)),
    )
    return appliquer(session)


def test_l_etat_descriptif_se_reapplique_sans_rien_changer(session):
    #  Aucune circulation : elle demande l'arbre des périmètres, qu'une base neuve n'a pas ;
    #  `test_etat_descriptif.py` l'éprouve sur la base de l'application.
    b1, b2, *_ = poser_quatre_batiments(session)
    for b, lettre in ((b1, "X"), (b2, "Y")):
        session.get(Batiment, b).lettre_rcp = lettre
    logement = lot_seme(session, "901", TypeLot.appartement, b1, type_appartement="T2")
    lot_seme(session, "902", TypeLot.cave, b1)
    lot_seme(session, "951", TypeLot.appartement, b2)
    poser(
        session,
        [
            ("Lot", "Bâtiment", "Nature", "Numéro usage", "Niveau", "Lot origine", "Source")
            + ("Générales /100", "Escalier A' /10"),
            ("901", "X", "Appartement", "66", "7EME", None, None, 50, 4),
            ("902", "Y", "Cave", "C7", "1SS", None, None, 20, None),
            #  Un lot divisé : hors de l'application, ses tantièmes comptent toujours.
            ("950", "Y", "Appartement", None, "1ER", None, None, 30, 6),
            ("951", "Y", "Appartement", None, "1ER", "950", "acte du 01/01/2020", None, None),
        ],
        {"generales": "Le sol"},
    )
    appliquer(session)
    #  Une porte corrigée à l'écran, après l'import : c'est elle qui s'exporte.
    logement.numero_usage = "86"
    session.add(logement)
    session.flush()

    contenu = xlsx_de_l_etat_descriptif(session)
    lu = lire(lignes_du_classeur(contenu))
    par_lot = {ligne.lot: ligne for ligne in lu.lignes}
    assert not lu.erreurs and list(par_lot) == ["901", "902", "950", "951"]
    assert (par_lot["901"].numero_usage, par_lot["901"].niveau) == ("86", "7EME")
    #  Le mot de l'acte est rendu tel quel ; une simple nature (« Cave ») ne se garde pas (#3959).
    assert par_lot["901"].nature == "Appartement"
    assert (par_lot["902"].batiment, par_lot["902"].nature) == ("Y", "cave")
    assert (par_lot["951"].lot_origine, par_lot["951"].source) == ("950", "acte du 01/01/2020")
    assert [(c.code, c.denominateur) for c in lu.cles] == [
        ("generales", 100),
        ("escalier-a-prime", 10),
    ]
    assert sum(ligne.quotes.get("generales", 0) for ligne in lu.lignes) == 100

    avant = {(p.lot_id, p.cle_id): p.numerateur for p in session.exec(select(QuotePartLot)).all()}
    bilan = _rejouer(session, contenu)
    assert (bilan["lots"], bilan["cles_creees"], bilan["quotes_modifiees"]) == (3, 0, 0)
    assert avant == {
        (p.lot_id, p.cle_id): p.numerateur for p in session.exec(select(QuotePartLot)).all()
    }
    assert session.get(Lot, logement.id).numero_usage == "86"
    generales = session.exec(select(CleDeCharges).where(CleDeCharges.code == "generales")).one()
    assert generales.description == "Le sol"


def test_sans_etat_descriptif_applique_l_export_est_un_gabarit_deja_rempli(session):
    b1, *_ = poser_quatre_batiments(session)
    lot_seme(session, "12", TypeLot.appartement, b1, etage=2)
    lu = lire(lignes_du_classeur(xlsx_de_l_etat_descriptif(session)))
    (ligne,) = lu.lignes
    assert (ligne.lot, ligne.batiment, ligne.nature, ligne.niveau) == (
        "12",
        "1",
        "logement",
        "2EME",
    )
    assert lu.cles == [] and not lu.erreurs

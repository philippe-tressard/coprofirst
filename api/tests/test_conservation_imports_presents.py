"""Les noms d'import et le contact des présents ont leur durée (#3803, décision du 21/12/2026).

- Imports : les noms d'une ligne de classeur s'effacent **2 ans** après l'import, résolue
  ou non ; au réimport, une ligne dont le nom est effacé se reconnaît par son code seul.
- Présents des points du conseil : le téléphone et le courriel s'effacent à la
  validation du compte rendu, que le PDF validé n'imprime plus. Le jeton reste.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from types import SimpleNamespace

from sqlmodel import select

from app.models.acces import TelecommandeImport, VigikImport
from app.models.lot_import import LotImport
from app.models.points_conseil import PointConseil, PresentPoint
from app.utils import conservation_donnees as conservation
from app.utils import import_telecommandes, import_vigiks
from app.utils.points_conseil_pdf import _presents
from app.utils.points_conseil_validation import valider_point
from tests.aides_affaire import session  # noqa: F401

MAINTENANT = datetime(2026, 12, 21, 12, 0)
AUJOURD_HUI = date(2026, 12, 21)
LIMITE = MAINTENANT - timedelta(days=conservation.CONSERVATION_NOMS_IMPORT_JOURS)


def _purger(session):
    comptes = conservation.purger(session, MAINTENANT, AUJOURD_HUI)
    session.commit()
    session.expire_all()
    return comptes


def test_les_noms_d_import_s_effacent_a_deux_ans_resolus_ou_non(session):
    for jeton, importe in (
        ("vieux", LIMITE - timedelta(days=1)),
        ("recent", LIMITE + timedelta(days=1)),
    ):
        session.add(
            VigikImport(
                nom_proprietaire="Alix Exemple",
                nom_locataire="Sam Exemple",
                code=jeton,
                importe_le=importe,
                statut="resolu",
            )
        )
        session.add(
            TelecommandeImport(
                nom_proprietaire="Alix Exemple",
                nom_locataire="Sam Exemple",
                reference=jeton,
                importe_le=importe,
            )
        )
        session.add(
            LotImport(
                numero=jeton, type_raw="AP", nom_coproprietaire="Alix Exemple", importe_le=importe
            )
        )
    session.commit()

    assert _purger(session)["imports"] == 3

    vigiks = {v.code: v for v in session.exec(select(VigikImport))}
    assert (vigiks["vieux"].nom_proprietaire, vigiks["vieux"].nom_locataire) == (
        conservation.NOM_EFFACE,
        None,
    )
    assert vigiks["recent"].nom_proprietaire == "Alix Exemple"
    tcs = {t.reference: t for t in session.exec(select(TelecommandeImport))}
    assert (tcs["vieux"].nom_proprietaire, tcs["vieux"].nom_locataire) == (
        conservation.NOM_EFFACE,
        None,
    )
    assert tcs["recent"].nom_locataire == "Sam Exemple"
    lots = {lot.numero: lot for lot in session.exec(select(LotImport))}
    assert lots["vieux"].nom_coproprietaire is None
    assert lots["recent"].nom_coproprietaire == "Alix Exemple"
    assert _purger(session)["imports"] == 0  # idempotente


def test_au_reimport_un_nom_efface_se_reconnait_par_son_code(session):
    session.add(VigikImport(nom_proprietaire=conservation.NOM_EFFACE, code="V-1"))
    session.add(TelecommandeImport(nom_proprietaire=conservation.NOM_EFFACE, reference="T-1"))
    session.commit()

    vigik = import_vigiks._traiter_rows(
        [
            ["en-tête"],
            ["1", "12", "Alix Exemple", None, "V-1"],
            ["1", "13", "Alix Exemple", None, "V-2"],
        ],
        session,
        remplacer=False,
    )
    tc = import_telecommandes._traiter_rows(
        [["en-tête"], ["Alix Exemple", None, "T-1"], ["Alix Exemple", None, "T-2"]],
        session,
        remplacer=False,
    )
    assert (vigik["doublons"], vigik["importes"]) == (1, 1)
    assert (tc["doublons"], tc["importes"]) == (1, 1)


def _point_avec_present(session, etat: str):
    point = PointConseil(debut=datetime(2026, 12, 1, 18, 0), etat=etat)
    session.add(point)
    session.flush()
    present = PresentPoint(
        point_id=point.id,
        nature="invite",
        prenom="Alix",
        nom="Exemple",
        entreprise="Exemple SARL",
        telephone="01 23 45 67 89",
        email="alix@example.com",
        jeton_empreinte="empreinte",
    )
    session.add(present)
    session.commit()
    return point, present


def test_la_validation_efface_le_contact_des_presents_et_garde_le_jeton(session):
    point, present = _point_avec_present(session, "a_valider")
    valider_point(session, point, None)
    session.commit()
    session.expire_all()
    present = session.get(PresentPoint, present.id)
    assert (present.telephone, present.email) == (None, None)
    assert (present.nom, present.entreprise, present.jeton_empreinte) == (
        "Exemple",
        "Exemple SARL",
        "empreinte",
    )


def test_la_purge_rattrape_les_points_valides_et_laisse_les_autres(session):
    _, valide = _point_avec_present(session, "valide")
    _, en_cours = _point_avec_present(session, "en_cours")
    assert _purger(session)["presents"] == 1
    assert session.get(PresentPoint, valide.id).email is None
    assert session.get(PresentPoint, en_cours.id).email == "alix@example.com"


def test_le_compte_rendu_valide_n_imprime_plus_le_contact():
    present = SimpleNamespace(
        nature="invite",
        prenom="Alix",
        nom="Exemple",
        fonction=None,
        entreprise=None,
        telephone="01 23 45 67 89",
        email="alix@example.com",
    )
    cr = SimpleNamespace(presents=[present])
    assert "alix@example.com" in _presents(cr, projet=True)
    assert "alix@example.com" not in _presents(cr, projet=False)
    assert "01 23 45 67 89" not in _presents(cr, projet=False)

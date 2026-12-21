"""Un compte rendu déjà rangé se refait sans le contact des présents (#3803).

Décision de Philippe, 21/12/2026 14:55 : « oui regénérer ». Le document se recompose
depuis l'état d'aujourd'hui : il n'est remplacé que si son texte est celui d'avant,
aux seules coordonnées près. Sinon le PDF d'origine reste, et le contact aussi —
il est la seule trace de ce qui reste à refaire.

Les deux premiers tests remplacent le rendu (WeasyPrint) et la lecture (pypdf) par leur
résultat : ils jugent la garde, et l'ordre « refaire, puis effacer ». Le dernier rend un
vrai compte rendu, tel que l'imprimait le code d'avant, et le refait (CI seulement).
"""

from __future__ import annotations

from datetime import datetime

import pytest

from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.points_conseil import VALIDE, PointConseil, PresentPoint
from app.utils import points_conseil_pdf
from app.utils import points_conseil_regeneration as regeneration
from app.utils.stockage import DOSSIER_PRIVE, stockage
from tests.aides_affaire import session  # noqa: F401
from tests.aides_conservation import purger_et_relire
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_pdf import besoin_weasyprint
from tests.aides_points_conseil import intercepter_envois, point_termine

CLE = "prive/points-conseil/point-1-2026-12-01.pdf"
AVANT = (
    "Présents : Alix EXEMPLE — 01 23 45 67 89, alix@example.com · Zoe EXEMPLE\nÉtat décidé : Résolu"
)
APRES = "Présents : Alix EXEMPLE · Zoe\nEXEMPLE État décidé : Résolu"


@pytest.fixture()
def rendu(monkeypatch, disque_jetable):
    """Les octets d'un PDF sont ici son texte ; le nouveau rendu est `rendu.texte`."""
    etat = type("Rendu", (), {"texte": APRES})()
    monkeypatch.setattr(regeneration, "texte_du_pdf", lambda octets: octets.decode())
    monkeypatch.setattr(
        regeneration, "pdf_du_point", lambda session, point, user: etat.texte.encode()
    )
    stockage().ecrire(CLE, AVANT.encode())
    return etat


def _point_range(session) -> tuple[int, int]:
    point = PointConseil(debut=datetime(2026, 12, 1, 18, 0), etat="valide", pdf_cle=CLE)
    session.add(point)
    session.flush()
    present = PresentPoint(
        point_id=point.id,
        nature="invite",
        prenom="Alix",
        nom="Exemple",
        telephone="01 23 45 67 89",
        email="alix@example.com",
    )
    session.add(present)
    session.commit()
    return point.id, present.id


def test_le_pdf_range_est_refait_puis_le_contact_efface(session, rendu):
    _, present_id = _point_range(session)
    comptes = purger_et_relire(session)
    #  La base des tests est partagée : on juge ce point-ci, pas le total.
    assert comptes["comptes_rendus"] >= 1
    assert stockage().lire(CLE).decode() == APRES
    assert session.get(PresentPoint, present_id).email is None


def test_un_document_qui_a_change_ailleurs_reste_tel_quel(session, rendu):
    rendu.texte = APRES.replace("Résolu", "En cours")  # l'affaire a bougé depuis
    _, present_id = _point_range(session)
    purger_et_relire(session)
    assert stockage().lire(CLE).decode() == AVANT
    assert session.get(PresentPoint, present_id).email == "alix@example.com"


@besoin_weasyprint
def test_un_vrai_compte_rendu_se_refait_sans_le_courriel(moteur, monkeypatch, disque_jetable):
    intercepter_envois(monkeypatch)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    point_id, _, _ = point_termine(moteur, cs)  # l'invité porte un courriel
    imprimait = points_conseil_pdf._presents
    cle = f"{DOSSIER_PRIVE}/points-conseil/point-{point_id}.pdf"
    with Session(moteur) as s:
        point = s.get(PointConseil, point_id)
        point.etat = VALIDE
        #  Le PDF tel que le rangeait le code d'avant : le contact imprimé.
        monkeypatch.setattr(points_conseil_pdf, "_presents", lambda cr, projet: imprimait(cr, True))
        stockage().ecrire(cle, regeneration.pdf_du_point(s, point, None))
        monkeypatch.setattr(points_conseil_pdf, "_presents", imprimait)
        for colonne, v in stockage().colonnes(cle, "pdf").items():
            setattr(point, colonne, v)
        s.add(point)
        s.commit()
        assert "invite@exemple.test" in regeneration.texte_du_pdf(stockage().lire(cle))

        assert regeneration.regenerer_sans_contact(s, point)
        refait = regeneration.texte_du_pdf(stockage().lire(cle))
    assert "invite@exemple.test" not in refait and "Jean" in refait

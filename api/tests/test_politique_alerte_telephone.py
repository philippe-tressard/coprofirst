"""La politique dit, mot pour mot, que le téléphone lit lui-même l'alerte (#4053).

La migration 0412 pose les deux passages dans le texte SERVI, sous ses deux formes — le
gabarit, et celle de l'éditeur d'Admin › Pages légales (`&nbsp;`), que la production sert — :
une seconde passe n'écrit rien, le retour arrière rend le texte d'avant, un texte réécrit à la
main ne change pas. Cette partie se retire après la MEP ; la phrase acceptée, elle, reste.
"""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session

from app.auth.jetons_appareil import PORTEES
from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_notifications import CONSERVATION_ACCES_ALERTE, LECTURE_ALERTE
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

CLE = "politique_confidentialite"

#: Les textes acceptés par Philippe le 25/12/2026 (ticket #4053) : les changer est sa décision.
ACCEPTES = (
    "ni le contenu de l'avis, que l'application lit ensuite sur ce site. Pour afficher le titre "
    "et les premières lignes de l'alerte dans la notification, l'application les lit elle-même "
    "sur ce site, sans passer par Apple, Google ni CoproFirst, au moyen d'un accès propre à "
    "votre téléphone qui n'ouvre que la dernière alerte. Selon les réglages d'aperçu de votre "
    "téléphone, ces lignes peuvent apparaître sur l'écran verrouillé.",
    "sans que l'application l'ait renouvelé. L'accès qui permet au téléphone de lire la dernière "
    "alerte disparaît avec cet enregistrement, et au plus tard 60 jours après sa création.",
)


def _lu(texte: str) -> str:
    return re.sub(r"<[^>]+>", "", texte).replace("\xa0", " ").replace("&nbsp;", " ")


def test_les_passages_sont_ceux_acceptes():
    lu = _lu(DEFAULT_LEGAL[CLE])
    for accepte in ACCEPTES:
        assert lu.count(accepte) == 1


def test_la_duree_annoncee_est_celle_du_jeton():
    assert f"{PORTEES['avertissement'].duree.days}\xa0jours" in CONSERVATION_ACCES_ALERTE


def _editeur(texte: str) -> str:
    return texte.replace("<li>", "<li><p>").replace("</li>", "</p></li>").replace("\xa0", "&nbsp;")


def _servie(texte: str):
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add(ConfigSite(cle=CLE, valeur=texte))
        s.commit()
    return moteur


def _lire(moteur) -> str:
    with Session(moteur) as s:
        return s.get(ConfigSite, CLE).valeur


@pytest.mark.parametrize("forme", [str, _editeur], ids=["gabarit", "editeur"])
def test_les_passages_se_posent_une_fois_et_se_defont(forme):
    m = charger_migration("0412")
    apres = avant = forme(DEFAULT_LEGAL[CLE])
    for passage in (LECTURE_ALERTE, CONSERVATION_ACCES_ALERTE):
        assert forme(passage) in avant
        avant = avant.replace(forme(passage), "")
    moteur = _servie(avant)
    jouer_pas(moteur, m.upgrade)
    assert _lire(moteur) == apres
    jouer_pas(moteur, m.upgrade)
    assert _lire(moteur) == apres, "rejouée, elle écrit deux fois"
    jouer_pas(moteur, m.downgrade)
    assert _lire(moteur) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = _servie("<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, charger_migration("0412").upgrade)
    assert _lire(moteur) == "<p>Texte de la copropriété.</p>"

"""À la validation d'un compte, le bail d'un parent reste à ce parent (#4496).

Zoé Leroy s'inscrit. Marc Leroy, du même nom de famille, a un bail saisi à son nom, sans compte.
Par son bailleur comme par le fichier des lots, elle entre dans le logement : lui garde son bail, son
nom, son courriel et le badge que ce bail lui a remis. Seuls les baux à son nom à elle la rejoignent,
et se cherchent sur tous les lots de son bailleur. « Mes lots », où c'est elle qui répond, reste à part
(`test_bail_d_un_parent`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Optional

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.core import (
    StatutUtilisateur,
    TypeLien,
    TypeLot,
    UserLot,
    Utilisateur,
    Vigik,
)
from app.utils import horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from tests.aides_base import compte
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import vigik_du_lot
from tests.aides_lots_demandes import le_jour_du_depart_passe, passer
from tests.aides_second_locataire import (
    alertes,
    bailleur,
    gestionnaire,
    locataire,
    logement,
    lots_de,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

MARC, LEROY, ZOE = ("Leroy", "Marc"), ("Leroy", None), ("Leroy", "Zoé")
PERRIN, DURAND = ("Perrin", "Guy"), ("Durand", "Luc")
LOGEMENT, CAVE = 0, 1
AUTRE_ADRESSE, SON_ADRESSE = "famille@exemple.test", "zoe.leroy@exemple.test"

#: Son bailleur est inscrit, seul, et les baux le nomment ; ou il possède les lots avec quelqu'un
#: d'inscrit aussi, et les baux ne nomment personne (`bailleur_du_lot`) ; ou seul le fichier le dit.
NOMME, A_DEUX, FICHIER = "nommé aux baux", "deux copropriétaires", "fichier des lots"


@dataclass
class Scene:
    """Un logement et une cave du même propriétaire, les baux saisis dans l'ordre, et Zoé validée."""

    lots: list[int] = field(default_factory=list)
    baux: list[int] = field(default_factory=list)
    #: Le badge que chaque bail a remis ; et celui du logement que personne n'a.
    remis: list[int] = field(default_factory=list)
    libre: int = 0
    zoe: int = 0
    dit: dict = field(default_factory=dict)


def _courriel(prenom: Optional[str]) -> Optional[str]:
    return f"{prenom.lower()}@exemple.test" if prenom else None


def _a_deux(s, *lots) -> None:
    """Jeanne Caron possède ces lots avec lui : aucun bail n'y a de bailleur."""
    elle = compte(s, nom="Caron", prenom="Jeanne", statut=StatutUtilisateur.copropriétaire_bailleur)
    for lot in lots:
        s.add(UserLot(user_id=elle.id, lot_id=lot.id, type_lien=TypeLien.bailleur, actif=True))
    s.commit()


def _bail(lot_id: int, chez: Optional[int], qui, comment: str, **dit) -> LocationBail:
    """« part » : dans dix jours ; « attendu » : le lendemain ; « loue » : en cours."""
    depart = horloge.aujourd_hui() + timedelta(days=10)
    quand = {
        "loue": {},
        "part": {"date_sortie_reelle": depart, "statut": StatutBail.en_cours_sortie},
        "attendu": {"date_entree": depart + timedelta(days=1)},
    }[comment]
    nom, prenom = qui
    dit = {"locataire_nom": nom, "locataire_prenom": prenom, **dit}
    dit.setdefault("locataire_email", _courriel(prenom))
    return LocationBail(lot_id=lot_id, bailleur_id=chez, **dit, **quand)


def _valider(moteur, par: str, *baux, y_loue=None, **dit) -> Scene:
    """`baux` : (quel lot, qui, comment). `y_loue` : quelqu'un qui a le logement par son compte.
    `dit` : ce que les baux disent de plus."""
    vue = Scene()
    with Session(moteur) as s:
        gestionnaire(s)
        lots = [logement(s), logement(s, "14", TypeLot.cave)]
        chez = bailleur(s, *lots) if par != FICHIER else None
        if par == A_DEUX:
            _a_deux(s, *lots)
        for quel, qui, comment in baux:
            bail = _bail(lots[quel].id, chez if par == NOMME else None, qui, comment, **dit)
            s.add(bail)
            s.commit()
            badge = {"bail_id": bail.id, "chez_locataire": True}
            vue.remis.append(vigik_du_lot(s, lots[quel], f"R{bail.id}", **badge).id)
            vue.baux.append(bail.id)
        if y_loue:
            locataire(s, *y_loue, lots[LOGEMENT])
        vue.libre, vue.lots = vigik_du_lot(s, lots[LOGEMENT], "L12").id, [lot.id for lot in lots]
        elle = locataire(s, *ZOE, email=SON_ADRESSE, cree_le=horloge.maintenant())
        vue.zoe, vue.dit = elle.id, auto_match_pour_utilisateur(elle, s)
        s.commit()
    return vue


def _ce_qu_elle_a(
    moteur, vue: Scene, qui: Optional[int] = None
) -> tuple[list[int], list[int], bool]:
    """Ses lots et ses baux, par leur rang ; et le badge libre du logement est-il chez elle ?
    `qui` : un autre que Zoé."""
    qui = qui or vue.zoe
    with Session(moteur) as s:
        lots, badge = lots_de(s, qui), s.get(Vigik, vue.libre)
        return (
            [rang for rang, lot_id in enumerate(vue.lots) if lot_id in lots],
            [r for r, i in enumerate(vue.baux) if s.get(LocationBail, i).locataire_id == qui],
            badge.user_id == qui,
        )


def _garde_tout(
    moteur, vue: Scene, rang: int, prenom: Optional[str] = "Marc", courriel: Optional[str] = None
) -> None:
    """Ce bail est resté à qui l'avait : son nom, son courriel, et le badge qu'il lui a remis."""
    with Session(moteur) as s:
        bail, badge = s.get(LocationBail, vue.baux[rang]), s.get(Vigik, vue.remis[rang])
        dit = (bail.locataire_id, bail.locataire_nom, bail.locataire_prenom, bail.locataire_email)
        assert dit == (None, "Leroy", prenom, courriel or _courriel(prenom))
        assert (badge.bail_id, badge.user_id) == (bail.id, None)


# ── Par son bailleur ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("comment", ["loue", "part"])
@pytest.mark.parametrize("au_logement", [MARC, LEROY], ids=["Marc Leroy", "Leroy"])
@pytest.mark.parametrize("par", [NOMME, A_DEUX])
def test_son_bail_sur_la_cave_ne_lui_donne_pas_celui_du_logement(moteur, par, au_logement, comment):
    """Ses baux se cherchent sur tous les lots de son bailleur, pas sur le seul logement."""
    vue = _valider(moteur, par, (LOGEMENT, au_logement, comment), (CAVE, ZOE, "loue"))
    assert _ce_qu_elle_a(moteur, vue) == ([LOGEMENT], [], True)
    _garde_tout(moteur, vue, 0, au_logement[1])


def test_une_cave_que_son_bailleur_n_a_pas_a_son_compte_compte_aussi(moteur):
    """Le fichier des lots dit qu'elle est à lui : « Mes lots » la propose, et ses baux s'y cherchent."""
    with Session(moteur) as s:
        lot, cave = logement(s), logement(s, "14", TypeLot.cave)
        bailleur(s, lot)
        _a_deux(s, lot)
        s.add_all([_bail(lot.id, None, LEROY, "loue"), _bail(cave.id, None, ZOE, "loue")])
        s.commit()
        elle, lot_id = locataire(s, *ZOE, cree_le=horloge.maintenant()).id, lot.id
        auto_match_pour_utilisateur(s.get(Utilisateur, elle), s)
        s.commit()
        assert lots_de(s, elle) == {lot_id}
        assert {b.locataire_id for b in s.exec(select(LocationBail)).all()} == {None}


@pytest.mark.parametrize(
    ("par", "baux"),
    [
        (A_DEUX, [(LOGEMENT, MARC, "loue")]),
        (A_DEUX, [(LOGEMENT, MARC, "part")]),
        (NOMME, [(LOGEMENT, MARC, "loue"), (CAVE, MARC, "loue")]),
    ],
    ids=["il loue", "il part", "logement et cave"],
)
def test_sans_bail_a_elle_son_parent_garde_le_sien(moteur, par, baux):
    vue = _valider(moteur, par, *baux)
    assert _ce_qu_elle_a(moteur, vue) == ([LOGEMENT], [], True)
    for rang in range(len(baux)):
        _garde_tout(moteur, vue, rang)


@pytest.mark.parametrize("par", [NOMME, A_DEUX])
def test_son_bail_du_logement_la_rejoint_et_son_parent_garde_la_cave(moteur, par):
    vue = _valider(moteur, par, (LOGEMENT, ZOE, "loue"), (CAVE, MARC, "loue"))
    assert _ce_qu_elle_a(moteur, vue) == ([LOGEMENT], [0], True)
    _garde_tout(moteur, vue, 1)


def test_le_seul_bail_de_son_bailleur_la_rejoint(moteur):
    """Son bailleur n'a que celui-là à donner : au nom d'un parent aussi, il est pour elle."""
    vue = _valider(moteur, NOMME, (LOGEMENT, MARC, "loue"))
    assert _ce_qu_elle_a(moteur, vue) == ([], [0], False)


@pytest.mark.parametrize("la_cave_est_a_elle", [True, False])
def test_un_autre_y_loue_et_son_parent_y_est_attendu(moteur, la_cave_est_a_elle):
    """Luc Durand loue le logement : le bail qui attend Marc ne le donne pas à Zoé."""
    baux = [(LOGEMENT, PERRIN, "part"), (LOGEMENT, MARC, "attendu")]
    if la_cave_est_a_elle:
        baux.append((CAVE, ZOE, "loue"))
    vue = _valider(moteur, A_DEUX, *baux, y_loue=DURAND)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    _garde_tout(moteur, vue, 1)
    with Session(moteur) as s:
        assert len(alertes(s)) == 1


# ── Par le fichier des lots ───────────────────────────────────────────────────


def test_par_le_fichier_elle_a_les_lots_et_son_parent_garde_son_bail(moteur):
    """Les deux moitiés : le rattachement d'office, badge libre compris ; et rien de perdu pour lui."""
    vue = _valider(moteur, FICHIER, (LOGEMENT, MARC, "loue"))
    assert vue.dit["lots_d_office"] == 2
    assert _ce_qu_elle_a(moteur, vue) == ([LOGEMENT, CAVE], [], True)
    _garde_tout(moteur, vue, 0)


@pytest.mark.parametrize("la_cave_reste", [False, True], ids=["le logement", "et garde la cave"])
@pytest.mark.parametrize("qui", [MARC, LEROY], ids=["Marc Leroy", "Leroy"])
def test_un_parent_part_rien_d_office_et_le_suivant_a_les_lots(
    moteur, monkeypatch, qui, la_cave_reste
):
    """La sortie est déjà écrite : le lot se demande, et il est libre ce jour-là pour Luc Durand."""
    baux = [(LOGEMENT, qui, "part"), (CAVE, qui, "loue")][: 1 + la_cave_reste]
    vue = _valider(moteur, FICHIER, *baux, locataire_email=AUTRE_ADRESSE)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    _garde_tout(moteur, vue, 0, qui[1], AUTRE_ADRESSE)
    le_jour_du_depart_passe(moteur, monkeypatch)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    if not la_cave_reste:
        luc = passer(moteur, "fichier", vue.lots, *DURAND)
        assert _ce_qu_elle_a(moteur, vue, luc) == ([LOGEMENT, CAVE], [], True)


#: Luc Durand loue un de ces lots, ou y est attendu, et un bail « Leroy » y est saisi, sans prénom ni
#: courriel : peut-être elle. Ce que les baux disent, et s'il a le logement par son compte.
AVEC_DURAND = {
    "par son compte": ([(LOGEMENT, LEROY, "loue")], DURAND),
    "par un bail": ([(LOGEMENT, LEROY, "loue"), (LOGEMENT, DURAND, "loue")], None),
    "la cave": ([(LOGEMENT, LEROY, "loue"), (CAVE, LEROY, "loue"), (CAVE, DURAND, "loue")], None),
    "la cave seule": ([(CAVE, LEROY, "loue"), (CAVE, DURAND, "loue")], None),
    "Leroy part": ([(LOGEMENT, LEROY, "part")], DURAND),
    "deux qui se suivent": ([(LOGEMENT, LEROY, "part"), (LOGEMENT, LEROY, "attendu")], DURAND),
    "il est attendu": ([(LOGEMENT, LEROY, "part"), (LOGEMENT, DURAND, "attendu")], None),
    "attendu à la cave": ([(CAVE, LEROY, "part"), (CAVE, DURAND, "attendu")], None),
}


@pytest.mark.parametrize("quoi", AVEC_DURAND)
def test_son_nom_de_famille_ne_repond_pas_avec_un_autre_foyer(moteur, quoi):
    baux, y_loue = AVEC_DURAND[quoi]
    vue = _valider(moteur, FICHIER, *baux, y_loue=y_loue)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    _garde_tout(moteur, vue, 0, None)


def test_ses_nom_et_prenom_repondent_meme_la_ou_un_autre_foyer_loue(moteur):
    """Le conseil a écrit que c'était elle : elle loue là avec lui."""
    vue = _valider(moteur, FICHIER, (LOGEMENT, ZOE, "loue"), y_loue=DURAND)
    assert _ce_qu_elle_a(moteur, vue)[:2] == ([LOGEMENT, CAVE], [0])


@pytest.mark.parametrize("par", [NOMME, FICHIER])
def test_un_parent_attendu_ne_lui_donne_rien_d_office(moteur, par):
    """Guy Perrin n'est pas encore parti, et c'est Marc qu'on attend après lui."""
    baux = [(LOGEMENT, PERRIN, "part"), (LOGEMENT, MARC, "attendu"), (CAVE, MARC, "loue")]
    vue = _valider(moteur, par, *baux)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    _garde_tout(moteur, vue, 1)
    _garde_tout(moteur, vue, 2)


@pytest.mark.parametrize("quand", ["y loue", "y est attendu"])
@pytest.mark.parametrize("qui", [MARC, LEROY], ids=["Marc Leroy", "Leroy"])
def test_un_autre_foyer_au_logement_ne_laisse_rien_d_office(moteur, qui, quand):
    """Le bail d'un parent ne s'oppose pas à elle, mais ne répond pas pour Luc Durand."""
    if quand == "y loue":
        baux, y_loue = [(LOGEMENT, qui, "loue")], DURAND
    else:
        baux, y_loue = [(LOGEMENT, qui, "part"), (LOGEMENT, DURAND, "attendu")], None
    vue = _valider(moteur, FICHIER, *baux, y_loue=y_loue, locataire_email=AUTRE_ADRESSE)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)


@pytest.mark.parametrize("suivant", [MARC, LEROY], ids=["Marc Leroy", "Leroy"])
@pytest.mark.parametrize("partant", [MARC, LEROY], ids=["Marc Leroy part", "Leroy part"])
def test_un_parent_attendu_apres_un_parent_ne_laisse_rien_d_office(moteur, partant, suivant):
    baux = [(LOGEMENT, partant, "part"), (LOGEMENT, suivant, "attendu")]
    vue = _valider(moteur, FICHIER, *baux, locataire_email=AUTRE_ADRESSE)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)


def test_attendue_elle_meme_son_bail_la_rejoint(moteur):
    """À ses nom et prénom : elle a son bail, et le lot le jour de son entrée."""
    vue = _valider(moteur, FICHIER, (LOGEMENT, PERRIN, "part"), (LOGEMENT, ZOE, "attendu"))
    assert _ce_qu_elle_a(moteur, vue) == ([CAVE], [1], False)


# ── Un bail qui ne dit pas de prénom ──────────────────────────────────────────


def _le_bail_de_leroy(moteur, par: str, **champs) -> Scene:
    """« Leroy », sans prénom, au logement : peut-être elle."""
    return _valider(moteur, par, (LOGEMENT, LEROY, "loue"), **champs)


@pytest.mark.parametrize("comment", ["loue", "part"])
@pytest.mark.parametrize("par", [A_DEUX, FICHIER])
def test_sans_prenom_et_sans_autre_indice_il_la_rejoint(moteur, par, comment):
    """Personne d'autre ne loue là, ni n'y est attendu : elle n'a rien à demander."""
    lots, baux, libre = _ce_qu_elle_a(moteur, _valider(moteur, par, (LOGEMENT, LEROY, comment)))
    assert LOGEMENT in lots and (baux, libre) == ([0], True)


@pytest.mark.parametrize("par", [A_DEUX, FICHIER])
def test_sans_prenom_le_courriel_d_un_autre_le_garde(moteur, par):
    vue = _le_bail_de_leroy(moteur, par, locataire_email=AUTRE_ADRESSE)
    lots, baux, libre = _ce_qu_elle_a(moteur, vue)
    assert LOGEMENT in lots and (baux, libre) == ([], True)
    _garde_tout(moteur, vue, 0, None, AUTRE_ADRESSE)


@pytest.mark.parametrize("par", [A_DEUX, FICHIER])
def test_sans_prenom_son_courriel_ecrit_autrement_est_le_sien(moteur, par):
    """Ni la casse ni les espaces ne font une autre adresse (`adresse_compte.normaliser_adresse`)."""
    vue = _le_bail_de_leroy(moteur, par, locataire_email=" Zoe.Leroy@Exemple.test ")
    lots, baux, _ = _ce_qu_elle_a(moteur, vue)
    assert LOGEMENT in lots and baux == [0]


def test_a_ses_nom_et_prenom_un_autre_courriel_ne_compte_pas(moteur):
    """Elle s'inscrit avec une autre adresse que celle qu'on avait notée."""
    vue = _valider(moteur, A_DEUX, (LOGEMENT, ZOE, "loue"), locataire_email=AUTRE_ADRESSE)
    assert _ce_qu_elle_a(moteur, vue)[1] == [0]


def test_sans_prenom_son_parent_qui_y_loue_le_garde(moteur):
    """Marc loue le logement par son compte : « Leroy » est aussi bien lui."""
    vue = _le_bail_de_leroy(moteur, A_DEUX, y_loue=MARC)
    assert _ce_qu_elle_a(moteur, vue)[:2] == ([LOGEMENT], [])
    _garde_tout(moteur, vue, 0, None)


def test_sans_prenom_son_parent_attendu_le_garde(moteur):
    """Marc a un compte, et son bail attend que « Leroy » parte : à qui est ce départ ? On ne sait."""
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        _a_deux(s, lot)
        de_leroy, de_marc = (
            _bail(lot.id, None, qui, comment)
            for qui, comment in ((LEROY, "part"), ((None, None), "attendu"))
        )
        de_marc.locataire_id = locataire(s, *MARC).id
        s.add(de_leroy)
        s.commit()
        s.add(de_marc)
        s.commit()
        elle, bail_id = locataire(s, *ZOE, cree_le=horloge.maintenant()), de_leroy.id
        auto_match_pour_utilisateur(elle, s)
        s.commit()
        assert lots_de(s, elle.id) == {lot.id}
        assert s.get(LocationBail, bail_id).locataire_id is None


# ── Ce que la validation en dit ───────────────────────────────────────────────


@pytest.mark.parametrize("par", [NOMME, A_DEUX, FICHIER])
def test_l_annonce_cherche_ses_baux_sur_les_memes_lots(moteur, par):
    """Son bail est à la cave ; celui du logement, qui finit, n'est pas le sien : Luc Durand y est
    attendu, et « Mes lots » la ferait attendre pour ces deux lots. La validation le dit."""
    baux = [(LOGEMENT, LEROY, "part"), (LOGEMENT, DURAND, "attendu"), (CAVE, ZOE, "loue")]
    vue = _valider(moteur, par, *baux)
    assert _ce_qu_elle_a(moteur, vue) == ([], [], False)
    assert vue.dit["promis_a"] == ["Luc DURAND"]

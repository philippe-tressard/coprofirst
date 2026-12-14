"""Une citation ne montre un nom protégé qu'à l'administrateur — le masque, en lui-même.

Ce qui est tenu ici, sans base : ce que `utils/visibility/noms_proteges.MasqueNoms`
reconnaît et ce qu'il laisse, et `reserve_lue_par`, qui décide pour QUI il s'applique.
Le parcours servi (questions au règlement, trois lecteurs) est tenu par
`test_question_reglement_noms.py`.
"""

from __future__ import annotations

import unicodedata

import pytest

from app.models.core import RoleUtilisateur, Utilisateur
from app.utils.question_reglement.texte import CODE_CATEGORIE, CODE_CATEGORIE_AG
from app.utils.visibility.noms_proteges import (
    EXCLUSIONS_CIVILITE,
    JETON_NOM_MASQUE,
    MasqueNoms,
    reserve_lue_par,
)

J = JETON_NOM_MASQUE

#: Pour chaque exclusion, la forme que le motif prendrait sans elle.
EXEMPLES_D_EXCLUSION = {
    "d'oeuvre": "Le MAÎTRE D'ŒUVRE dirige les travaux.",
    "d'ouvrage": "Le MAÎTRE D'OUVRAGE reçoit les travaux.",
}


def _masque(noms=(), exclusions=EXCLUSIONS_CIVILITE):
    return MasqueNoms(noms, J, exclusions=exclusions)


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ("L'acte reçu par Maître Dupont, notaire.", f"L'acte reçu par Maître {J}, notaire."),
        ("Reçu par Me Jean DUPONT le même jour.", f"Reçu par Me {J} le même jour."),
        ("PAR-DEVANT MAÎTRE DUPONT, NOTAIRE", f"PAR-DEVANT MAÎTRE {J}, NOTAIRE"),
        ("Par Maitre Jean-Baptiste MARTIN-LEROY.", f"Par Maitre {J}."),
        ("Maître Jean de Martin et Maître Paul Roy", f"Maître {J} et Maître {J}"),
    ],
)
def test_maitre_suivi_d_un_nom_est_masque_jusqu_au_bout_du_nom(texte, attendu):
    assert _masque()(texte) == attendu


@pytest.mark.parametrize(
    "texte",
    [
        "Le maître d'œuvre dirige les travaux.",
        "Le Maître d'ouvrage reçoit les travaux.",
        "Le maître de l'ouvrage et le syndic.",
        "Me voici devant l'immeuble.",
        *EXEMPLES_D_EXCLUSION.values(),
    ],
)
def test_maitre_sans_nom_reste_tel_quel(texte):
    assert _masque()(texte) == texte


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ("LE MAÎTRE D'OUVRAGE DUPONT, NOTAIRE.", f"LE MAÎTRE D'OUVRAGE {J}, NOTAIRE."),
        ("Le Maître d'œuvre Martin dirige.", f"Le Maître d'œuvre {J} dirige."),
        ("Le maître d'ouvrage signe.", "Le maître d'ouvrage signe."),
        ("LE MAÎTRE D'ŒUVRE, PUIS LE SYNDIC.", "LE MAÎTRE D'ŒUVRE, PUIS LE SYNDIC."),
    ],
)
def test_une_exclusion_n_ecarte_que_ses_propres_mots(texte, attendu):
    assert _masque()(texte) == attendu


def test_chaque_exclusion_a_son_cas_et_sert():
    """Une exclusion qui ne sert plus se retire : chacune a sa forme, masquée sans elle."""
    assert set(EXEMPLES_D_EXCLUSION) == set(EXCLUSIONS_CIVILITE)
    for cle, exemple in EXEMPLES_D_EXCLUSION.items():
        sans_elle = {k: v for k, v in EXCLUSIONS_CIVILITE.items() if k != cle}
        assert J in _masque(exclusions=sans_elle)(exemple), f"`{cle}` ne sert à rien"


@pytest.mark.parametrize(
    "declare",
    ["Hélène Durand", "helene durand", "HÉLÈNE DURAND", "  Hélène   Durand  ", "Hélène-Durand"],
)
def test_un_nom_declare_est_attrape_sous_ses_variantes(declare):
    texte = "Au profit de Madame Hélène Durand, puis de HÉLÈNE  DURAND et d'hélène-durand."
    assert _masque([declare])(texte) == f"Au profit de Madame {J}, puis de {J} et d'{J}."


def test_un_texte_en_forme_decomposee_est_masque_comme_l_autre():
    texte = unicodedata.normalize("NFD", "Par Maître Hélène DURAND pour Hélène Durand.")
    assert _masque([unicodedata.normalize("NFD", "Hélène Durand")])(texte) == (
        f"Par Maître {J} pour {J}."
    )


def test_un_nom_declare_ne_masque_pas_l_interieur_d_un_mot():
    assert _masque(["Roy"])("Il peut octroyer un droit à M. Roy.") == (
        f"Il peut octroyer un droit à M. {J}."
    )


def test_une_entree_vide_ou_trop_courte_ne_masque_rien():
    texte = "Il a la jouissance du jardin."
    assert _masque(["", "   ", "a", "-"])(texte) == texte


def test_liste_vide_seul_le_motif_joue():
    texte = "Maître Dupont pour Madame Hélène Durand."
    assert _masque()(texte) == f"Maître {J} pour Madame Hélène Durand."


def _compte(*roles: RoleUtilisateur) -> Utilisateur:
    return Utilisateur(
        email="lecteur@exemple.test",
        hashed_password="x",
        roles_json=",".join(r.value for r in roles),
    )


@pytest.mark.parametrize("code", [CODE_CATEGORIE, CODE_CATEGORIE_AG])
def test_la_reserve_decide_pour_qui_le_masque_s_applique(code):
    valeurs = {"citation": "Reçu par Maître Dupont.", "acte": None}
    masque = _masque()
    assert reserve_lue_par(_compte(RoleUtilisateur.admin), code, valeurs, masque) == valeurs
    for roles in (
        (RoleUtilisateur.conseil_syndical,),
        (RoleUtilisateur.propriétaire, RoleUtilisateur.résident),
    ):
        lues = reserve_lue_par(_compte(*roles), code, valeurs, masque)
        assert lues == {"citation": f"Reçu par Maître {J}.", "acte": None}


def test_plusieurs_categories_la_plus_restrictive_decide():
    """Un texte rédigé d'après plusieurs catégories se masque dès que le lecteur ne
    franchit pas la réserve de L'UNE d'elles ; un lieu que tous lisent est masqué."""
    valeurs = {"reponse": "Reçu par Maître Dupont."}
    masque, cs = _masque(), _compte(RoleUtilisateur.conseil_syndical)
    hors_reserve = "pv_ag"  #  une catégorie hors de `CATEGORIES_ADMIN_SEUL`
    assert reserve_lue_par(cs, (hors_reserve,), valeurs, masque) == valeurs  #  cas zéro
    masquees = {"reponse": f"Reçu par Maître {J}."}
    assert reserve_lue_par(cs, (hors_reserve, CODE_CATEGORIE), valeurs, masque) == masquees
    assert reserve_lue_par(None, (hors_reserve,), valeurs, masque) == masquees
    admin = _compte(RoleUtilisateur.admin)
    assert reserve_lue_par(admin, (CODE_CATEGORIE, CODE_CATEGORIE_AG), valeurs, masque) == valeurs


def test_l_avis_se_sert_du_reglement_et_des_ag_dont_il_tire_quelque_chose():
    from app.models.reglement import QuestionReglement
    from app.utils.question_reglement.redige import categories_lues

    def avis(**champs) -> QuestionReglement:
        return QuestionReglement(question="?", verdict="oui", reponse="r", texte_id=1, **champs)

    assert categories_lues(avis()) == (CODE_CATEGORIE,)
    assert categories_lues(avis(selon_ag="<p>AG</p>")) == (CODE_CATEGORIE, CODE_CATEGORIE_AG)
    extrait_ag = '[{"citation": "c", "source": "ag"}]'
    assert categories_lues(avis(extraits_json=extrait_ag)) == (CODE_CATEGORIE, CODE_CATEGORIE_AG)

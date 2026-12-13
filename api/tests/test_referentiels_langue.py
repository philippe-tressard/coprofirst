"""Les référentiels d'une affaire et d'un point du conseil se servent dans la langue de la
requête (#3392, #3404).

Les apps et le site en tirent les colonnes du Kanban, le filtre « Suivi », l'ancien état
d'une Suite, les catégories de la création et les moyens d'une réunion : servis en français,
un compte anglais les lisait en français. Les CODES ne se traduisent jamais : c'est la clé
que les clients comparent. Le garde-fou de la classe (aucune table lue en direct dans un
routeur, aucune fonction « à langue » sans sa langue) est `test_langue_explicite.py` ; ce
fichier-ci prouve le comportement.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.models.core import RoleUtilisateur
from app.routers import points_conseil
from app.routers.tickets.referentiels import referentiels, referentiels_pour
from app.utils.messages_api import formuler
from tests.aides_affaire import _compte, session  # noqa: F401


#: Les mots qui s'écrivent de même dans les deux langues : leur anglais EST le français.
IDENTIQUES = {"Bug", "Question"}


def _requete(langue: str) -> SimpleNamespace:
    """Une requête dont le compte a choisi `langue` — ce que `langue_de_la_requete` lit."""
    return SimpleNamespace(state=SimpleNamespace(langue_du_compte=langue), headers={})


def _libelles(r) -> list[str]:
    return (
        [c.libelle for c in r.categories]
        + [c.description for c in r.categories]
        + [s.libelle for s in r.statuts]
        + [c.libelle for c in r.colonnes_kanban]
        + [c.libelle_court for c in r.colonnes_kanban]
        + [n.libelle for n in r.natures]
    )


def _codes(r) -> list[str]:
    return (
        [c.code for c in r.categories]
        + [s.code for s in r.statuts]
        + [c.code for c in r.colonnes_kanban]
        + [n.code for n in r.natures]
    )


def test_la_route_sert_les_referentiels_dans_la_langue_du_compte(session):  # noqa: F811
    user = _compte(session)
    fr = referentiels(_requete("fr"), user)
    en = referentiels(_requete("en"), user)
    assert _libelles(fr) == _libelles(referentiels_pour(user)), "le français a changé"
    restes = sorted({f for f, e in zip(_libelles(fr), _libelles(en)) if f == e} - IDENTIQUES)
    assert not restes, f"libellés servis en français à un compte anglais : {restes}"
    assert _codes(en) == _codes(fr), "un code s'est traduit : les clients ne le trouvent plus"


def test_les_colonnes_du_kanban_se_disent_en_anglais(session):  # noqa: F811
    en = referentiels(_requete("en"), _compte(session))
    colonnes = {c.code: (c.libelle, c.libelle_court) for c in en.colonnes_kanban}
    assert colonnes["syndic"] == ("Managing agent (in progress)", "Managing agent")
    assert colonnes["termine"] == ("Done", "Done")


def test_les_participants_d_un_point_se_disent_dans_la_langue(session):  # noqa: F811
    cs = _compte(session, role=RoleUtilisateur.conseil_syndical)
    fr = points_conseil.participants(_requete("fr"), session, cs)
    en = points_conseil.participants(_requete("en"), session, cs)
    paires = (
        [(a.libelle, b.libelle) for a, b in zip(fr.moyens, en.moyens)]
        + [(a.libelle, b.libelle) for a, b in zip(fr.etats_validation, en.etats_validation)]
        + [(a.libelle, b.libelle) for a, b in zip(fr.categories_seance, en.categories_seance)]
    )
    assert len(paires) >= 6
    assert IDENTIQUES <= {f for f, _ in paires} | set(_libelles(referentiels_pour(cs))), (
        "un mot déclaré identique ne sert plus : le retirer d'IDENTIQUES"
    )
    restes = sorted({f for f, e in paires if f == e} - IDENTIQUES)
    assert not restes, f"libellés servis en français à un compte anglais : {restes}"
    assert [m.cle for m in en.moyens] == [m.cle for m in fr.moyens]
    assert [m.libelle for m in en.moyens][0] == "In person"


def test_la_phrase_d_un_suivi_qui_n_a_pas_pris_se_dit_entiere():
    """Deux phrases entières : l'anglais ne recolle pas un début et une fin."""
    for gabarit in (
        "L'affaire est restée « {etat} » : une Suite plus récente a changé son état depuis.",
        "L'affaire est restée « {etat} » : son état a été corrigé depuis, hors de l'Historique.",
    ):
        en = formuler(gabarit, "en", "messages", etat="With the managing agent")
        assert en.startswith("The case stayed “With the managing agent”"), en
        assert formuler(gabarit, "fr", "messages", etat="Chez le syndic") == gabarit.format(
            etat="Chez le syndic"
        )

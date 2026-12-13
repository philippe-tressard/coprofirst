"""Une valeur traduisible du contexte d'un courriel se calcule dans la langue servie (#3322).

Un appelant compose le contexte avant que la langue soit connue. Un libellé du code
(`libelle_type_acces(…)`, `etage_label(…)`) posé tel quel y reste en français, et le
courriel anglais le montre dans un texte mêlé. Il s'y place par
`selon_langue(fonction, *args)` (`utils/email/langue_envoi`), calculé au rendu.

Ce fichier lit, dans `app/`, chaque contexte de courriel — le `context=` d'un envoi, un
dict nommé `ctx…`/`contexte…`, le dict rendu par une fonction `…contexte…` — et y refuse
un appel à une fonction de libellé (`libelle…`, `…label…`) hors `selon_langue`. Le reste
est déclaré : `NEUTRES`, la même valeur dans toutes les langues ; `DETTE`, sous un plafond
qui ne fait que baisser (`standards/05` §2). Une entrée qui ne sert plus fait échouer.
"""

from __future__ import annotations

import ast
import re

from tests.aides_sources import modules_app

_LIBELLE = re.compile(r"libelle|label")
_NOM_CONTEXTE = re.compile(r"(ctx|context|contexte)")
_ENVOIS = frozenset({"send_email", "send_email_group"})

#: Des libellés qui se disent pareil dans toutes les langues.
NEUTRES: dict[str, str] = {
    "format_libelle": "« A4 », « A3 » : le format d'une affiche",
}

#: La dette du chantier (#3291), `module:fonction`.
DETTE: dict[str, str] = {
    "routers/annonces_hall_courriels.py:perimetre_label_liste": "nom de lieu, sans `langue`",
    "routers/tickets/courriels.py:perimetre_label_json": "nom de lieu, sans `langue`",
    "routers/tickets/relance.py:perimetre_label_json": "nom de lieu, sans `langue`",
}
PLAFOND_DETTE = 3


def _nom(fonction: ast.expr) -> str | None:
    return getattr(fonction, "id", getattr(fonction, "attr", None))


def _contextes(arbre: ast.AST):
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Call):
            appeles = {_nom(noeud.func), *(_nom(a) for a in noeud.args[:1])}
            if _ENVOIS & appeles:
                yield from (m.value for m in noeud.keywords if m.arg in ("context", "contexte"))
        if isinstance(noeud, (ast.Assign, ast.AnnAssign)) and isinstance(noeud.value, ast.Dict):
            cibles = noeud.targets if isinstance(noeud, ast.Assign) else [noeud.target]
            if any(isinstance(c, ast.Name) and _NOM_CONTEXTE.match(c.id) for c in cibles):
                yield noeud.value
        #  Une valeur ajoutée après coup : `ctx_vigik["motif"] = …`.
        if isinstance(noeud, ast.Assign) and any(
            isinstance(c, ast.Subscript)
            and isinstance(c.value, ast.Name)
            and _NOM_CONTEXTE.match(c.value.id)
            for c in noeud.targets
        ):
            yield noeud.value
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)) and _NOM_CONTEXTE.search(
            noeud.name
        ):
            for retour in ast.walk(noeud):
                if isinstance(retour, ast.Return) and isinstance(retour.value, ast.Dict):
                    yield retour.value


def libelles_poses(arbre: ast.AST) -> set[str]:
    """Les fonctions de libellé appelées dans un contexte de courriel, hors `selon_langue`."""
    trouves: set[str] = set()
    for contexte in _contextes(arbre):
        pile = [contexte]
        while pile:
            noeud = pile.pop()
            if isinstance(noeud, ast.Call):
                fonction = _nom(noeud.func)
                if fonction == "selon_langue":
                    continue
                if fonction and _LIBELLE.search(fonction):
                    trouves.add(fonction)
            pile.extend(ast.iter_child_nodes(noeud))
    return trouves


def test_le_detecteur_voit_un_libelle_pose_et_laisse_selon_langue():
    fautif = ast.parse(
        "send_email(code='x', context={'type': libelle_type_acces(t)})\n"
        "ctx_vigik = {'etage': {'saisi': etage_label(s)}}\n"
        "ctx_vigik['lot'] = libelle_lot(n)\n"
        "def contexte_annonce(a):\n    return {'f': selon_langue(libelle_type_acces, t)}\n"
    )
    assert libelles_poses(fautif) == {"libelle_type_acces", "etage_label", "libelle_lot"}


def test_chaque_libelle_d_un_contexte_de_courriel_suit_la_langue():
    trouves = {
        f"{module.rel}:{fonction}"
        for module in modules_app()
        for fonction in libelles_poses(module.arbre)
        if fonction not in NEUTRES
    }
    assert len(trouves) >= len(DETTE), "cas zéro : l'extraction ne voit plus rien"
    nouveaux = sorted(trouves - set(DETTE))
    assert not nouveaux, (
        "Libellé posé en français dans un contexte de courriel — le placer par "
        "`selon_langue(fonction, *args)`, la fonction prenant `langue` :\n  "
        + "\n  ".join(nouveaux)
    )
    assert not set(DETTE) - trouves, f"DETTE ne sert plus : {sorted(set(DETTE) - trouves)}"
    assert len(DETTE) <= PLAFOND_DETTE, "le plafond ne monte pas"
    assert len(DETTE) == PLAFOND_DETTE, f"plafond à baisser à {len(DETTE)}"


def test_les_neutres_servent_encore():
    poses = set().union(*(libelles_poses(m.arbre) for m in modules_app()))
    assert set(NEUTRES) <= poses, f"NEUTRES ne sert plus : {sorted(set(NEUTRES) - poses)}"


def test_les_libelles_places_se_rendent_dans_la_langue_servie():
    from app.utils.categories_ticket import libelle_priorite
    from app.utils.email.langue_envoi import resoudre, selon_langue
    from app.utils.etages import etage_label
    from app.utils.types_acces import libelle_type_acces

    contexte = {
        "type": selon_langue(libelle_type_acces, "telecommande"),
        "etage": {"saisi": selon_langue(etage_label, 0)},
        "priorite": selon_langue(libelle_priorite, "haute"),
    }
    francais = resoudre(contexte, "fr")
    assert francais == {
        "type": libelle_type_acces("telecommande"),
        "etage": {"saisi": etage_label(0)},
        "priorite": libelle_priorite("haute"),
    }
    assert francais["type"] == "Télécommande"
    anglais = resoudre(contexte, "en")
    assert anglais["type"] == "Remote control"
    assert anglais["etage"]["saisi"] == etage_label(0, langue="en") != francais["etage"]["saisi"]
    assert anglais["priorite"] != francais["priorite"]

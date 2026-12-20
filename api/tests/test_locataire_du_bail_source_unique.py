"""Le locataire d'un bail ne s'écrit que par `utils/locataire_du_bail` (#3778).

L'inscription fait foi : le compte rattaché à un bail EFFACE les coordonnées que le
conseil ou le bailleur y avaient saisies. Quatre chemins posaient `locataire_id` à la
main — chacun aurait effacé, ou oublié d'effacer, à sa façon. Ce test lit `app/` sur
l'AST et refuse toute affectation de `.locataire_id`, et tout `setattr(…,
"locataire_id", …)`, hors de la porte — sauf `DETACHEMENTS`, qui ne font que vider le
champ d'un compte supprimé.
"""

from __future__ import annotations

import ast

from tests.aides_sources import modules_app

PORTE = "utils/locataire_du_bail.py"

#: Ceux qui VIDENT le champ, avec leur raison.
DETACHEMENTS = {
    "utils/suppression_compte.py": "le compte supprimé n'est plus le locataire de personne",
}


def _ecritures(arbre: ast.AST) -> list[int]:
    lignes = []
    for noeud in ast.walk(arbre):
        cibles = []
        if isinstance(noeud, ast.Assign):
            cibles = noeud.targets
        elif isinstance(noeud, (ast.AugAssign, ast.AnnAssign)):
            cibles = [noeud.target]
        lignes += [
            c.lineno for c in cibles if isinstance(c, ast.Attribute) and c.attr == "locataire_id"
        ]
        if (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Name)
            and noeud.func.id == "setattr"
            and len(noeud.args) >= 2
            and isinstance(noeud.args[1], ast.Constant)
            and noeud.args[1].value == "locataire_id"
        ):
            lignes.append(noeud.lineno)
    return lignes


def ecritures_hors_porte() -> list[str]:
    fautes = []
    for module in modules_app():
        if module.rel == PORTE or module.rel in DETACHEMENTS:
            continue
        for ligne in _ecritures(module.arbre):
            fautes.append(f"{module.rel}:{ligne}")
    return fautes


def test_le_locataire_d_un_bail_ne_s_ecrit_que_par_la_porte():
    fautes = ecritures_hors_porte()
    assert not fautes, (
        "`locataire_id` écrit hors de `utils/locataire_du_bail` (`rattacher_compte`, "
        f"`detacher_compte`) : {fautes}"
    )


def test_le_controle_voit_une_affectation_et_un_setattr():
    """Autotest : le contrôle refuse bien les deux formes."""
    source = "bail.locataire_id = 3\nsetattr(bail, 'locataire_id', 4)\n"
    assert _ecritures(ast.parse(source)) == [1, 2]


def test_les_detachements_declares_ecrivent_encore():
    """Une exception qui ne sert plus se retire (elle masquerait une récidive)."""
    for relatif in DETACHEMENTS:
        (module,) = [m for m in modules_app() if m.rel == relatif]
        assert _ecritures(module.arbre), relatif

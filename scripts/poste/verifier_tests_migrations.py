"""Point 0i : un test rejoue-t-il une migration DÉJÀ LIVRÉE ? (#3983, #4064)

La règle, ses exceptions et sa décision vivent dans `api/tests/test_migrations_livrees_sans_test.py`,
que la suite joue sur l'avant-dernière étiquette. Ici, la même en deux autres moments :

    python scripts/poste/verifier_tests_migrations.py --version-main 4.30.0
        au pré-check, sur la dernière étiquette : elle deviendra l'avant-dernière à la
        publication du train, et `main` rougirait alors ;
    python scripts/poste/verifier_tests_migrations.py --en-ligne origin/main
        au post-check, sur ce qui vient d'être mis en ligne : ce que le train suivant doit
        retirer. L'étiquette n'est pas encore posée à ce moment, `main` porte déjà tout.

Rend une ligne `OK|…`, `ECART|…`, `FAIL|…` ou `INCONNU|…`. Aucune écriture, aucun réseau.
"""

import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "api"))


def principal(option: str, valeur: str) -> str:
    try:
        from tests.aides_migrations import migrations_de, migrations_livrees
        from tests.test_migrations_livrees_sans_test import (
            juger,
            verdict_post_mep,
            verdict_precheck,
        )

        if option == "--en-ligne":
            return verdict_post_mep(juger(migrations_de(valeur))[0])
        etiquette, livrees = migrations_livrees(rang=0)
        return verdict_precheck(etiquette, valeur, juger(livrees)[0])
    except (
        ImportError,
        AssertionError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:  # une règle qui n'a pas tourné n'a rien prouvé
        raison = " ".join(str(exc).split()) or type(exc).__name__
        return "INCONNU|" + raison.removeprefix("INCONNU : ")


if __name__ == "__main__":
    print(principal(*(sys.argv[1:] + ["", ""])[:2]))

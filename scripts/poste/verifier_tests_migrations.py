"""Point 0i du pré-check : un test rejoue-t-il une migration DÉJÀ LIVRÉE ? (#3983)

La règle, ses exceptions et sa décision vivent dans `api/tests/test_migrations_livrees_sans_test.py`,
que la suite joue sur l'avant-dernière étiquette. Ici, la même au rang 0 : la dernière
étiquette deviendra l'avant-dernière à la publication du train, et `main` rougirait alors.

    python scripts/poste/verifier_tests_migrations.py --version-main 4.30.0

Rend une ligne `OK|…`, `FAIL|…` ou `INCONNU|…`. Aucune écriture, aucun réseau.
"""

import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "api"))


def principal(version_main: str) -> str:
    try:
        from tests.test_migrations_livrees_sans_test import juger, verdict_precheck

        etiquette, refuses, _ = juger(rang=0)
    except (
        ImportError,
        AssertionError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:  # une règle qui n'a pas tourné n'a rien prouvé
        raison = " ".join(str(exc).split()) or type(exc).__name__
        return "INCONNU|" + raison.removeprefix("INCONNU : ")
    return verdict_precheck(etiquette, version_main, refuses)


if __name__ == "__main__":
    args = sys.argv[1:]
    print(
        principal(
            args[args.index("--version-main") + 1] if "--version-main" in args else ""
        )
    )

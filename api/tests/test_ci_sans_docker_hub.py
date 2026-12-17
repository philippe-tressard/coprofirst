# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
"""La CI ne tire aucune image anonymement de Docker Hub (#3649).

POURQUOI (16/12/2026) — Docker Hub a refusé les téléchargements anonymes des runners
de GitHub (`toomanyrequests: too many failed login attempts`) : `postgres:17.12`,
service des deux suites pytest, et `moby/buildkit`, que `docker/setup-buildx-action`
tire, ont mis huit checks au rouge sur la PR `dev → main` #3648 et arrêté toute MEP.
Aucun workflow ne s'authentifie auprès de Docker Hub ; un `docker login` demanderait
un secret, décision de l'exploitant. La CI passe donc par un miroir public,
`aides_compose.MIROIR_DOCKER_HUB`, aux mêmes empreintes.

CE QUE CE TEST TIENT, sur chaque workflow :

- une image de service ou de conteneur nomme un registre, et ce n'est pas Docker Hub ;
- buildx ne s'installe que par l'action locale `buildx-miroir`, qui tire buildkit du
  miroir ET y redirige les `FROM` des Dockerfile ;
- ce qui fait tirer le DÉMON — un `docker build` classique, `docker compose`, et les
  scripts déclarés dans `TIRENT_PAR_LE_DEMON` — vient, dans son job, après
  l'action locale `miroir-demon`, qui donne le miroir au démon (`registry-mirrors`)
  après avoir retiré les identifiants Docker Hub du runner — le démon les présentait
  au miroir, qui répondait `unauthorized` (#3652) —, puis prouve le chemin en tirant
  les images de base des fichiers qu'elle nomme (`with: fichiers`). Un `docker compose
  pull`, qui interroge le registre de chaque image même présente, passe alors par le
  miroir. Elle redémarre le démon : jamais dans un job qui a des `services:` ;
- un `docker pull` écrit en clair ne vise pas Docker Hub ;
- un `docker run` écrit en clair lance une image construite dans le job (`tags:` de
  `build-push-action`), posée par `miroir-demon`, ou d'un autre registre — jamais une
  image nue de Docker Hub tant que `miroir-demon` n'est pas passé (le cas de
  `caddy:2.11`, #3651).

La décision est une fonction pure (`ecarts`), éprouvée sur un workflow fautif avant
d'être jouée sur le dépôt.
"""

from __future__ import annotations

import re

from tests.aides_compose import MIROIR_DOCKER_HUB, RACINE, lire_yaml, registre, sans_miroir

WORKFLOWS = RACINE / ".github" / "workflows"
ACTION_BUILDX = RACINE / ".github" / "actions" / "buildx-miroir" / "action.yml"
APPEL_BUILDX = "./.github/actions/buildx-miroir"
ACTION_DEMON = RACINE / ".github" / "actions" / "miroir-demon" / "action.yml"
APPEL_DEMON = "./.github/actions/miroir-demon"
TIRAGE = "scripts/ci/miroir-docker-hub.sh"

#: Les scripts qui font tirer le démon sans qu'un `docker …` se lise dans le pas, et
#: ce qu'ils tirent. Leur `--selftest`, lui, ne touche pas à Docker.
TIRENT_PAR_LE_DEMON = {
    "scripts/ci/caddy_variantes.py": "`docker run` de l'image de Dockerfile.caddy",
    "scripts/ci/essai-mise-a-jour.sh": "`docker compose pull|up`, PostgreSQL compris",
}

_TIRE_PAR_LE_DEMON = re.compile(
    r"(?<![\w-])docker\s+(?:build|compose)\b|(?:"
    + "|".join(re.escape(s) for s in TIRENT_PAR_LE_DEMON)
    + r")(?!\s+--selftest)"
)
#: `--platform` prend une valeur, séparée ou non ; les autres options de `pull` n'en
#: prennent pas. Une image entre guillemets se lit aussi ; une variable (`$IMAGE`), non.
_DOCKER_PULL = re.compile(
    r"(?<![\w-])docker\s+pull\s+(?:--platform(?:=|\s+)\S+\s+|--?[\w-]+\s+)*[\"']?([^\s$`'\"]+)"
)


_DOCKER_RUN = re.compile(r"(?<![\w-])docker\s+(?:container\s+)?run\s+([^\n]*)")

#: Les options de `docker run` dont la valeur suit, séparée par une espace.
_RUN_A_VALEUR = {
    "-e", "--env", "--env-file", "-v", "--volume", "--mount", "--network", "--net",
    "-u", "--user", "-w", "--workdir", "--name", "--entrypoint", "--platform",
    "-p", "--publish", "--add-host", "-l", "--label", "-m", "--memory", "--tmpfs",
}  # fmt: skip


def _image_lancee(arguments: str) -> str | None:
    """L'image d'un `docker run`, lue après ses options ; `None` si elle est calculée."""
    jetons = arguments.split()
    i = 0
    while i < len(jetons):
        jeton = jetons[i]
        if not jeton.startswith("-"):
            image = jeton.strip("\"'")
            return None if "$" in image else image
        i += 2 if jeton in _RUN_A_VALEUR else 1
    return None


def _construites(job: dict) -> set[str]:
    """Les étiquettes que `build-push-action` pose dans le job (`load: true`)."""
    tags = set()
    for pas in job.get("steps") or []:
        if pas.get("uses", "").startswith("docker/build-push-action@"):
            tags |= set(re.split(r"[,\s]+", str((pas.get("with") or {}).get("tags", ""))))
    return tags - {""}


def _images_du_job(job: dict) -> list[str]:
    images = []
    for service in (job.get("services") or {}).values():
        if isinstance(service, dict) and service.get("image"):
            images.append(service["image"])
    conteneur = job.get("container")
    if isinstance(conteneur, str):
        images.append(conteneur)
    elif isinstance(conteneur, dict) and conteneur.get("image"):
        images.append(conteneur["image"])
    return images


def ecarts(nom: str, flux: dict) -> list[str]:
    """Les tirages anonymes de Docker Hub d'un workflow lu par `lire_yaml`. PURE."""
    trouves = []
    for nom_job, job in (flux.get("jobs") or {}).items():
        lieu = f"{nom}:{nom_job}"
        for image in _images_du_job(job):
            if "${{" not in image and registre(image) is None:
                trouves.append(f"{lieu} — image `{image}` tirée de Docker Hub")
        tirage_pose = False
        construites = _construites(job)
        for pas in job.get("steps") or []:
            uses = pas.get("uses", "")
            if uses.startswith("docker/setup-buildx-action@"):
                trouves.append(f"{lieu} — buildx installé sans `{APPEL_BUILDX}`")
            run = pas.get("run", "")
            if uses == APPEL_DEMON:
                tirage_pose = True
                if job.get("services"):
                    trouves.append(f"{lieu} — `{APPEL_DEMON}` redémarre le démon de ses services")
                if not (pas.get("with") or {}).get("fichiers"):
                    trouves.append(
                        f"{lieu} — `{APPEL_DEMON}` sans `fichiers` : rien ne prouve le chemin"
                    )
            tire = _TIRE_PAR_LE_DEMON.search(run)
            if tire and not tirage_pose:
                trouves.append(f"{lieu} — `{tire[0]}` sans `{APPEL_DEMON}` avant lui")
            for arguments in _DOCKER_RUN.findall(run.replace("\\\n", " ")):
                image = _image_lancee(arguments)
                if (
                    image
                    and registre(image) is None
                    and image not in construites
                    and not tirage_pose
                ):
                    trouves.append(f"{lieu} — `docker run {image}` tire de Docker Hub")
            for image in _DOCKER_PULL.findall(run):
                if registre(image) is None:
                    trouves.append(f"{lieu} — `docker pull {image}` vise Docker Hub")
    return trouves


def test_la_decision_refuse_chaque_tirage_anonyme():
    fautif = {
        "jobs": {
            "pytest": {
                "services": {"postgres": {"image": "postgres:17.12"}},
                "container": "node:26-alpine",
                "steps": [
                    {"uses": "docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069"},
                    {"run": "docker build -f front/Dockerfile front"},
                    {"run": "docker pull --quiet moby/buildkit:buildx-stable-1"},
                    {"run": "python3 scripts/ci/caddy_variantes.py"},
                    {"run": "docker compose pull --quiet"},
                    {"run": 'docker pull --platform linux/arm64 "caddy:2.11"'},
                    {
                        "run": "docker run --rm -v /x:/etc/caddy:ro -e A= \\\n  caddy:2.11 caddy adapt"
                    },
                ],
            },
            "outil": {"container": {"image": "alpine:3.24"}},
            "base": {"steps": [{"uses": APPEL_DEMON}]},
            "avec-base": {
                "services": {"postgres": {"image": f"{MIROIR_DOCKER_HUB}/library/postgres:17.12"}},
                "steps": [{"uses": APPEL_DEMON, "with": {"fichiers": "docker-compose.yml"}}],
            },
        }
    }
    assert ecarts("a.yml", fautif) == [
        "a.yml:pytest — image `postgres:17.12` tirée de Docker Hub",
        "a.yml:pytest — image `node:26-alpine` tirée de Docker Hub",
        f"a.yml:pytest — buildx installé sans `{APPEL_BUILDX}`",
        f"a.yml:pytest — `docker build` sans `{APPEL_DEMON}` avant lui",
        "a.yml:pytest — `docker pull moby/buildkit:buildx-stable-1` vise Docker Hub",
        f"a.yml:pytest — `scripts/ci/caddy_variantes.py` sans `{APPEL_DEMON}` avant lui",
        f"a.yml:pytest — `docker compose` sans `{APPEL_DEMON}` avant lui",
        "a.yml:pytest — `docker pull caddy:2.11` vise Docker Hub",
        "a.yml:pytest — `docker run caddy:2.11` tire de Docker Hub",
        "a.yml:outil — image `alpine:3.24` tirée de Docker Hub",
        f"a.yml:base — `{APPEL_DEMON}` sans `fichiers` : rien ne prouve le chemin",
        f"a.yml:avec-base — `{APPEL_DEMON}` redémarre le démon de ses services",
    ]


def test_la_decision_permet_le_miroir_et_les_autres_registres():
    sain = {
        "jobs": {
            "pytest": {
                "services": {"postgres": {"image": f"{MIROIR_DOCKER_HUB}/library/postgres:17.12"}},
                "container": {"image": "ghcr.io/x/y:1"},
                "steps": [
                    {"uses": APPEL_BUILDX},
                    {"run": 'docker pull "$IMAGE:sha-$COMMIT"'},
                    {"run": "docker pull --platform linux/arm64 ghcr.io/x/y:1"},
                    {"run": "docker pull -q --platform=linux/amd64 ghcr.io/x/y:1"},
                    {
                        "uses": "docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc",
                        "with": {"tags": "coprofirst-api:pr", "load": True},
                    },
                    {"run": "docker run --rm --network none coprofirst-api:pr sh -c 'true'"},
                    {"run": 'docker run --rm "$IMAGE" true'},
                    {"run": "docker run --rm --platform linux/arm64 ghcr.io/x/y:1 true"},
                    {"run": "docker buildx imagetools inspect ghcr.io/x/y:1"},
                    {"run": "python scripts/ci/caddy_variantes.py --selftest"},
                    {"run": "bash scripts/ci/essai-mise-a-jour.sh --selftest"},
                ],
            },
            "contexte": {
                "steps": [
                    {"uses": APPEL_DEMON, "with": {"fichiers": "front/Dockerfile"}},
                    {"run": "docker build -f front/Dockerfile front"},
                    {"run": "python3 scripts/ci/caddy_variantes.py"},
                    {"run": 'bash scripts/ci/essai-mise-a-jour.sh "$DE" "$VERS"'},
                ],
            },
        }
    }
    assert ecarts("a.yml", sain) == []


def test_un_nom_de_docker_hub_ecrit_en_toutes_lettres_reste_docker_hub():
    assert registre("docker.io/library/postgres:17.12") is None
    assert registre("registry-1.docker.io/moby/buildkit") is None
    assert registre("localhost:5000/x") == "localhost:5000"
    assert sans_miroir(f"{MIROIR_DOCKER_HUB}/library/postgres:17.12") == "postgres:17.12"
    assert sans_miroir(f"{MIROIR_DOCKER_HUB}/moby/buildkit:1") == "moby/buildkit:1"


def test_aucun_workflow_ne_tire_de_docker_hub():
    flux = sorted(WORKFLOWS.glob("*.yml"))
    assert len(flux) >= 8, "relevé des workflows vide : contrôle impossible"
    trouves = [e for f in flux for e in ecarts(f.name, lire_yaml(f))]
    assert not trouves, (
        "tirage anonyme de Docker Hub en CI — refusé aux runners de GitHub (#3649) :\n  "
        + "\n  ".join(trouves)
        + f"\n  → passer par {MIROIR_DOCKER_HUB} (même étiquette, même empreinte)"
    )


def test_l_action_buildx_tire_buildkit_et_les_from_du_miroir():
    pas = lire_yaml(ACTION_BUILDX)["runs"]["steps"]
    buildx = [p for p in pas if p.get("uses", "").startswith("docker/setup-buildx-action@")]
    assert len(buildx) == 2, "l'action `buildx-miroir` n'installe plus buildx, puis son repli"
    premier, repli = buildx
    #  buildkit par le repli des registres (#3652) : le quota de `mirror.gcr.io` a mis
    #  le run Images de la v3.154.9 au rouge. buildx retire l'image qu'on lui nomme, et
    #  échoue si ce tirage échoue (essayé) : on lui passe la référence du registre qui a
    #  répondu, puis, si son propre tirage échoue, Docker Hub.
    tirage = [
        p
        for p in pas
        if TIRAGE in p.get("run", "") and "--buildkit moby/buildkit:" in p.get("run", "")
    ]
    assert len(tirage) == 1 and tirage[0].get("id"), (
        "buildkit n'est plus tiré par le repli des registres (`--buildkit`, avec un `id`)"
    )
    assert (premier.get("with") or {}).get("driver-opts", "") == (
        f"image=${{{{ steps.{tirage[0]['id']}.outputs.ref }}}}"
    ), "buildx ne reçoit plus la référence du registre qui a répondu"
    assert premier.get("continue-on-error") is True and premier.get("id"), (
        "l'échec du premier buildx doit laisser la place à son repli"
    )
    assert repli.get("if", "").replace(" ", "") == f"steps.{premier['id']}.outcome=='failure'", (
        "le repli de buildx ne joue plus sur l'échec du premier"
    )
    assert (repli.get("with") or {}).get("driver-opts", "") == (
        "image=docker.io/moby/buildkit:buildx-stable-1"
    ), "le repli de buildx ne prend plus buildkit de Docker Hub"
    for p in buildx:
        config = (p.get("with") or {}).get("buildkitd-config-inline", "")
        assert '[registry."docker.io"]' in config and f'"{MIROIR_DOCKER_HUB}"' in config, (
            "les `FROM` des Dockerfile ne passent plus par le miroir"
        )


def test_une_extraction_partielle_emporte_le_script_de_l_action():
    """Un job qui n'extrait qu'une partie du dépôt (`publier`) et appelle `buildx-miroir`
    doit en extraire le script et sa bibliothèque : l'action les lance (#3652)."""
    manquants = []
    for flux in sorted(WORKFLOWS.glob("*.yml")):
        for nom, job in (lire_yaml(flux).get("jobs") or {}).items():
            pas = job.get("steps") or []
            if not any(
                p.get("uses", "").startswith("./.github/actions/buildx-miroir") for p in pas
            ):
                continue
            extraits = " ".join(
                str((p.get("with") or {}).get("sparse-checkout", ""))
                for p in pas
                if p.get("uses", "").startswith("actions/checkout@")
            )
            partielle = any(
                (p.get("with") or {}).get("sparse-checkout")
                for p in pas
                if p.get("uses", "").startswith("actions/checkout@")
            )
            if partielle:
                manquants += [
                    f"{flux.name} › {nom} : {f}"
                    for f in (TIRAGE, "scripts/lib/lib-images-base.sh")
                    if f not in extraits
                ]
    assert not manquants, "extraction partielle sans le script de l'action :\n" + "\n".join(
        manquants
    )


def test_le_demon_prend_le_meme_miroir():
    assert TIRAGE in lire_yaml(ACTION_DEMON)["runs"]["steps"][0]["run"], (
        "l'action `miroir-demon` ne lance plus le script qui pose le miroir"
    )
    assert f'MIROIR="{MIROIR_DOCKER_HUB}"' in (RACINE / TIRAGE).read_text(encoding="utf-8")


#: Les gestes du script, dans l'ordre où le démon en a besoin (#3652) : les
#: identifiants Docker Hub du runner retirés — le démon les présentait au miroir, qui
#: répondait `unauthorized` —, le miroir donné au démon, le démon redémarré, puis le
#: tirage réel de chaque image par son nom de Docker Hub, qui prouve le chemin.
GESTES_DU_DEMON = (
    "docker logout",
    'sudo tee "$DAEMON_JSON"',  # `avec_miroir`, éprouvée par le --selftest du script
    "systemctl restart docker",
    'tirer "$image"',  # le repli des registres et l'empreinte (`--selftest`)
)


def test_le_demon_tire_par_le_miroir_sans_les_identifiants_du_runner():
    code = "\n".join(
        ligne
        for ligne in (RACINE / TIRAGE).read_text(encoding="utf-8").splitlines()
        if not ligne.lstrip().startswith("#")
    )
    positions = [code.find(geste) for geste in GESTES_DU_DEMON]
    manquants = [g for g, p in zip(GESTES_DU_DEMON, positions, strict=True) if p < 0]
    assert not manquants, f"{TIRAGE} ne fait plus : {manquants} — `compose pull` irait à Docker Hub"
    assert positions == sorted(positions), (
        f"{TIRAGE} : les gestes du démon hors d'ordre, {list(GESTES_DU_DEMON)} attendu"
    )

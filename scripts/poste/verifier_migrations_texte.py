#!/usr/bin/env python3
"""Point 0h du pré-check : une migration de texte légal du lot a-t-elle prise sur le texte SERVI ? (#2571, piste 3)

## Pourquoi (10/11/2026)

La politique de confidentialité vit en base, et l'administration peut la reprendre :
une migration ne change un passage que s'il figure TEL QUEL (`utils/textes_livres`).
La 0329 posait la puce des notifications sur téléphone après celle de la réception
des courriels — que la référence avait renseignée : l'ancre n'a pas été trouvée, la
puce n'est pas partie, et l'intitulé disait « Cinq fonctions » devant quatre puces.
Les essais de CI jouent la migration sur le GABARIT : ils ne pouvaient pas le voir.
Le post-check l'a vu, après la mise en production. La 0327 était née du même défaut.

## Ce que fait ce contrôle

Il lit les textes légaux SERVIS (`GET /api/config/legal`, public), puis joue en
mémoire chaque migration AJOUTÉE par le lot qui nomme une clé légale, ses appels à
`textes_livres` remplacés par des doublures qui opèrent sur ces textes. Chaque
passage visé — gabarit et forme de l'éditeur réunis — doit avoir pris, ou être déjà
servi ; sinon : ÉCHEC, avec le passage. Et le texte obtenu doit rester bien formé : une
migration qui ajoute une balise mal fermée échoue aussi (#4362 : deux puces collées, dont
une seule habillée ; les totaux de `<p>` et de `</p>` restaient égaux). Aucune écriture, aucune base, rien que la
lecture d'une page publique.

## Ce qu'il ne mesure pas

Les migrations d'autres textes (FAQ, modèles de courriel) : ils ne sont pas servis
publiquement. Elles sont nommées dans le détail, hors de la portée du point.

    python scripts/poste/verifier_migrations_texte.py [--site URL] [--base origin/main]
    python scripts/poste/verifier_migrations_texte.py --selftest

Sortie : une ligne `VERDICT|détail` (OK, FAIL ou INCONNU), lue par `lib-precheck-lot.sh`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import types
import urllib.request
from collections import Counter
from html.parser import HTMLParser

RACINE = pathlib.Path(__file__).resolve().parents[2]
VERSIONS = "api/alembic/versions"

#: Les textes que la page publique `/api/config/legal` sert, donc mesurables ici.
CLES_SERVIES = ("politique_confidentialite", "mentions_legales")

#: Les gestes de `utils/textes_livres` qu'une migration de texte appelle.
GESTES = ("remplacer_passage", "inserer_apres", "lire_texte", "remplacer_si_intact")


def normaliser(texte: str) -> str:
    """Le gabarit et la forme de l'éditeur (`<li><p>…&nbsp;…</p></li>`) rapprochés."""
    return (
        texte.replace("&nbsp;", "\xa0")
        .replace("<li><p>", "<li>")
        .replace("</p></li>", "</li>")
    )


#: Les éléments sans fermeture (HTML), qu'on n'attend jamais refermés.
SANS_FERMETURE = frozenset({"br", "hr", "img", "input", "wbr"})


class _Balises(HTMLParser):
    """Les fermetures qui ne ferment pas ce qui est ouvert, et ce qui reste ouvert."""

    def __init__(self):
        super().__init__()
        self.ouvertes: list[str] = []
        self.fautes: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in SANS_FERMETURE:
            self.ouvertes.append(tag)

    def handle_endtag(self, tag):
        if self.ouvertes and self.ouvertes[-1] == tag:
            self.ouvertes.pop()
            return
        self.fautes.append(
            f"</{tag}> sur <{self.ouvertes[-1] if self.ouvertes else ''}>"
        )
        if tag in self.ouvertes:
            del self.ouvertes[len(self.ouvertes) - 1 - self.ouvertes[::-1].index(tag) :]


def fautes_html(texte: str) -> Counter:
    """Les balises mal fermées d'un texte, comptées par forme. (PURE)"""
    lecteur = _Balises()
    lecteur.feed(texte)
    lecteur.close()
    return Counter(lecteur.fautes + [f"<{b}> jamais fermé" for b in lecteur.ouvertes])


def malformations_ajoutees(avant: dict[str, str], apres: dict[str, str]) -> list[str]:
    """Ce que la migration ajoute de mal formé : une faute déjà servie n'est pas la sienne."""
    return [
        f"{cle} : HTML mal formé, {', '.join(sorted(neuves))}"
        for cle in apres
        if (neuves := fautes_html(apres[cle]) - fautes_html(avant.get(cle, "")))
    ]


class TextesEnMemoire:
    """Les doublures des gestes de `textes_livres`, sur les textes servis, journalisées."""

    def __init__(self, textes: dict[str, str]):
        self.textes = (
            textes  # partagés : la migration suivante lit ce que celle-ci laisse
        )
        self.journal: list[
            tuple[str, str, str, bool]
        ] = []  # (clé, avant, après, effet)

    @staticmethod
    def _cle(cle: dict) -> str:
        return cle.get("cle", "")

    def lire_texte(self, conn, table, cle, colonne):
        return self.textes.get(self._cle(cle)) if table == "config_site" else None

    def remplacer_passage(self, conn, table, cle, colonne, avant, apres):
        nom = self._cle(cle)
        actuel = self.textes.get(nom) if table == "config_site" else None
        effet = bool(actuel) and avant in actuel
        if effet:
            self.textes[nom] = actuel.replace(avant, apres)
        #  Seules les clés SERVIES se jugent : une autre clé de `config_site` (un prompt,
        #  un réglage de page) n'est pas lue par la page publique (#3643).
        if table == "config_site" and nom in CLES_SERVIES:
            self.journal.append((nom, avant, apres, effet))
        return int(effet)

    def inserer_apres(self, conn, table, cle, colonne, ancre, ajout):
        actuel = self.lire_texte(conn, table, cle, colonne)
        if actuel and ancre + ajout in actuel:
            self.journal.append((self._cle(cle), ancre, ancre + ajout, True))
            return 0
        return self.remplacer_passage(conn, table, cle, colonne, ancre, ancre + ajout)

    def remplacer_si_intact(self, conn, table, avant, apres):
        return 0  # une ligne entière (FAQ, modèles) : hors des textes servis ici


def passages_sans_prise(journal, textes_finaux: dict[str, str]) -> list[str]:
    """Les passages visés qui n'ont ni pris ni ne sont déjà servis — gabarit et éditeur
    réunis : une seule de leurs deux formes doit prendre."""
    groupes: dict[tuple[str, str, str], bool] = {}
    for cle, avant, apres, effet in journal:
        nouveau = apres.replace(avant, "", 1) if avant in apres else apres
        g = (cle, normaliser(avant), normaliser(nouveau))
        deja = normaliser(nouveau) in normaliser(textes_finaux.get(cle, ""))
        groupes[g] = groupes.get(g, False) or effet or deja
    return [
        f"{cle} : « {nouveau[:70]}… »"
        for (cle, _, nouveau), pris in groupes.items()
        if not pris
    ]


def jouer(
    module: types.ModuleType, textes: dict[str, str]
) -> tuple[list[str], str | None]:
    """Joue `upgrade()` du module sur `textes`, qu'il modifie comme la base le serait :
    (passages sans prise et HTML mal formé, erreur)."""
    d_avant = dict(textes)
    doublures = TextesEnMemoire(textes)
    for geste in GESTES:
        if hasattr(module, geste):
            setattr(module, geste, getattr(doublures, geste))
    module.op = types.SimpleNamespace(get_bind=lambda: None)
    #  Une aide composée (`remplacer_passages`) appelle les gestes par SON module : les
    #  mêmes doublures y prennent leur place le temps de la jouer (#4226).
    livres = sys.modules.get("app.utils.textes_livres")
    vrais = {g: getattr(livres, g) for g in GESTES} if livres else {}
    for geste in vrais:
        setattr(livres, geste, getattr(doublures, geste))
    try:
        module.upgrade()
    except Exception as exc:  # une migration qui fait autre chose que du texte
        return [], f"{type(exc).__name__} : {exc}"
    finally:
        for geste, vrai in vrais.items():
            setattr(livres, geste, vrai)
    manques = passages_sans_prise(doublures.journal, doublures.textes)
    return manques + malformations_ajoutees(d_avant, doublures.textes), None


def migrations_du_lot(base: str) -> list[pathlib.Path]:
    sortie = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=A", base, "--", VERSIONS],
        capture_output=True,
        text=True,
        cwd=RACINE,
        check=True,
    ).stdout
    return [RACINE / nom for nom in sorted(sortie.split()) if nom.endswith(".py")]


def nomme_un_texte_servi(chemin: pathlib.Path) -> bool:
    source = chemin.read_text(encoding="utf-8")
    return any(cle in source for cle in CLES_SERVIES)


def charger(chemin: pathlib.Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(f"migration_{chemin.stem}", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def textes_servis(site: str) -> dict[str, str] | None:
    try:
        #  Un agent nommé : celui de Python par défaut est refusé (403) par le réseau
        #  qui achemine le site. Générique, sans aucune donnée personnelle.
        requete = urllib.request.Request(
            f"{site}/api/config/legal",
            headers={"User-Agent": "coprofirst-precheck/1.0"},
        )
        with urllib.request.urlopen(requete, timeout=15) as r:
            corps = json.loads(r.read().decode("utf-8"))
    except Exception:
        return None
    if not isinstance(corps, dict) or not corps.get("politique_confidentialite"):
        return None  # cas zéro : une réponse qui n'est pas la page n'a rien mesuré
    return {cle: corps.get(cle) or "" for cle in CLES_SERVIES}


def verdict(candidates, textes, resultats, hors_portee) -> str:
    """La ligne `VERDICT|détail`. (PURE)
    candidates : noms des migrations de texte légal du lot · textes : servis ou None ·
    resultats : {nom: (écarts, erreur)} · hors_portee : noms non mesurables."""
    hors = (
        f" ; hors portée (texte non servi) : {', '.join(hors_portee)}"
        if hors_portee
        else ""
    )
    if not candidates:
        return f"OK|aucune migration de texte légal dans le lot{hors}"
    if textes is None:
        return f"INCONNU|textes servis illisibles — {len(candidates)} migration(s) non jouée(s){hors}"
    erreurs = [f"{n} ({e})" for n, (_, e) in resultats.items() if e]
    if erreurs:
        return f"INCONNU|non jouée(s) en mémoire : {'; '.join(erreurs)}{hors}"
    manques = [f"{n} → {p}" for n, (ps, _) in resultats.items() for p in ps]
    if manques:
        return f"FAIL|sans prise sur le texte servi, ou HTML mal formé : {' | '.join(manques)}{hors}"
    return f"OK|{len(candidates)} migration(s) de texte légal : chaque passage prend ou est déjà servi, HTML bien formé{hors}"


def principal(site: str, base: str) -> str:
    sys.path.insert(0, str(RACINE / "api"))
    #  L'import de `app` exige une configuration : des valeurs d'emprunt, propres à ce
    #  processus, qui n'ouvrent rien — aucune base n'est jamais jointe ici. Le `.env`
    #  du poste n'est pas lu (`FICHIER_ENV`), comme dans les tests.
    os.environ.setdefault(
        "DATABASE_URL", "postgresql+psycopg://verification@localhost/sans_base"
    )
    os.environ.setdefault("SECRET_KEY", "verification-hors-base-" + "x" * 24)
    os.environ.setdefault("FICHIER_ENV", os.devnull)
    #  Les textes lus sont ceux de la référence : une migration qui n'agit que chez elle
    #  (0447) se tairait sous un autre rôle, et le point rendrait OK sans l'avoir jouée.
    os.environ["ROLE_INSTALLATION"] = "reference"
    chemins = migrations_du_lot(base)
    candidates = [c for c in chemins if nomme_un_texte_servi(c)]
    hors_portee = [
        c.stem
        for c in chemins
        if c not in candidates and "textes_livres" in c.read_text(encoding="utf-8")
    ]
    textes = textes_servis(site) if candidates else None
    resultats = {}
    if textes is not None:
        for c in candidates:
            try:
                resultats[c.stem] = jouer(charger(c), textes)
            except Exception as exc:  # import impossible
                resultats[c.stem] = ([], f"chargement : {type(exc).__name__}")
    return verdict([c.stem for c in candidates], textes, resultats, hors_portee)


# ── Autotest : la décision et la doublure, sans réseau ni base ────────────────
def _migration(corps) -> types.ModuleType:
    """Une migration d'essai : `corps(m)` appelle les gestes du module comme une vraie."""
    m = types.ModuleType("migration_essai")
    for geste in GESTES:
        setattr(m, geste, None)
    m.upgrade = lambda: corps(m)
    return m


def autotest() -> int:
    echecs = 0

    def attendu(cond, libelle):
        nonlocal echecs
        print(("PASS  " if cond else "FAIL  ") + libelle)
        echecs += 0 if cond else 1

    cle = {"cle": "politique_confidentialite"}
    gabarit = "<li>Réception\xa0: à renseigner.</li>"
    renseignee = "<li><p>Réception&nbsp;: OVH SAS.</p></li>"
    puce = "<li>Notifications sur téléphone.</li>"
    servi_renseigne = {
        "politique_confidentialite": "<ul>" + renseignee + "</ul>",
        "mentions_legales": "",
    }

    def inserer_deux_formes(m):  # le motif de la 0329
        m.inserer_apres(None, "config_site", cle, "valeur", gabarit, puce)
        m.inserer_apres(
            None,
            "config_site",
            cle,
            "valeur",
            normaliser_inverse(gabarit),
            normaliser_inverse(puce),
        )

    def normaliser_inverse(p):
        return "<li><p>" + p[4:-5].replace("\xa0", "&nbsp;") + "</p></li>"

    # 1. Le cas du 10/11/2026 : l'ancre est reformulée, la puce absente → sans prise.
    ps, err = jouer(_migration(inserer_deux_formes), servi_renseigne)
    attendu(
        err is None and len(ps) == 1 and "Notifications" in ps[0],
        "0329 : ancre renseignée, puce absente → sans prise",
    )
    # 2. La même migration sur le gabarit intact : une des deux formes prend → rien.
    ps, _ = jouer(
        _migration(inserer_deux_formes),
        {"politique_confidentialite": "<ul>" + gabarit + "</ul>"},
    )
    attendu(
        ps == [],
        "gabarit intact : la forme du gabarit prend, celle de l'éditeur non → rien à dire",
    )
    # 3. Le passage est déjà servi (posé par une autre voie) → rien.
    deja = {
        "politique_confidentialite": "<ul>"
        + renseignee
        + "<li><p>Notifications sur téléphone.</p></li></ul>"
    }
    ps, _ = jouer(_migration(inserer_deux_formes), deja)
    attendu(ps == [], "puce déjà servie, sous la forme de l'éditeur → rien à dire")
    # 4. Un remplacement qui prend.
    remplace = _migration(
        lambda m: m.remplacer_passage(
            None, "config_site", cle, "valeur", "Quatre", "Cinq"
        )
    )
    ps, _ = jouer(remplace, {"politique_confidentialite": "Quatre fonctions"})
    attendu(ps == [], "remplacement qui prend → rien")
    # 4 bis. Une clé de `config_site` que la page ne sert pas (un prompt, un réglage de
    #        page) n'est pas mesurable ici : hors portée, jamais « sans prise » (#3643).
    non_servie = _migration(
        lambda m: m.remplacer_passage(
            None,
            "config_site",
            {"cle": "llm_x_prompt"},
            "valeur",
            "une affaire",
            "un dossier",
        )
    )
    ps, _ = jouer(non_servie, servi_renseigne)
    attendu(
        ps == [], "clé non servie (prompt, réglage de page) → hors portée, rien à dire"
    )
    # 4 ter. Deux migrations du lot, la seconde sur le passage que pose la première : elles se
    #        jouent à la suite, comme Alembic (#4072, la 0421 sur le texte de la 0419).
    suite = {"politique_confidentialite": "Quatre fonctions"}
    seconde = _migration(
        lambda m: m.remplacer_passage(None, "config_site", cle, "valeur", "Cinq", "Six")
    )
    sans_prise = [jouer(m, suite)[0] for m in (remplace, seconde)]
    attendu(
        sans_prise == [[], []], "la seconde prend sur le texte laissé par la première"
    )

    # 4 quater. Deux puces collées dont une seule est habillée (#4362) : autant de `<p>` que de
    #           `</p>`, et pourtant mal formé. La même faute, déjà servie, n'est pas la sienne.
    def poser(ajout):
        return _migration(
            lambda m: m.inserer_apres(
                None, "config_site", cle, "valeur", "Un.</p></li>", ajout
            )
        )

    base = "<ul><li><p>Un.</p></li></ul>"
    collees = "<li><p>Deux.</li><li>Trois.</p></li>"
    ps, _ = jouer(poser(collees), {"politique_confidentialite": base})
    attendu(
        len(ps) == 1 and "mal formé" in ps[0], "deux puces mal habillées → refusées"
    )
    ps, _ = jouer(
        poser("<li><p>Deux.</p></li><li><p>Trois.</p></li>"),
        {"politique_confidentialite": base},
    )
    attendu(ps == [], "deux puces habillées chacune → rien à dire")
    ps, _ = jouer(
        poser("<li><p>Quatre.</p></li>"),
        {"politique_confidentialite": base + f"<ul>{collees}</ul>"},
    )
    attendu(ps == [], "un défaut déjà servi n'est pas reproché à la migration")
    # 5. Une migration qui fait autre chose : erreur nommée, jamais un OK silencieux.
    autre = _migration(lambda m: m.op.add_column("t", "c"))
    _, err = jouer(autre, servi_renseigne)
    attendu(err is not None, "migration hors texte : erreur nommée")
    # 6. Les verdicts.
    attendu(
        verdict([], None, {}, []).startswith("OK|aucune"),
        "cas zéro : aucune migration de texte → OK, et il le dit",
    )
    attendu(
        verdict(["0329"], None, {}, []).startswith("INCONNU|"),
        "textes servis illisibles → INCONNU, jamais OK",
    )
    attendu(
        verdict(["0329"], {}, {"0329": (["x"], None)}, []).startswith("FAIL|"),
        "un passage sans prise → FAIL",
    )
    attendu(
        verdict(["0330"], {}, {"0330": ([], None)}, ["0331"]).startswith(
            "OK|1 migration"
        ),
        "tout prend → OK, hors portée nommé",
    )
    attendu(
        "0331" in verdict(["0330"], {}, {"0330": ([], None)}, ["0331"]),
        "le hors-portée est nommé dans le détail",
    )
    attendu(
        verdict(["0329"], {}, {"0329": ([], "AttributeError")}, []).startswith(
            "INCONNU|"
        ),
        "non jouée → INCONNU",
    )
    print("== TOUS OK ==" if echecs == 0 else "== ÉCHECS ==")
    return echecs


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(1 if autotest() else 0)
    args = sys.argv[1:]
    site = (
        args[args.index("--site") + 1] if "--site" in args else "https://5hostachy.fr"
    )
    base = args[args.index("--base") + 1] if "--base" in args else "origin/main"
    print(principal(site, base))

#!/usr/bin/env python3
"""Aucun secret n'entre dans le dépôt : il est PUBLIC, et l'historique garde tout (26/12/2026).

POURQUOI — GitHub refuse au push les clés dont le format est connu (Google, GitHub, AWS…).
Les secrets de CE projet n'en ont pas : `SECRET_KEY`, `WHATSAPP_API_KEY`, `POSTGRES_PASSWORD`
sont des chaînes au hasard, qu'un copier-coller depuis un `.env` publierait sans un mot.

DEUX LIEUX, une règle :
  - avant le commit (`.githooks/pre-commit`), sur ce que l'index publierait — le seul moment
    où l'erreur ne coûte rien ;
  - dans la CI (`api/tests/test_secrets_versionnes.py`), sur le dépôt entier. ⚠️ Là, il est
    TROP TARD : le secret est public, il se REMPLACE (`docs/remplacer-une-cle.md`) — le
    retirer du fichier ne suffit pas.

CE QU'IL CHERCHE
  - une clé reconnaissable à sa forme (clé privée PEM, fournisseur, jeton du tunnel, adresse
    de base avec son mot de passe), partout ;
  - une valeur donnée à l'un des secrets du projet (`noms_des_secrets`, lus dans
    `reglages_environnement.json` : une variable neuve y est, sans rien écrire ici) ;
  - hors des tests, une valeur au hasard donnée à un nom de secret (`…password`, `…token`,
    `…clé`). Les tests en inventent des dizaines : les deux premières règles y suffisent.

Ce qu'il ne voit pas : un mot de passe choisi par une personne (« Tilleuls12 »), sans la forme
d'un tirage.

La valeur n'est JAMAIS affichée : ni au terminal, ni dans le journal public de la CI.

Usage : secrets_versionnes.py            le dépôt entier
        secrets_versionnes.py --index    ce que le prochain commit publierait
Sortie : 0 rien · 1 un secret · 3 INCONNU (git muet, rien lu : jamais un vert, `standards/04`)
"""
import hashlib
import json
import math
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scans_fichiers import fichiers_versionnes  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parents[2]
_REGLAGES = 'api/app/utils/reglages_environnement.json'

#  Les secrets du `.env` que l'API ne lit pas : ceux de la base (`docker-compose.yml`).
SECRETS_DU_COMPOSE = ('POSTGRES_PASSWORD', 'PG_REPLICATION_PASSWORD')

#  Une clé reconnaissable à sa forme, où qu'elle soit.
FORMES = {
    #  Un en-tête seul est une forme d'exemple : la clé est dans ce qui le suit.
    'clé privée': r'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----(?:\\n|\s)*[A-Za-z0-9+/]{40,}',
    'clé AWS': r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b',
    'clé Google': r'\bAIza[0-9A-Za-z_-]{35}\b',
    'jeton GitHub': r'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})',
    'clé d\'un modèle': r'\bsk-(?:ant-|proj-)[A-Za-z0-9_-]{20,}',
    'jeton Slack': r'\bxox[abprs]-[A-Za-z0-9-]{20,}',
    'clé Stripe': r'\b[sr]k_live_[A-Za-z0-9]{20,}',
    'jeton signé ou du tunnel': r'\beyJ[A-Za-z0-9+/_=.-]{60,}',
}
FORMES = {nature: re.compile(motif) for nature, motif in FORMES.items()}
ADRESSE = re.compile(r'\b[a-z][a-z+]{2,}://[^/\s:@"\'<>${}]+:([^@\s"\'<>${}/]{6,})@')
_VALEUR = r'["\']?\s*[:=]\s*["\']?([A-Za-z0-9+/_\-.=!@#%&*]{8,})'
#  Entre guillemets, ou écrite comme dans un `.env` ou un YAML : ni une annotation
#  (`cle: Ed25519PrivateKey`), ni un appel (`jeton = present_ou_404(`), ni un chemin de fichier.
NOM_DE_SECRET = re.compile(
    r'(?i)\b[\w-]*(?:password|passwd|mot_de_passe|mdp|secret|api_?key|token|jeton|_key|cl[eé])[\w-]*'
    r'(?:["\']?\s*[:=]\s*["\']|=|(?P<yaml>:\s+))'
    r'(?P<valeur>[A-Za-z0-9+/_\-.=!@#%&*]{16,})(?![\w(])')
CHEMIN = re.compile(r'/(?:[\w.-]+/)+[\w.-]+')

#  Une valeur d'exemple se dit : ces mots n'apparaissent pas dans une valeur au hasard.
EXEMPLE = re.compile(r'(?i)placeholder|changez|exemple|example|mot-?de-?passe|password|essai|'
                     r'test|temoin|factice|fictif|jetable|votre|secret')
TESTS = re.compile(r'^api/tests/|^front/e2e/|(?:^|/)tests?/|\.(?:spec|test)\.[jt]s$')

#  Une valeur reconnue sans danger : (fichier, empreinte de la valeur) → sa raison. Une entrée
#  qui ne sert plus fait échouer le test ; l'empreinte se lit dans le refus.
ADMIS = {
    ('Caddyfile', '7140dbb1490f'): "le faux mot de passe d'une route leurre, servi exprès (#2365)",
}


def noms_des_secrets(racine=RACINE):
    """Les variables d'environnement qui portent un secret — la liste de la carte des réglages."""
    declares = json.loads((racine / _REGLAGES).read_text(encoding='utf-8'))['secrets']
    #  Déclarés comme les champs de `Settings`, en minuscules ; écrits en majuscules dans un `.env`.
    return sorted({nom.upper() for nom in declares} | set(SECRETS_DU_COMPOSE))


def au_hasard(valeur):
    """La valeur ressemble-t-elle à un tirage ? Un nom technique (`cle_du_jour`) n'a pas de
    chiffre, ou se répète."""
    entropie = -sum(valeur.count(c) / len(valeur) * math.log2(valeur.count(c) / len(valeur))
                    for c in set(valeur))
    return len(valeur) >= 12 and entropie >= 3.3 and bool(re.search(r'\d', valeur))


def secrets_du_texte(chemin, texte, noms):
    """[(ligne, nature, empreinte)] — jamais la valeur."""
    trouves = set()

    def noter(m, nature, valeur):
        empreinte = hashlib.sha256(valeur.encode()).hexdigest()[:12]
        trouves.add((texte.count('\n', 0, m.start()) + 1, nature, empreinte))

    for nature, motif in FORMES.items():
        for m in motif.finditer(texte):
            noter(m, nature, m[0])
    for m in ADRESSE.finditer(texte):
        if not EXEMPLE.search(m[1]) and au_hasard(m[1]):
            noter(m, 'adresse avec son mot de passe', m[1])
    du_projet = re.compile(r'\b(' + '|'.join(map(re.escape, noms)) + r')' + _VALEUR)
    for m in du_projet.finditer(texte):
        if not EXEMPLE.search(m[2]) and au_hasard(m[2]):
            noter(m, f'valeur de {m[1]}', m[2])
    if not TESTS.search(chemin):
        for m in NOM_DE_SECRET.finditer(texte):
            valeur = m['valeur']
            if m['yaml'] and not chemin.endswith(('.yml', '.yaml')):
                continue
            if not (EXEMPLE.search(valeur) or CHEMIN.fullmatch(valeur)) and au_hasard(valeur):
                noter(m, 'valeur au hasard donnée à un nom de secret', valeur)
    return sorted(trouves)


def _git(racine, *args, entree=None):
    return subprocess.run(['git', '-C', str(racine), *args], input=entree, capture_output=True,
                          check=True).stdout


def textes_de_l_index(racine):
    """(chemin, texte) de ce que le prochain commit publierait — le blob, pas le disque."""
    noms = _git(racine, 'diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z')
    for chemin in (c.decode('utf-8', 'surrogateescape') for c in noms.split(b'\0') if c):
        yield chemin, _git(racine, 'show', f':{chemin}')


def textes_du_depot(racine):
    for chemin in fichiers_versionnes([], str(racine)):
        fichier = racine / chemin
        if fichier.is_file():
            yield chemin, fichier.read_bytes()


def relever(textes, noms):
    """([(chemin, ligne, nature, empreinte)], nombre de textes lus). Un binaire ne se lit pas."""
    trouves, lus = [], 0
    for chemin, octets in textes:
        if b'\0' in octets[:8000] or chemin.endswith('package-lock.json'):
            continue
        lus += 1
        texte = octets.decode('utf-8', 'replace')
        trouves += [(chemin, *trouve) for trouve in secrets_du_texte(chemin, texte, noms)]
    return trouves, lus


def main(args):
    index = args == ['--index']
    if args and not index:
        print(__doc__.split('Usage')[1], file=sys.stderr)
        return 3
    try:
        racine = pathlib.Path(_git('.', 'rev-parse', '--show-toplevel').decode().strip())
        source = textes_de_l_index(racine) if index else textes_du_depot(racine)
        trouves, lus = relever(source, noms_des_secrets(racine))
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as panne:
        print(f"⚠ secrets NON cherchés (INCONNU) : {type(panne).__name__}", file=sys.stderr)
        return 3
    if not index and not lus:
        print("⚠ aucun fichier lu : INCONNU", file=sys.stderr)
        return 3
    fautes = [t for t in trouves if (t[0], t[3]) not in ADMIS]
    for chemin, ligne, nature, empreinte in sorted(fautes):
        print(f"✗ {chemin}:{ligne} — {nature} (empreinte {empreinte})", file=sys.stderr)
    if fautes and index:
        print("\n✗ Commit refusé : le dépôt est PUBLIC. Un secret vit dans le `.env`, jamais ici.\n"
              "  Une valeur d'exemple se dit telle (« exemple », « placeholder ») ; un faux\n"
              "  positif se déclare dans ADMIS (scripts/ci/secrets_versionnes.py), avec sa raison.",
              file=sys.stderr)
    elif fautes:
        print("\n✗ Déjà publié : REMPLACER ce secret (docs/remplacer-une-cle.md), puis le retirer.",
              file=sys.stderr)
    return 1 if fautes else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

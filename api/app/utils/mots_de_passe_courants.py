"""« Ce mot de passe est-il de ceux qu'on essaie en premier ? » (26/12/2026)

## Pourquoi

La règle de robustesse (`utils/mots_de_passe.verifier_robustesse`) compte des caractères :
`Password1!`, `Azerty123!` ou `Motdepasse2026!` en remplissent les quatre critères, et ce
sont les premiers qu'une attaque essaie — la limite de débit ne l'en empêche pas quand elle
n'a besoin que de trois essais.

## Pourquoi des racines, et non une liste de mots de passe volés

Les listes publiques portent surtout des mots sans majuscule ni caractère spécial, que la
règle refuse déjà : la comparaison mot à mot n'attraperait presque rien. On compare donc la
RACINE — ce qui reste une fois ôtés la casse, les accents, les chiffres, les symboles et les
substitutions usuelles (`@` pour `a`, `0` pour `o`) — à une liste écrite ici, à la main.
Aucun appel extérieur : un mot de passe, même haché, ne sort pas du serveur.

La comparaison est exacte : « Soleil1! » est refusé, « Soleil-Vert-42! » passe.
"""

from __future__ import annotations

import re
import unicodedata
from string import ascii_lowercase

#: Les racines refusées, minuscules et sans accent.
RACINES: frozenset[str] = frozenset(
    """
    motdepasse monmotdepasse nouveaumotdepasse passe mdp code codesecret secret
    password passw passwd pass mypassword newpassword passwort contrasena
    admin administrateur administrator root superuser user utilisateur invite guest
    bienvenue welcome bonjour bonsoir salut coucou hello hey letmein login connexion
    test essai demo exemple example temp temporaire provisoire changeme default defaut
    copro copropriete coproprietaire coprofirst residence immeuble batiment appartement
    appart maison syndic conseilsyndical locataire proprietaire parking garage
    jetaime iloveyou love amour moncoeur coeur bisous cheri cherie bebe
    doudou loulou chouchou titi toto tata tutu loulotte minou nounours
    soleil sunshine etoile princesse princess prince dragon monkey master shadow superman
    batman pokemon starwars ninja tigre lion licorne papillon chocolat vanille
    football foot rugby tennis marseille olympique psg paris lyon bordeaux toulouse
    lille nantes france bretagne corse
    printemps ete automne hiver spring summer autumn fall winter
    janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre
    january february march april may june july august september october november december
    lundi mardi mercredi jeudi vendredi samedi dimanche
    noel vacances famille maman papa enfant enfants
    nicolas thomas julien alexandre maxime antoine kevin romain guillaume sebastien
    pierre paul jacques michel philippe laurent olivier christophe stephane patrick
    camille marine pauline julie sarah laura marie sophie isabelle nathalie sandrine
    google facebook apple iphone samsung android microsoft windows internet wifi
    """.split()
)

#: Les rangées de clavier (azerty, qwerty), l'alphabet et les chiffres, dans les deux sens.
_SUITES = tuple(
    sens
    for suite in (
        "azertyuiop",
        "qsdfghjklm",
        "wxcvbn",
        "qwertyuiop",
        "asdfghjkl",
        "zxcvbnm",
        "abcdefghijklmnopqrstuvwxyz",
        "01234567890",
    )
    for sens in (suite, suite[::-1])
)

#: Les substitutions usuelles ; `1` vaut `i` ou `l`, les deux lectures s'essaient.
_SUBSTITUTIONS = {"@": "a", "4": "a", "3": "e", "0": "o", "$": "s", "5": "s", "7": "t", "!": "i"}

#: Ce qui peut commencer un mot : une lettre, ou un signe mis pour elle (`@zerty`, `$oleil`).
_LETTRES_ET_SUBSTITUTS = frozenset(ascii_lowercase + "@$")


def _minuscules_sans_accent(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


def _coeur(mot: str) -> str:
    """Le mot sans son habillage : ce qui précède la première lettre (ou `@`, `$`, qui en
    remplacent une), ce qui suit la dernière. Deux parcours, jamais une expression régulière :
    son temps suit la longueur du mot."""
    debut = next((i for i, c in enumerate(mot) if c in _LETTRES_ET_SUBSTITUTS), len(mot))
    fin = next((i for i in range(len(mot), debut, -1) if mot[i - 1] in ascii_lowercase), debut)
    return mot[debut:fin]


def _racines(mot: str) -> set[str]:
    """Ce que le mot peut vouloir dire, sans ses chiffres ni ses symboles."""
    lettres = re.sub(r"[^a-z]", "", mot)
    #  « P@ssw0rd2026! » : la fin est un habillage, le milieu une substitution.
    coeur = _coeur(mot)
    lues = {lettres}
    for un in "il":
        table = str.maketrans({**_SUBSTITUTIONS, "1": un})
        lues.add(re.sub(r"[^a-z]", "", coeur.translate(table)))
    return lues


def _est_une_repetition(mot: str) -> bool:
    """« aaaa », « 1111 », « azaz » : un motif d'un ou deux signes, répété."""
    return any(len(mot) >= 4 and mot == (mot[:n] * len(mot))[: len(mot)] for n in (1, 2))


def _est_prevu(racine: str) -> bool:
    if racine in RACINES or _est_une_repetition(racine):
        return True
    if len(racine) >= 4 and any(racine in suite for suite in _SUITES):
        return True
    #  « Azertyazerty1! » : une racine, écrite deux fois.
    moitie = racine[: len(racine) // 2]
    return len(racine) >= 6 and racine == moitie * 2 and _est_prevu(moitie)


def est_courant(mot_de_passe: str) -> bool:
    """Vrai si une personne qui essaie les mots de passe habituels tomberait sur celui-ci."""
    mot = _minuscules_sans_accent(mot_de_passe)
    if any(_est_prevu(r) for r in _racines(mot)):
        return True
    lettres, chiffres = re.sub(r"[^a-z]", "", mot), re.sub(r"\D", "", mot)
    #  « A12345678! », « Abc12345! » : presque aucune lettre, et des chiffres qui se suivent.
    if len(lettres) <= 3 and len(chiffres) >= 4 and _est_prevu(chiffres):
        return True
    #  « Abc2026! », « Aaa1987! » : trois lettres prévues, et une année au plus. Plus de chiffres,
    #  que rien n'enchaîne, et le mot de passe ne se devine pas.
    prevues = len(set(lettres)) == 1 or any(lettres in suite for suite in _SUITES)
    return len(lettres) == 3 and len(chiffres) <= 4 and prevues

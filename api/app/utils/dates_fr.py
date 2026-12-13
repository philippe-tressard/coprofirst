"""Formatage des dates en français — et en anglais —, indépendant de la locale du système.

`strftime('%B')` (mois) et `%A` (jour) traduisent selon `LC_TIME`. L'image
`python:3.12-slim` ne génère **aucune** locale au-delà de C/POSIX : en production
le mois sortait donc en anglais — « Voté en AG 2026 — 12 June 2026 » sur la fiche
arrivant, un document destiné aux résidents et intégralement en français.

Générer une locale `fr_FR.UTF-8` dans le Dockerfile serait un correctif fragile :
il se reperdrait au premier changement d'image de base, ne protégerait pas les
tests lancés hors conteneur, et laisserait le piège en place pour le prochain
`%B` écrit ailleurs. On formate donc depuis une table explicite — le résultat ne
dépend plus de l'environnement d'exécution.

**Ne jamais utiliser `%B`, `%b`, `%A` ni `%a` dans ce projet** : passer par
`date_longue()` / `datetime_longue()`. `tests/test_dates_fr.py` échoue si un
format dépendant de la locale réapparaît dans `app/`.

## L'anglais (#3297)

L'anglais est la seconde langue d'interface (#3291) : les fonctions qu'une personne lit
prennent `langue` (`utils/langue`), le français par défaut — un appel d'aujourd'hui rend
exactement ce qu'il rendait. L'anglais suit l'usage britannique du glossaire : le jour
avant le mois (« 25 July 2026 »), et `date_courte` reste `25/07/2026` dans les deux
langues. Reste en français, hors de ce lot : `formule_anciennete` (le courrier au
syndic) ; `duree_conservation` a sa propre table d'unités, pour le brouillon anglais des
textes légaux (#3303).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from app.utils import horloge
from app.utils.langue import LANGUE_PAR_DEFAUT

MOIS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

#: Les mois et les jours de chaque langue, dans l'ordre du calendrier. Une langue
#: inconnue (un choix vide, `None`) retombe sur le français, langue par défaut.
_MOIS = {
    "fr": MOIS,
    "en": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
}
_JOURS = {
    "fr": JOURS,
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}


def libelle_exercice(mois_debut: int | None, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """L'exercice comptable d'une copropriété, d'après son mois de début (#1643).

    « année civile », « de juillet à juin ». `None` (ou un mois hors de 1 à 12)
    vaut janvier, comme partout au serveur (`synthese_affaire.metriques`).

    Servi par `CoproprieteRead.exercice_libelle` (#2505) : la fiche du site et
    celle de l'app iOS le LISENT — le front le composait seul (`libelleExercice`).
    """
    m = mois_debut if mois_debut and 1 <= mois_debut <= 12 else 1
    mois = _MOIS.get(langue, MOIS)
    if langue == "en":
        return "calendar year" if m == 1 else f"from {mois[m - 1]} to {mois[(m - 2) % 12]}"
    if m == 1:
        return "année civile"
    return f"de {mois[m - 1]} à {mois[(m - 2) % 12]}"


def date_longue(d: date | datetime, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """`date(2026, 7, 25)` → `25 juillet 2026` (`25 July 2026` en anglais)."""
    return f"{d.day} {_MOIS.get(langue, MOIS)[d.month - 1]} {d.year}"


def datetime_longue(dt: datetime, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """`datetime(2026, 7, 25, 9, 5)` → `25 juillet 2026 à 09:05` (`… at 09:05`).

    Remplace `strftime('%-d %B %Y à %H:%M')` (mois anglais hors locale fr, et
    `%-d` est une extension glibc absente sous Windows).
    """
    liaison = "at" if langue == "en" else "à"
    return f"{date_longue(dt, langue)} {liaison} {dt:%H:%M}"


def jour_longue(d: date | datetime, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """`date(2026, 7, 25)` → `samedi 25 juillet 2026` (`Saturday 25 July 2026`)."""
    return f"{_JOURS.get(langue, JOURS)[d.weekday()]} {date_longue(d, langue)}"


def jour_mois(d: date | datetime, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Le jour et le mois, sans l'année : `15/12` en français, `15 December` en anglais.

    Le jj/mm se lit sans ambiguïté en France et au Royaume-Uni, pas aux États-Unis (« 03/01 »
    y est le 1er mars) : l'anglais nomme le mois (#3424). Le français reste numérique, la
    forme courte du fil.
    """
    if langue == "en":
        return f"{d.day} {_MOIS['en'][d.month - 1]}"
    return f"{d.day:02d}/{d.month:02d}"


def date_courte(d: date | datetime) -> str:
    """`date(2026, 7, 25)` → `25/07/2026`.

    Format numérique pour les tableaux et documents denses (historiques de
    tickets). Indépendant de la locale — aucun nom de mois — mais centralisé ici
    pour que tout formatage de date destiné à l'affichage passe par ce module.
    """
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def datetime_longue_paris(dt: datetime, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Horodatage **naïf UTC** (tel que stocké en base) → texte français heure de Paris.

    `datetime(2026, 7, 25, 8, 5)` → `25 juillet 2026 à 10:05`.

    Était dupliqué à l'identique sous le nom `_fmt_paris` dans `routers/tickets.py`
    et `routers/publications.py` (corps des e-mails). Les horodatages de la base
    sont naïfs et en UTC : la conversion vit dans `horloge.a_paris` (#1565), pour
    que le décalage ne soit pas réécrit à chaque point d'appel.
    """
    return datetime_longue(horloge.a_paris(dt), langue)


def mois_ecoules(depuis: datetime, maintenant: datetime | None = None) -> int:
    """Nombre de mois **entiers** écoulés depuis `depuis` (horodatage naïf UTC).

    Compte des mois calendaires, pas des tranches de 30 jours : entre le 31/01 et
    le 28/02 il s'est écoulé un mois, ce qu'une division par 30 jours nierait.
    """
    ref = maintenant or horloge.maintenant()
    mois = (ref.year - depuis.year) * 12 + (ref.month - depuis.month)
    if (ref.day, ref.hour, ref.minute) < (depuis.day, depuis.hour, depuis.minute):
        mois -= 1
    return max(0, mois)


def formule_anciennete(mois: list[int]) -> str:
    """Formule française décrivant l'ancienneté d'un lot de dossiers.

    `[1]` → « plus d'un mois » · `[4, 4]` → « plus de 4 mois » · `[1, 5]` → « un à 5 mois »

    Sert le préambule de la relance syndic : un chiffre exact se conteste mal,
    alors qu'un « depuis un certain temps » s'ignore sans effort. La forme au
    pluriel n'est employée que si elle est vraie — annoncer « 3 à 3 mois » ou
    « plus de 1 mois » décrédibiliserait le reste du courrier.

    Volontairement brève : la même formule alimente le corps ET l'objet du mail,
    que les clients de messagerie tronquent vers 70 caractères. Une seule
    formule, donc, plutôt qu'une version longue et une version courte à tenir
    d'accord.
    """
    if not mois:
        return "plus d'un mois"
    mini, maxi = min(mois), max(mois)
    if maxi < 2:
        return "plus d'un mois"
    if mini == maxi:
        return f"plus de {maxi} mois"
    if mini < 2:
        return f"un à {maxi} mois"
    return f"{mini} à {maxi} mois"


#: Les unités d'une durée de conservation, par langue : (douze mois, ans, jour, jours).
#: L'anglais ne sert qu'au brouillon des textes légaux (`seed/contenus_legaux_en`, #3303).
_UNITES_DUREE = {
    "fr": ("mois", "ans", "jour", "jours"),
    "en": ("months", "years", "day", "days"),
}


def duree_conservation(jours: int, espace: str = " ", langue: str = "fr") -> str:
    """Une durée de conservation comptée en jours, dite comme un texte légal la dit.

    >>> duree_conservation(30)
    '30 jours'
    >>> duree_conservation(365)
    '12 mois'
    >>> duree_conservation(3650)
    '10 ans'
    >>> duree_conservation(365, langue="en")
    '12 months'

    Les politiques de confidentialité composent leurs durées des constantes qui les
    appliquent (#2959) : une durée recopiée en clair diverge au premier changement de
    la purge. `espace` sépare le nombre de l'unité — insécable dans un texte HTML.
    """
    mois, ans, jour, jours_ = _UNITES_DUREE[langue]
    if jours > 0 and jours % 365 == 0:
        nombre = jours // 365
        return f"12{espace}{mois}" if nombre == 1 else f"{nombre}{espace}{ans}"
    return f"{jours}{espace}{jours_ if jours > 1 else jour}"


def duree_jhm(ecart: timedelta, langue: str = LANGUE_PAR_DEFAUT) -> str | None:
    """Une durée écoulée, en `00j23h54'`. `None` si elle n'a pas de sens.

    >>> duree_jhm(timedelta(hours=23, minutes=54))
    "00j23h54'"
    >>> duree_jhm(timedelta(days=2, hours=3, minutes=15))
    "02j03h15'"

    🔴 POURQUOI CE FORMAT (01/09/2026, demandé à l'écran). Le fil affichait
    « Résolu en 23.9h » : un arrondi décimal d'heures, qui n'a de sens nulle part
    ailleurs sur le site et qu'il faut convertir de tête pour savoir qu'il s'agit
    de 23 h 54. Le point décimal était en prime un point, pas une virgule, sur un
    site intégralement en français.

    ⚠️ **Les UNITÉS sont portées, pas devinées** — `00j23h54'` et non
    `00:23:54` (demandé le 01/09/2026, peu après le premier format). Trois
    nombres séparés par des deux-points se lisent spontanément `hh:mm:ss` :
    « 00:00:30 » voulait dire trente MINUTES et se lisait trente secondes. Les
    unités lèvent l'ambiguïté sans allonger.

    ⚠️ Écrit ICI et non dans le routeur qui l'affiche : une durée est un format,
    et un format réimplémenté dans une page est ce que `test_dates_fr.py` et
    `npm run lint:dates` existent pour empêcher. Deux endroits calculent déjà une
    durée de résolution (`flux/tickets.py` et `flux/sante.py`) — le second n'a
    pas encore de lecteur, mais le jour où il en aura un, le format sera le même.

    ## Ce qu'elle rend `None`, et pourquoi ce n'est pas zéro

    Une durée **négative** (fermeture antérieure à la création) est une donnée
    incohérente : l'afficher « -1j00h00' » habillerait le défaut au lieu de le
    taire. L'appelant décide alors de ne rien montrer.

    ⚠️ Zéro, en revanche, est une durée VALIDE — un ticket résolu dans la minute.
    Elle rend donc `"00j00h00'"`, et pas `None` : c'est le cas zéro de cette
    fonction, et le distinguer de l'incohérence est tout son objet. L'ancien code
    écrivait `if duree`, ce qui traitait les deux pareil et faisait disparaître
    la mention pour une résolution immédiate.
    """
    secondes = int(ecart.total_seconds())
    if secondes < 0:
        return None
    jours, reste = divmod(secondes, 86400)
    heures, reste = divmod(reste, 3600)
    minutes = reste // 60
    jour = "d" if langue == "en" else "j"
    return f"{jours:02d}{jour}{heures:02d}h{minutes:02d}'"

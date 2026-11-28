"""Le Fil public d'un écran de hall — la porte de sortie du Fil vers le hall (#3159).

## 🔴 Un lieu lu par tous (`standards/03` §2 bis)

L'écran du hall est lu par des visiteurs et des livreurs, sans session de personne. Le
Fil du site (`GET /flux`) est calculé POUR un lecteur : `me_concerne`, l'annuaire, les
annonces nominatives, les compteurs du conseil. Il ne se « dégraisse » pas pour le hall —
son `meta` est un dictionnaire libre, l'épurer serait une liste noire. Ce module CHOISIT
les objets et construit leur forme servie, en liste blanche (`ElementFilEcran`,
`extra="forbid"`), comme `utils/ecran_affiches` pour les affiches.

- **Quelles rubriques** : une liste blanche, `RUBRIQUES` — les affaires et les
  actualités. Arbitré le 28/11/2026, à confirmer par Philippe (l'option la plus fermée) :
  ni documents ni points du conseil, dont la lecture dépend d'un profil
  (`document_visible`, `lit_les_points_conseil`) ; les sondages, idées et annonces sont
  la communauté à la une (`utils/ecran_communaute`, #3160) ; les affiches gardent leur
  route (`GET /ecrans/moi/affiches`).
- **Quelles affaires** (`lue_de_tous`) : ce que TOUT résident du périmètre de l'écran lit.
  Trois règles centrales, composées, jamais redites : `visibility.hors_du_hall`
  (confidentielle, réservée au conseil ou à son périmètre, diffusion ciblée), la pastille
  de lecture (`lecture_du_ticket(...).par_defaut` : aucun profil exclu — une affaire au
  défaut « copropriétaires » n'y va pas) et le périmètre qui couvre celui de l'écran
  (`ecran_affiches.couvre_l_ecran`, défaut fermé). 🔒 `test_ecrans_fil.py` prouve, sur le
  corpus de la pastille, que chaque affaire servie est `ticket_visible` de chaque profil
  résident du périmètre.
- **Ce que le Fil retire aussi**, au point d'assemblage de `get_flux` et hors des
  collecteurs : la carte masquée par l'administrateur (`FluxMasque`), l'archivage
  effectif (`est_archivable`) et la fenêtre glissante (un épinglé y échappe).
- **Quels champs** : ni auteur, ni « saisi pour », ni destinataires, ni gestes. Le texte
  sans balise (`strip_html` du Fil), les photos par leur RANG sur une route de l'écran
  (`chemin_photo`), jamais une adresse `/uploads/…`.

## Le registre, servi (« Les trois registres du fil »)

La règle est celle du Fil du site, écrite une fois : `utils/registre_fil.registre_de`
(#3169). L'écran ne lui fournit que ce qu'il sait de l'affaire — dont « sans suite »,
par `registre_fil.affaires_avec_suite`. Le plafond du bandeau est propre à l'écran :
au-delà de `URGENCES_MAX` urgences, les plus anciennes retombent dans le registre
qu'elles auraient sans leur urgence.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict
from sqlmodel import Session, or_, select

from app.models.communaute import FluxMasque
from app.models.core import Ticket
from app.models.tickets import TicketEvolution
from app.models.ecrans import Ecran
from app.utils import horloge
from app.utils.archivage import est_archivable, seuil_archivage_jours
from app.utils.categories_ticket import libelle_categorie, ticket_urgent
from app.utils.echeance_affaire import echeance
from app.utils.ecran_affiches import codes_cibles, couvre_l_ecran, image_par_rang
from app.utils.etat_affaire import affaire_close
from app.utils.fichiers import est_image
from app.utils.lecture_pastille.objets import lecture_du_ticket
from app.utils.liens import lien_ticket
from app.utils.nature_affaire import est_actualite
from app.utils.perimetres.libelles import perimetre_badge
from app.utils.photos import parse_photos
from app.utils.registre_fil import Registre, affaires_avec_suite, registre_de
from app.utils.visibility import hors_du_hall

#: Les rubriques que l'écran sert — une liste BLANCHE (voir l'en-tête).
RUBRIQUES = ("affaire", "actualite")

#: Le plafond des urgences, celui du bandeau de l'accueil du site.
URGENCES_MAX = 3

#: La fenêtre du Fil, en jours. Recopiée de `routers/flux/__init__.py` : l'importer ferait
#: un cycle. 🔒 `test_ecrans_fil.py` refuse que les deux divergent.
FENETRE_JOURS = 377

#: Le préfixe de la carte d'une affaire au Fil (`routers/flux/tickets.py`, `tk_{id}`) : le
#: masquage de l'administrateur s'écrit sur cet identifiant, et l'app le connaît du Fil.
#: 🔒 `test_ecrans_fil.py` compare les identifiants servis à ceux de `GET /flux`.
PREFIXE_AFFAIRE = "tk_"


class EcheanceEcran(BaseModel):
    """L'échéance d'une affaire datée (`utils/echeance_affaire`), et ses dates."""

    model_config = ConfigDict(extra="forbid")

    #: `a_venir` | `jour_j` | `en_cours` | `passee` | `close`.
    etat: str
    jours: int
    #: « J-8 », « Jour J », « En cours », « Passé » — `None` pour une affaire close.
    libelle: Optional[str]
    plusieurs_jours: bool
    debut: datetime
    fin: Optional[datetime]


class ElementFilEcran(BaseModel):
    """Une carte du Fil telle que la montre un écran de hall — rien d'autre ne sort."""

    model_config = ConfigDict(extra="forbid")

    #: L'identifiant de l'affaire au Fil (`tk_15`). La carte d'une affaire SUIVIE y porte celui
    #: de sa suite (`tk_com_<n>`) : l'app la retrouve par `meta.ticket_id`.
    id: str
    rubrique: Literal["affaire", "actualite"]
    #: Le libellé de la catégorie — « Actualité », « Panne »…
    rubrique_libelle: str
    registre: Registre
    titre: str
    #: Le texte, sans balise, 500 caractères au plus.
    detail: Optional[str]
    date: datetime
    #: Le jour de Paris de `date`.
    jour: date
    echeance: Optional[EcheanceEcran]
    #: Le badge 🔹 du lieu — vide pour le périmètre par défaut.
    perimetre_libelle: str
    #: Les chemins de ses photos dans l'API, à lire avec le jeton de l'écran.
    photos: list[str]
    #: Le chemin de l'élément sur le site, pour le QR code ; la page demande la connexion.
    lien: str


def lue_de_tous(ticket: Ticket, ecran: Ecran) -> bool:
    """Tout résident du périmètre de l'écran lit-il cette affaire ? Défaut fermé."""
    if hors_du_hall(ticket) or not lecture_du_ticket(ticket).par_defaut:
        return False
    return couvre_l_ecran(codes_cibles(ticket.perimetre_cible), ecran)


def _registre(ticket: Ticket, avec_suite: set[int], *, urgence: bool = True) -> Registre:
    """Le registre de l'affaire, par la règle du Fil ; `urgence=False` : sans son urgence."""
    return registre_de(
        actualite=est_actualite(ticket),
        priorite_haute=urgence and ticket_urgent(ticket),
        close=affaire_close(ticket.statut),
        epingle=bool(ticket.epingle),
        sans_suite=ticket.id not in avec_suite,
    )


def _photos(ticket: Ticket) -> list[str]:
    """Les photos de l'affaire, dans l'ordre de ses pièces — jamais un document."""
    return [u for u in parse_photos(ticket.photos_urls) if est_image(u)]


def chemin_photo(element_id: str, rang: int) -> str:
    """Le chemin d'une photo d'un élément du Fil — la seule adresse que l'écran reçoit."""
    return f"/ecrans/moi/fil/{element_id}/photos/{rang}"


def _servi(ticket: Ticket, registre: Registre) -> ElementFilEcran:
    #  Le résumé du Fil, une seule écriture ; importé ici, le paquet du routeur importe
    #  les utilitaires (même geste que `sources_affiche.prefill_source`).
    from app.routers.flux.commun import strip_html

    element_id = f"{PREFIXE_AFFAIRE}{ticket.id}"
    du_ticket = echeance(ticket)
    return ElementFilEcran(
        id=element_id,
        rubrique="actualite" if est_actualite(ticket) else "affaire",
        rubrique_libelle=libelle_categorie(ticket.categorie),
        registre=registre,
        titre=ticket.titre,
        detail=strip_html(ticket.description, 500),
        date=ticket.cree_le,
        jour=horloge.jour_civil(ticket.cree_le),
        echeance=EcheanceEcran(**du_ticket, debut=ticket.debut, fin=ticket.fin)
        if du_ticket
        else None,
        perimetre_libelle=perimetre_badge(codes_cibles(ticket.perimetre_cible)),
        photos=[chemin_photo(element_id, r) for r in range(len(_photos(ticket)))],
        lien=lien_ticket(ticket.id),
    )


def affaires_masquees(session: Session) -> set[int]:
    """Les affaires dont l'administrateur a retiré UNE carte du Fil (#3173). Défaut fermé.

    Au Fil, la carte d'une affaire porte `tk_<id>`, ou, pour une affaire SUIVIE, celui de
    sa suite : `tk_com_<n>`, `tk_rep_<n>` (`<n>` : l'évolution). Les préfixes se lisent au
    collecteur qui les écrit (`routers/flux/tickets._MISES_A_JOUR`), jamais recopiés ici.
    Une carte masquée retire l'affaire entière du hall : l'écran n'en montre qu'une.
    ⚠️ Le sens fermé est voulu : une suite PLUS RÉCENTE fait revenir l'affaire au Fil sous un
    nouvel identifiant, jamais au hall — un lieu lu par tous ne rouvre pas seul ce que
    l'administrateur a retiré.
    """
    from app.routers.flux.tickets import _MISES_A_JOUR  # le paquet du routeur importe utils

    masques = set(session.exec(select(FluxMasque.item_id)).all())
    affaires: set[int] = set()
    suites: set[int] = set()
    prefixes_de_suite = tuple(f"{prefixe}_" for _, prefixe, *_ in _MISES_A_JOUR)
    for item in masques:
        reste = next((item.removeprefix(p) for p in prefixes_de_suite if item.startswith(p)), None)
        if reste is not None:
            if reste.isascii() and reste.isdigit():
                suites.add(int(reste))
        elif item.startswith(PREFIXE_AFFAIRE):
            numero = item.removeprefix(PREFIXE_AFFAIRE)
            if numero.isascii() and numero.isdigit():
                affaires.add(int(numero))
    if suites:
        affaires |= set(
            session.exec(
                select(TicketEvolution.ticket_id).where(TicketEvolution.id.in_(suites))  # type: ignore[union-attr]
            ).all()
        )
    return affaires


def _juge(session: Session, ecran: Ecran):
    """Le prédicat « cette affaire paraît-elle sur l'écran ? », avec ce qu'il lit UNE fois
    par requête : la fenêtre, le seuil d'archivage, les cartes masquées. Défaut fermé."""
    maintenant = horloge.maintenant()
    depuis = maintenant - timedelta(days=FENETRE_JOURS)
    seuil = seuil_archivage_jours(session)
    masquees = affaires_masquees(session)

    def sur_l_ecran(t: Ticket) -> bool:
        return (
            (t.cree_le >= depuis or bool(t.epingle))
            and t.id not in masquees
            and not est_archivable("ticket", t, seuil_jours=seuil, maintenant=maintenant)
            and lue_de_tous(t, ecran)
        )

    return sur_l_ecran, depuis


def _affaires_et_fenetre(session: Session, ecran: Ecran) -> tuple[list[Ticket], datetime]:
    """Les affaires que l'écran montre, les plus récentes d'abord, et le début de la
    fenêtre qui les a choisies — un seul instant pour toute la requête."""
    sur_l_ecran, depuis = _juge(session, ecran)
    candidates = session.exec(
        select(Ticket)
        .where(or_(Ticket.cree_le >= depuis, Ticket.epingle))  # type: ignore[arg-type]
        .order_by(Ticket.cree_le.desc(), Ticket.id.desc())  # type: ignore[union-attr]
    ).all()
    return [t for t in candidates if sur_l_ecran(t)], depuis


def fil_de_l_ecran(session: Session, ecran: Ecran) -> list[ElementFilEcran]:
    """Le Fil public de l'écran : urgences, épinglés, puis le reste, du plus récent au
    plus ancien dans chaque registre. L'ordre de la liste est l'ordre servi."""
    affaires, depuis = _affaires_et_fenetre(session, ecran)
    avec_suite = affaires_avec_suite(session, {t.id for t in affaires}, depuis)
    registres: dict[str, list[ElementFilEcran]] = {"urgent": [], "epingle": [], "fil": []}
    for ticket in affaires:
        registre = _registre(ticket, avec_suite)
        if registre == "urgent" and len(registres["urgent"]) >= URGENCES_MAX:
            registre = _registre(ticket, avec_suite, urgence=False)
        registres[registre].append(_servi(ticket, registre))
    return registres["urgent"] + registres["epingle"] + registres["fil"]


def photo_du_fil(
    session: Session, ecran: Ecran, element_id: str, rang: int
) -> Optional[tuple[Path, str]]:
    """Le fichier et le type de la photo `rang` d'un élément que l'écran SERT, ou `None`."""
    numero = element_id.removeprefix(PREFIXE_AFFAIRE)
    #  `isdigit` seul admet « ² », que `int` refuse : ASCII exigé (404, jamais 500).
    if numero == element_id or not (numero.isascii() and numero.isdigit()):
        return None
    ticket = session.get(Ticket, int(numero))
    if ticket is None or not _juge(session, ecran)[0](ticket):
        return None
    return image_par_rang(_photos(ticket), rang)

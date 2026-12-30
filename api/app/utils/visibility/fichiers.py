"""Qui lit un fichier servi en direct (`/uploads/*`) — le droit de l'objet PORTEUR (#2154).

## Le défaut corrigé (audit OWASP du 22/10/2026)

Caddy servait `/uploads/*` à toute session valide (`forward_auth` →
`/auth/verifier-acces`, qui ne lisait pas l'adresse demandée). La pièce jointe
d'une affaire réservée à un bâtiment, d'un message interne du conseil, se lisait
donc par tout compte qui en connaissait l'URL — et l'URL circule (courriels,
transferts, historique), et reste valable après la perte du droit. Le fichier
d'une affaire réservée était plus ouvert que l'affaire.

## La règle — arbitrée par Philippe le 23/10/2026

1. Un dossier qui ne se sert jamais (`stockage.JAMAIS_SERVIS`) : refusé.
2. Un dossier sans objet porteur à juger (`TOUTE_SESSION` : avatars, photo de la
   résidence, logo) : toute session — l'annuaire montre déjà les avatars à tout
   compte.
3. Sinon, les objets qui CITENT le fichier (`PORTEURS`) : il se lit si l'UN d'eux
   se lit, par le prédicat de visibilité de cet objet — jamais une copie.
4. Aucun porteur : son auteur seul (`FichierRecu`, la photo d'un formulaire pas
   encore enregistré) ; sans auteur connu (fichier reçu avant #2154, compte
   supprimé), le conseil et l'administration.

## Un dossier que le code n'écrit pas : refusé à tous (claude-config#637)

Arbitrage du 23/11/2026, délégué par Philippe au coordinateur des sessions :
avant toute règle, le premier segment de la clé est un dossier SERVI
(`DOSSIERS_SERVIS` : les pièces jointes de `photos.DOSSIERS_DES_PIECES_JOINTES`
et `TOUTE_SESSION`), sinon la clé est refusée — la racine du volume comprise. La
règle 4 se repliait sur le conseil pour n'importe quelle clé. Relevé en lecture
seule le 24/11/2026 : chaque dossier présent en production est connu.

Un fichier cité seulement dans un HTML riche n'a pas de porteur ici : l'éditeur
n'insère aucune image (`RichEditor`, sans extension Image), et une citation forgée
par l'API retombe sur la règle 4 — le sens fermé.

## Deux portes, une règle

Caddy (`/auth/verifier-acces`) et le service d'une installation commune
(`installation_commune/fichiers`) appellent `exiger_fichier_lisible`.
🔒 `tests/test_acces_fichiers_porteur.py` : la règle par cas, les deux portes, et
toute colonne qui cite un fichier (`photos.COLONNES_DE_FICHIERS`) a son porteur ici.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from sqlalchemy import Integer, literal, union_all
from sqlmodel import Session, select

from app.auth.deps import est_moderateur, lit_les_notes_internes
from app.models.annonce_hall import AnnonceHall
from app.models.communaute import PetiteAnnonce
from app.models.core import Utilisateur
from app.models.evenement import Evenement, EvenementEvolution
from app.models.fichiers_recus import FichierRecu
from app.models.materiel import ObjetCommun
from app.models.plan import PlanPhoto
from app.models.tickets import MessageTicket, Ticket, TicketEvolution
from app.utils.photos import DOSSIERS_DES_PIECES_JOINTES, parse_photos, photos_internes
from app.utils.recuperer import present_ou_404
from app.utils.stockage import JAMAIS_SERVIS, PREFIXE_URL, cle_de_url
from app.utils.visibility.objets import annonce_visible, evenement_visible, ticket_visible

#: Les dossiers sans objet porteur à juger — et pourquoi (arbitrage du 23/10/2026).
TOUTE_SESSION = {
    "avatars": "la photo d'un compte : l'annuaire la montre déjà à tout compte",
    "residence": "la photo de la résidence, celle de l'accueil de chacun",
    "logo": "le logo, servi sans session par /config/logo.png",
}

#: Les seuls dossiers servis en direct : tout autre premier segment est refusé.
#: Dérivés, jamais recopiés (🔒 `test_acces_fichiers_porteur.py` exige que chaque
#: dossier qu'un téléversement écrit y figure).
DOSSIERS_SERVIS = frozenset(DOSSIERS_DES_PIECES_JOINTES | TOUTE_SESSION.keys())


def _ticket(session: Session, user: Utilisateur, ticket: Ticket) -> bool:
    return ticket_visible(ticket, user)


def _suite(session: Session, user: Utilisateur, evol: TicketEvolution) -> bool:
    from app.utils.synthese_affaire.lecture import evolutions_lisibles

    ticket = session.get(Ticket, evol.ticket_id)
    return (
        ticket is not None
        and ticket_visible(ticket, user)
        and bool(evolutions_lisibles(session, ticket, [evol], user))
    )


def message_lisible(session: Session, user: Utilisateur, message: MessageTicket) -> bool:
    """Ce message d'affaire se lit-il de ce lecteur ? Son affaire, et une note interne
    au conseil seul — la question du fichier joint et du masquage (`utils/masquage`)."""
    if message.interne and not lit_les_notes_internes(user):
        return False
    ticket = session.get(Ticket, message.ticket_id)
    return ticket is not None and ticket_visible(ticket, user)


def _au_conseil(session: Session, user: Utilisateur, _porteur: object) -> bool:
    #  Les affiches se préparent et se lisent au conseil (`require_cs_or_admin`). Les photos des
    #  sous-sols (#3856) aussi, comme le schéma en coupe : 🔴 une plaque peut s'y lire, elles ne
    #  suivront pas le schéma le jour où il s'ouvrirait à d'autres. Les photos du matériel et des
    #  clés (#4362), comme leur fiche.
    return est_moderateur(user)


def _petite_annonce(session: Session, user: Utilisateur, annonce: PetiteAnnonce) -> bool:
    from app.utils.communaute import acces_ouvert

    return acces_ouvert(user) and annonce_visible(annonce, user)


def _evenement(session: Session, user: Utilisateur, ev: Evenement) -> bool:
    return evenement_visible(ev, user)


def _suite_evenement(session: Session, user: Utilisateur, evol: EvenementEvolution) -> bool:
    ev = session.get(Evenement, evol.evenement_id)
    return ev is not None and evenement_visible(ev, user)


@dataclass(frozen=True)
class Porteur:
    """Une colonne qui cite des fichiers, et le prédicat de lecture de sa ligne."""

    modele: type
    colonne: str
    lisible: Callable[[Session, Utilisateur, object], bool]


#: Toute colonne de `photos.COLONNES_DE_FICHIERS` d'une table déclarée est ici —
#: le test le vérifie, une table neuve qui joint des fichiers n'y échappe pas.
PORTEURS = (
    Porteur(Ticket, "photos_urls", _ticket),
    Porteur(Ticket, "fichiers_urls", _ticket),
    Porteur(TicketEvolution, "fichiers_urls", _suite),
    Porteur(MessageTicket, "fichiers_urls", message_lisible),
    Porteur(AnnonceHall, "images_json", _au_conseil),
    Porteur(PlanPhoto, "photos_urls", _au_conseil),
    Porteur(ObjetCommun, "photos_urls", _au_conseil),
    Porteur(PetiteAnnonce, "photos_json", _petite_annonce),
    Porteur(Evenement, "photos_urls", _evenement),
    Porteur(Evenement, "fichiers_urls", _evenement),
    Porteur(EvenementEvolution, "fichiers_urls", _suite_evenement),
)


def _citations(session: Session, cle: str) -> list[tuple[Porteur, int]]:
    """`(porteur, clé primaire)` des lignes qui citent ce fichier — l'adresse exacte,
    pas un préfixe.

    UNE requête pour toutes les entrées de `PORTEURS`, qui ne lit que la clé et la
    colonne des fichiers (#3429) : neuf `LIKE`, lignes entières chargées, se jouaient
    pour chaque fichier servi. 🔒 `test_requetes_fichier_servi.py`."""
    url = PREFIXE_URL + cle
    requetes = [
        select(
            literal(rang, Integer).label("porteur"),
            porteur.modele.id.label("ident"),
            getattr(porteur.modele, porteur.colonne).label("fichiers"),
        ).where(getattr(porteur.modele, porteur.colonne).contains(url, autoescape=True))
        for rang, porteur in enumerate(PORTEURS)
    ]
    lignes = session.execute(union_all(*requetes)).all()
    return [
        (PORTEURS[rang], ident) for rang, ident, fichiers in lignes if url in parse_photos(fichiers)
    ]


def porteurs_du_fichier(session: Session, cle: str) -> list[tuple[Porteur, object]]:
    """Les lignes qui citent ce fichier — l'adresse exacte, pas un préfixe."""
    return [(p, session.get(p.modele, ident)) for p, ident in _citations(session, cle)]


def fichier_lisible(session: Session, user: Utilisateur, cle: str) -> bool:
    """Cet utilisateur peut-il lire le fichier `cle` (`fichiers/<nom>.jpg`) ?"""
    dossier, separe, _ = cle.partition("/")
    if dossier in JAMAIS_SERVIS or not separe or dossier not in DOSSIERS_SERVIS:
        return False
    if dossier in TOUTE_SESSION:
        return True
    citations = _citations(session, cle)
    if citations:
        #  « Un porteur LISIBLE suffit » : chaque ligne ne se charge qu'à son tour, et la
        #  première lisible arrête (#3429) — l'arrêt au premier TROUVÉ changerait le sens.
        #  Une ligne effacée entre les deux lectures ne cite plus rien.
        lignes = ((p, session.get(p.modele, ident)) for p, ident in citations)
        return any(ligne is not None and p.lisible(session, user, ligne) for p, ligne in lignes)
    recu = session.exec(select(FichierRecu).where(FichierRecu.cle == cle)).first()
    if recu is not None and recu.auteur_id is not None:
        return recu.auteur_id == user.id
    return est_moderateur(user)


def pieces_admises(
    session: Session,
    user: Utilisateur,
    urls: Iterable[str] | None,
    deja: Iterable[str] = (),
) -> list[str]:
    """Les adresses que cet utilisateur peut joindre à un objet : celles qu'il lit
    (`fichier_lisible`, #4235). `deja` — ce que l'objet cite — se garde : corriger un texte ne retire pas les pièces d'un autre.

    S'applique une fois au corps reçu, avant tout usage. 🔒 `test_pieces_citees.py`."""
    gardees = set(deja)
    return [
        u
        for u in photos_internes(list(urls or []))
        if u in gardees or fichier_lisible(session, user, cle_de_url(u) or "")
    ]


def exiger_fichier_lisible(session: Session, user: Utilisateur, cle: str | None) -> None:
    """404 si la clé est absente ou illisible pour lui — sans dire lequel des deux."""
    present_ou_404(
        cle if cle and fichier_lisible(session, user, cle) else None, "Fichier introuvable"
    )

"""Les tables d'une affaire, servies aux clients (#2508) — `GET /tickets/referentiels`.

## Pourquoi cette route

Le contrat ne servait que des CODES : `panne`, `en_cours`, `syndic`. Les libellés,
les pictogrammes, l'ordre de la grille, les colonnes du Kanban vivaient dans le
front ; l'app iOS les GÉNÉRAIT depuis le front de la version publiée, et dépendait
donc du dépôt du site au lieu de l'API (`standards/09` §8, règle 1). Elle les lit
désormais ici, avec les catégories que CE compte peut poser — la règle même qui
refuse la création (`gestes_affaire.categorie_permise`, 403 sinon).

## D'où vient chaque valeur

Aucune table n'est écrite dans ce routeur : chacune vit avec la règle qu'elle sert,
et sa concordance avec le front est tenue par un test.

- catégories : `categories_ticket` (`GRILLE_CATEGORIES`, `LIBELLES_CATEGORIE`),
  `carnet_entretien.est_du_bati`, `intervenant.admet_un_intervenant`,
  `nature_affaire.categorie_reservee` —
  🔒 `test_categories_ticket_concordance.py` ;
- états : `tickets/commun.STATUT_LABELS`, `etat_affaire.affaire_close`,
  `kanban_tickets.colonne_du_ticket` — 🔒 `test_statuts_tickets.py` ;
- colonnes du Kanban : `kanban_tickets.COLONNES_KANBAN` — 🔒 `test_kanban_tickets.py` ;
- natures : `nature_affaire.LIBELLES_NATURE` — 🔒 `test_categories_ticket_concordance.py`.

Chaque libellé se sert dans la langue de la requête (#3392), par la fonction de son module
(`libelle_categorie`, `libelle_etat`, `colonnes_kanban`, `libelle_nature`) ; aucune table
n'est lue en direct (🔒 `test_langue_explicite.py`). Les codes ne se traduisent jamais.

Lecture authentifiée : la grille dépend du compte, et rien ici n'est public.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.auth.deps import get_current_user
from app.auth.gestes_affaire import categorie_permise
from app.models.core import StatutTicket, Utilisateur
from app.models.tickets import STATUTS_TICKET_HORS_APPS_INSTALLEES, STATUTS_TICKET_SANS_CYCLE
from app.utils.carnet_entretien import est_du_bati
from app.utils.etat_affaire import affaire_close
from app.utils.categories_ticket import CATEGORIES_EN_TETE, GRILLE_CATEGORIES, libelle_categorie
from app.utils.etat_affaire import STATUT_LABELS, libelle_etat
from app.utils.intervenant import admet_un_intervenant
from app.utils.kanban_tickets import colonne_du_ticket, colonnes_kanban
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_de_la_requete
from app.utils.messages_api import texte
from app.utils.nature_affaire import LIBELLES_NATURE, categorie_reservee, libelle_nature
from app.utils.saisie_affaire import sections_essentielles

router = APIRouter()


class CategorieServie(BaseModel):
    code: str
    libelle: str
    emoji: str
    description: str
    #: 📒 Une affaire résolue dans cette catégorie entre au carnet d'entretien.
    carnet: bool
    #: 🛠️ Le conseil peut y désigner un prestataire : plus large que `carnet`.
    intervenant: bool
    #: Réservée au conseil syndical (403 pour un autre compte).
    reservee: bool
    #: CE compte peut-il la poser ? — la règle de la création, pas une copie.
    permise: bool
    #: Posée en tête de la grille, pleine ligne (« Actualité »).
    en_tete: bool
    #: Les sections que la saisie ESSENTIELLE montre pour cette catégorie (#2595) ;
    #: les autres se rangent dans « Plus de détails ». Identifiants du cadre.
    sections_essentielles: list[str]


class StatutServi(BaseModel):
    code: str
    libelle: str
    #: Résolue ou annulée : l'affaire quitte le suivi.
    clos: bool
    #: La colonne du Kanban, `None` hors tableau.
    colonne_kanban: Optional[str] = None
    #: Offert dans une Suite. `fermé` (historique) et `publie` (une actualité, sans
    #: cycle) s'affichent sans jamais se proposer.
    proposable: bool
    #: Ce qu'un client qui lit ce champ offre ; absent, il s'en tient à `proposable`.
    a_proposer: bool = False


class ColonneKanbanServie(BaseModel):
    code: str
    libelle: str
    #: Le mot court de la brique d'accueil.
    libelle_court: str


class NatureServie(BaseModel):
    code: str
    libelle: str


class ReferentielsAffaires(BaseModel):
    categories: list[CategorieServie]
    statuts: list[StatutServi]
    colonnes_kanban: list[ColonneKanbanServie]
    natures: list[NatureServie]


def _du_cycle(code: str) -> bool:
    """Un état du cycle (`StatutTicket`), hors celui d'une actualité."""
    return code in {s.value for s in StatutTicket}.difference(STATUTS_TICKET_SANS_CYCLE)


def referentiels_pour(user: Utilisateur, langue: str = LANGUE_PAR_DEFAUT) -> ReferentielsAffaires:
    """Les tables, pour ce compte, leurs libellés dans la langue (#3392). PURE au sens de
    la base : rien n'est lu. Les CODES ne se traduisent jamais : c'est la clé des clients."""
    return ReferentielsAffaires(
        categories=[
            CategorieServie(
                code=code,
                libelle=libelle_categorie(code, langue),
                emoji=emoji,
                description=texte(description, langue),
                carnet=est_du_bati(code),
                intervenant=admet_un_intervenant(code),
                reservee=categorie_reservee(code),
                permise=categorie_permise(code, user),
                en_tete=code in CATEGORIES_EN_TETE,
                sections_essentielles=sections_essentielles(code),
            )
            for code, emoji, description in GRILLE_CATEGORIES
        ],
        statuts=[
            StatutServi(
                code=code,
                libelle=libelle_etat(code, langue),
                clos=affaire_close(code),
                colonne_kanban=colonne_du_ticket(code),
                proposable=_du_cycle(code) and code not in STATUTS_TICKET_HORS_APPS_INSTALLEES,
                a_proposer=_du_cycle(code),
            )
            for code in STATUT_LABELS
        ],
        colonnes_kanban=[
            ColonneKanbanServie(code=code, libelle=libelle, libelle_court=court)
            for code, libelle, court in colonnes_kanban(langue)
        ],
        natures=[
            NatureServie(code=code, libelle=libelle_nature(code, langue))
            for code in LIBELLES_NATURE
        ],
    )


@router.get("/referentiels", response_model=ReferentielsAffaires)
def referentiels(request: Request, user: Utilisateur = Depends(get_current_user)):
    """Catégories (grille, carnet, réserve, permises à ce compte), états, colonnes, natures,
    dans la langue de la requête."""
    return referentiels_pour(user, langue_de_la_requete(request))

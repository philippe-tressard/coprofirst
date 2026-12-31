"""Ce qu'un accès MONTRE — le noyau commun, et ce que le conseil syndical y ajoute.

## Pourquoi ce module (15/09/2026, #953)

Deux écrans lisent les mêmes objets et n'en montrent pas autant :

| Qui | Ce qu'il voit | Où |
|---|---|---|
| le porteur | ses badges : code, état, **ce qu'ils ouvrent** | `/mon-lot/badges` |
| le conseil syndical | tout le parc, **et qui détient quoi** | Espace CS |

La vue du résident rendait jusqu'ici l'objet **brut** — `session.exec(select(Vigik))`
sérialisé tel quel par FastAPI. Cela marchait tant qu'on n'affichait que le code
et l'état ; ça cesse de marcher au premier champ qui demande une lecture :
`perimetre_cible` est stocké en **JSON dans une colonne texte**, et l'écran
recevait la chaîne `'["bat:2"]'` là où `BadgePerimetre` attend une liste.

🔴 **Le remède n'est pas de parser dans l'écran.** Le front porte déjà un
assainisseur de périmètres pour les contenus, et en ajouter un ici ferait deux
lectures du même champ — celle qui a produit le défaut du fil d'activité, qui
comparait un libellé à une chaîne écrite en dur (14/09/2026).

## L'héritage, et ce qu'il évite

`AccesAdminOut` **dérive** de `AccesPorteur` : les champs communs sont déclarés une
fois, et `champs_communs()` les remplit une fois. Deux modèles jumeaux auraient
divergé au premier ajout — c'est ce qui était arrivé au `lot_id` entre vigik et
télécommande, et ce que le descripteur `utils/types_acces` a corrigé.

⚠️ Ce module ne connaît **ni route, ni droit** : il dit ce qu'un accès montre,
pas qui a le droit de le regarder. Les droits vivent dans `auth/deps`.
"""

from datetime import datetime
from typing import Optional

from sqlmodel import Session

from app.models.copropriete import Lot
from app.models.core import LocationBail, StatutAcces, Utilisateur
from app.auth.appartenance import peut_confier_badge
from app.utils.acces_personne_exterieure import PersonneExterieureOut, personnes_des
from app.utils.libelles_lot import nom_du_lot
from app.utils.locataire_du_bail import noms_affiches
from app.utils.lots_rattaches import lots_du_compte
from app.utils.noms import nom_affiche
from app.utils.porteurs_acces import colonne_porteurs
from app.utils.recuperer import precharger
from app.utils.perimetres import SEPARATEUR_ELEMENT, parse_json_perimetres
from app.utils.types_acces import TypeAcces
from app.utils.valeurs import valeur
from app.utils.perimetres.servi import AvecPerimetreLibelle


def libelle_lots(
    session: Session,
    type_acces: TypeAcces,
    objet,
    langue: str,
    lecteur: Optional[Utilisateur] = None,
) -> Optional[str]:
    """Le LOT d'un accès — celui de sa NATURE, pas celui qu'on lui a collé.

    🔴 Corrigé le 15/09/2026, signalé à l'écran :

    > « la colonne lot correspond : pour les vigik à celui ou ceux de(s)
    >   l'appartement(s), pour les télécommandes à ceux des garages »

    La colonne montrait `objet.lot_id`, quel qu'il soit. Or l'import des
    télécommandes — comme le formulaire du conseil syndical — y posait
    volontiers l'appartement du copropriétaire, faute de mieux : on lisait donc
    « Appartement 314 » en face d'une télécommande de parking, ce qui ne désigne
    aucune place.

    ## La règle, en entier

    | Ce qui est enregistré | Ce qu'on affiche |
    |---|---|
    | un lot **de la bonne nature** | lui, et lui seul — c'est une décision prise |
    | un lot d'une autre nature, ou rien | **tous** les lots du porteur de la bonne nature |

    ⚠️ La seconde ligne affiche plusieurs lots, séparés comme partout ailleurs
    (`SEPARATEUR_ELEMENT`). C'est ce que la demande dit — *« celui ou ceux »* — et
    c'est plus honnête qu'un choix arbitraire : un copropriétaire qui a deux
    places de parking n'en désigne aucune en particulier par sa télécommande.

    ⚠️ Cela ne **modifie** rien : `lot_id` reste ce qu'il est. Réécrire la
    donnée sur une déduction d'affichage effacerait une saisie volontaire, et on
    ne saurait plus laquelle des deux est la décision.

    `lecteur` : la vue du porteur le donne. Le badge en main d'un AUTRE ne lui dit que les lots
    qu'ils ont en commun. Le parc, lu par le conseil, les montre tous.
    """
    if objet.lot_id:
        lot = session.get(Lot, objet.lot_id)
        if lot and valeur(lot.type) in type_acces.types_lot:
            return nom_du_lot(lot, langue)
    lots = lots_du_compte(session, objet.user_id)
    if lecteur is not None and objet.user_id != lecteur.id:
        communs = {lot.id for lot in lots_du_compte(session, lecteur.id)}
        lots = [lot for lot in lots if lot.id in communs]
    libelles = [nom_du_lot(lot, langue) for lot in lots if valeur(lot.type) in type_acces.types_lot]
    return SEPARATEUR_ELEMENT.join(x for x in libelles if x) or None


class AccesPorteur(AvecPerimetreLibelle):
    """Un accès tel que son PORTEUR a besoin de le voir.

    ⚠️ `bail_id` et `chez_locataire` en font partie : un bailleur lit cette même
    liste pour savoir ce qu'il a confié, et les retirer casserait sa vue par
    locataire sans qu'aucun test ne le dise.

    Nommée `AccesOut` jusqu'au 04/11/2026 : homonyme du schéma du bailleur
    (`routers/bailleur/acces.py`), elle aurait donné à l'un et l'autre un nom de
    module dans le contrat, dès qu'une route la déclare (#2507). C'est le nom que
    le client du site lui donnait déjà.
    """

    id: int
    code: str
    statut: StatutAcces
    chez_locataire: bool
    bail_id: Optional[int] = None
    lot_id: Optional[int] = None
    #: 🔹 Ce que l'accès OUVRE — des CODES de périmètre, jamais un libellé.
    #:
    #: ⚠️ L'écran les met en forme lui-même (`BadgePerimetre`), comme partout
    #: ailleurs : envoyer un libellé obligerait le serveur à décider d'un rendu,
    #: et ferait de chaque route un endroit où le nom d'un périmètre s'écrit.
    perimetre_cible: list[str] = []
    #: 🏠 Le lot, tel qu'un humain le lit — voir `libelle_lots` pour la règle
    #: de NATURE, qui est tout le sujet de cette colonne.
    lot_libelle: Optional[str] = None
    cree_le: datetime
    #: La personne extérieure qui l'a en main (#3777) — lue par le conseil et par les
    #: copropriétaires du lot. Un locataire ne la lit jamais : elle exclut la remise au
    #: locataire, et un badge chez lui n'en a pas.
    personne_exterieure: Optional[PersonneExterieureOut] = None
    #: Ce que le conseil dit à l'occupant (`Vigik.note_occupant`, 21/12/2026) — l'AUTRE
    #: texte que `commentaire`, qui reste au conseil seul (`AccesAdminOut`).
    note_occupant: Optional[str] = None
    #: La dernière modification par une personne — le conseil ou le porteur ; `None` =
    #: jamais (`acces_gestes`). Servie à l'occupant sans son auteur : `modifie_par_nom`
    #: reste au conseil. ⚠️ Elle bouge aussi quand le conseil touche son commentaire.
    modifie_le: Optional[datetime] = None
    #: Le lecteur peut-il confier ce badge à une personne extérieure, ou le reprendre ?
    #: Le prédicat du geste (`auth/appartenance.peut_confier_badge`), lu par l'écran.
    peut_confier: bool = False

    @classmethod
    def champs_communs(
        cls,
        session: Session,
        type_acces: TypeAcces,
        objet,
        langue: str,
        lecteur: Optional[Utilisateur] = None,
    ) -> dict:
        """Les champs que les deux vues partagent, lus une seule fois.

        C'est le point d'héritage : une vue enrichie appelle ceci et ajoute les
        siens. Recopier ces huit lignes dans la seconde vue serait exactement la
        duplication que ce module existe pour supprimer.
        """
        return {
            "id": objet.id,
            "code": objet.code,
            "statut": objet.statut,
            "chez_locataire": objet.chez_locataire,
            "bail_id": objet.bail_id,
            "lot_id": objet.lot_id,
            "perimetre_cible": parse_json_perimetres(objet.perimetre_cible),
            "lot_libelle": libelle_lots(session, type_acces, objet, langue, lecteur),
            "cree_le": objet.cree_le,
            "note_occupant": objet.note_occupant,
            "modifie_le": objet.modifie_le,
        }

    @classmethod
    def depuis(
        cls, session: Session, type_acces: TypeAcces, objets, langue: str, lecteur: Utilisateur
    ) -> list["AccesPorteur"]:
        """La liste, dans l'ordre reçu — le tri appartient à l'appelant ; le lieu, dans la
        langue du lecteur (#3534)."""
        personnes = personnes_des(session, objets, lecteur, langue)
        return [
            cls(
                **cls.champs_communs(session, type_acces, o, langue, lecteur),
                personne_exterieure=personnes.get(o.id),
                peut_confier=peut_confier_badge(lecteur, o),
            ).dans_la_langue(langue)
            for o in objets
        ]


class AccesAdminOut(AccesPorteur):
    """Un badge tel que le conseil syndical a besoin de le VOIR.

    🔴 Les deux listes rendaient l'objet BRUT (`select(Vigik)`), donc `user_id`
    et `lot_id` — deux nombres. Un écran bâti dessus aurait affiché « badge 4521
    → utilisateur 37 », c'est-à-dire rien : la question qu'on pose à cette liste
    est *« qui a ce badge ? »*, et elle n'y répondait pas.

    C'est pourquoi enrichir la lecture faisait partie du lot qui l'expose : une
    route sans appelant n'est jamais mise à l'épreuve de la question à laquelle
    elle est censée répondre (#805).

    ## Ce qu'elle AJOUTE, et rien d'autre (15/09/2026)

    Elle **dérive** de la vue du porteur (`routers/acces/vues`) depuis que
    celui-ci a besoin de voir ce que son badge ouvre : les champs communs sont
    déclarés une fois, et seuls les trois qui répondent à « qui détient quoi ? »
    sont ici. Deux modèles jumeaux auraient divergé au premier ajout — c'est
    exactement ce qui était arrivé au `lot_id`.
    """

    porteur_nom: str
    #: Qui l'a en main — inconnu pour un badge rattaché à un lot sans compte (#1194).
    porteur_id: Optional[int] = None
    #: Le rang du porteur affiché, par NOM puis prénom — compte, ou copropriétaire du
    #: fichier des lots ; sans personne, en dernier (`porteurs_acces.colonne_porteurs`) :
    #: `porteur_nom` commence par le prénom, et trier dessus rangeait « Alain FAURE »
    #: à A. Servi pour que l'app classe comme le site sans recomposer (#2522).
    porteur_rang: int
    #: Quels badges sont au même porteur affiché (#4424) : opaque, à comparer seulement.
    #: `porteur_nom` ne le dit pas, deux personnes peuvent le porter.
    porteur_cle: str
    #: Le porteur n'est nommé que par le fichier des lots : il n'a pas de compte, ne
    #: voit pas ce badge et n'en déclarera pas la perte. Une pastille à l'écran ; il
    #: était collé au nom, « (sans compte) », jusqu'au 16/12/2026.
    porteur_sans_compte: bool = False
    #: Le prestataire qui le détient (`acces_prestataire`, 18/12/2026) : `porteur_nom`
    #: le nomme alors, et le badge n'a ni lot ni porteur.
    prestataire_id: Optional[int] = None
    #: Le locataire à qui un BAIL l'a confié, inscrit ou non (#3958) — « Prénom NOM » ;
    #: `None` hors d'un bail.
    locataire_nom: Optional[str] = None
    lot_libelle: Optional[str] = None
    #: Qui a fait la dernière modification (`modifie_le`, commune aux deux vues), nommé
    #: comme le parc nomme une personne ; `None` = inconnu (une modification d'avant le
    #: 18/12/2026, ou un compte supprimé depuis).
    modifie_par_nom: Optional[str] = None
    #: Une exception décidée par le conseil (`Vigik.exception_cs`, 18/12/2026).
    exception_cs: bool = False
    #: 🔒 Le commentaire du conseil — ICI seulement, jamais dans la vue du porteur
    #: (`AccesPorteur`) : un texte libre parle de personnes.
    commentaire: Optional[str] = None


def acces_admin_out(
    objets,
    session: Session,
    type_acces: TypeAcces,
    langue: str,
    lecteur: Optional[Utilisateur] = None,
    *,
    de_soi: bool = False,
) -> list[AccesAdminOut]:
    """Sérialise une liste de Vigik OU de Telecommande — les deux ont les mêmes
    champs utiles, et deux fonctions jumelles auraient divergé au premier ajout.

    ⚠️ Le TYPE est requis depuis le 15/09/2026 : la colonne « Lot » dépend de
    la NATURE de l'accès (`libelle_lots`), et la déduire de la classe de l'objet
    ferait une seconde table de correspondance à côté de `TYPES_ACCES`.

    `de_soi` : `lecteur` lit SA fiche (#4026), pas le parc — la règle du porteur vaut.
    """
    sortie = []
    #  Les PORTEURS, déduits du lot (#1194) — le conjoint aussi ; sans compte,
    #  le copropriétaire du fichier ; sans lot, « En stock ». Leur rang parmi toutes
    #  les personnes connues : comparable d'une liste à l'autre.
    colonne = colonne_porteurs(session, objets)
    #  Les auteurs des modifications, lus en une fois pour toute la liste (#1838).
    personnes = personnes_des(session, objets, lecteur, langue)  # lues une fois pour la liste
    #  Le locataire du bail qui l'a en main, de même.
    locataires = noms_affiches(
        session, precharger(session, LocationBail, {o.bail_id for o in objets if o.bail_id})
    )
    auteurs = {
        u.id: nom_affiche(u.prenom, u.nom)
        for u in precharger(session, Utilisateur, [o.modifie_par_id for o in objets])
    }
    for o in objets:
        sortie.append(
            AccesAdminOut(
                **AccesPorteur.champs_communs(
                    session, type_acces, o, langue, lecteur if de_soi else None
                ),
                porteur_nom=colonne[o.id].nom,
                porteur_id=o.user_id,
                porteur_rang=colonne[o.id].rang,
                porteur_cle=colonne[o.id].cle,
                porteur_sans_compte=colonne[o.id].sans_compte,
                prestataire_id=o.prestataire_id,
                locataire_nom=locataires.get(o.bail_id) or None,
                personne_exterieure=personnes.get(o.id),
                peut_confier=bool(lecteur) and peut_confier_badge(lecteur, o),
                modifie_par_nom=auteurs.get(o.modifie_par_id),
                exception_cs=o.exception_cs,
                commentaire=o.commentaire,
            ).dans_la_langue(langue)  # le lieu, dans la langue du lecteur (#3534)
        )
    #  Par code : c'est ce qu'on a sous les yeux quand on cherche « à qui est ce
    #  badge ? », un numéro gravé sur un objet physique.
    return sorted(sortie, key=lambda a: a.code)

"""« Bât. 4, T4, 2ème » — où habite un compte, tel que l'accueil le dit (#2500).

## Pourquoi côté serveur (03/11/2026)

La règle vivait dans le front (`libelleLogement`, `front/src/lib/utils.ts`), et
seul le site savait nommer le logement de quelqu'un. L'app iOS, qui lit la même
API, n'avait que deux choix : recopier la règle — une seconde écriture, libre de
diverger — ou ne rien afficher. Elle n'affichait rien. Arbitré par Philippe :
« Oui, côté serveur » — une seule source, que le site et l'app lisent dans
`GET /auth/me` (`libelle_logement`).

Elle est transposée À L'IDENTIQUE : le premier appartement rattaché, par ordre
d'identifiant (l'ordre de `GET /lots/mes-lots`), fait le libellé ; sans
appartement, le compte prend le relais.

🔴 Le repli sur le COMPTE n'est pas un détail (09/09/2026) : la règle rendait une
chaîne vide dès qu'un compte n'avait aucun lot, et un résident inscrit la veille
lisait « Bonsoir Thomas · Copropriétaire résident » quand son voisin lisait son
bâtiment, son type et son étage — alors que son bâtiment ET son étage étaient
saisis à l'inscription.

Le lot fait autorité, la saisie prend le relais (arbitré par Philippe le 09/09/2026 :
*« préférer celle du Lot »*) : l'étage d'un lot vient du classeur de la copropriété ;
celui que le résident saisit est un repère qu'il est seul à pouvoir donner quand aucun
appartement ne le porte. La saisie n'est jamais écrasée en base — c'est elle qui
permet de constater la divergence (`etages.divergence_etage`). Un appartement sans
étage connu ne cède PAS à la saisie : rien n'est dit (cas « appartement-muet » de
`test_libelle_logement`). `etages.etage_effectif`, qui disait « l'étage à afficher »
avec un autre repli, n'était appelé par rien et s'est retiré (#3434).
"""

from __future__ import annotations

from typing import Optional

from app.utils.batiments import libelle_batiment
from app.utils.etages import etage_label, type_de_lot
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import texte


def libelle_logement(
    lots,
    batiment_du_compte: str,
    etage_du_compte: Optional[int],
    langue: str = LANGUE_PAR_DEFAUT,
) -> str:
    """Le libellé du logement — une chaîne VIDE quand il n'y a rien à dire.

    `lots` : les lots activement rattachés au compte (`lots_rattaches.lots_du_compte`).
    `batiment_du_compte` : son libellé (« Bât. A »), vide s'il n'en a pas — déjà dans `langue`.
    `langue` : celle du titulaire du compte ; l'étage, le bâtiment du lot et « sans lot »
    s'y disent (#3392). Le type d'appartement (« T3 ») est une donnée, rendue telle quelle.
    """
    appartement = next((lot for lot in lots if type_de_lot(lot) == "appartement"), None)
    if appartement is not None:
        parts: list[str] = []
        batiment = libelle_batiment(getattr(appartement, "batiment", None), langue=langue)
        if batiment:
            parts.append(batiment)
        elif batiment_du_compte:
            parts.append(batiment_du_compte)
        if appartement.type_appartement:
            parts.append(appartement.type_appartement)
        #  ⚠️ `is not None` : `0` est le rez-de-chaussée.
        if appartement.etage is not None:
            parts.append(etage_label(appartement.etage, langue=langue))
        return ", ".join(parts)
    #  Le repli sur le COMPTE. Le séparateur diffère exprès de celui du cas
    #  nominal : ce n'est pas la même phrase — elle porte un ÉTAT en son milieu, et
    #  « Bât. 3, sans lot, RDC » se lirait comme une énumération de trois choses de
    #  même nature.
    parts = []
    if batiment_du_compte:
        parts.append(batiment_du_compte)
    parts.append(texte("sans lot", langue))
    #  Rien n'est écrit quand l'étage n'a pas été saisi — une mention « étage
    #  inconnu » n'apprendrait rien à qui la lit sur SON écran.
    if etage_du_compte is not None:
        parts.append(etage_label(etage_du_compte, langue=langue))
    #  Ni bâtiment ni étage : « sans lot » tout seul est un reproche, pas une
    #  information. Mieux vaut ne rien dire.
    return " — ".join(parts) if len(parts) > 1 else ""

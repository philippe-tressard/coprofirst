"""Ce qu'un copropriétaire doit savoir sur SON lot, avant qu'il ne le demande (#2215).

« Mes lots » montre ce que l'état descriptif dit d'un lot : où il est, ce qui le dessert,
ses tantièmes. Quand cette désignation est incomplète — ou quand le règlement lui-même ne
tombe pas juste —, l'écran le DIT sur la carte du lot au lieu de montrer un champ vide
dont on ne sait s'il est inconnu ou sans objet.

Des constats, dans la forme commune du patrimoine (`utils/constats`) : l'écran les rend
par le même composant que l'administration (`ConstatsLots`). Ils ne cèdent à personne
le droit d'EXPLIQUER, jamais celui de refuser : aucun n'est bloquant.

🔴 Aucune donnée personnelle : un constat parle du lot et du règlement, jamais d'un compte.

La décision est PURE (`alertes_du_lot`) ; la lecture des sommes de clés vit dans
`utils/lecture_lots`, qui l'appelle.

## La langue (#3518)

Chaque phrase est un gabarit entier de la section `patrimoine` du catalogue
(`messages_api.formuler`), servie dans la langue du lecteur — un gabarit par variante
(la cave ou la place, l'écart en moins ou en trop), jamais un fragment traduit seul. En
français, le texte d'avant, au caractère près ; les nombres gardent la forme de
`montant_fr`, comme l'explication du lot (`lots_explication`).
"""

from __future__ import annotations

from typing import Optional

from app.models.copropriete import NatureLot
from app.utils.constats import AVERTISSEMENT, INFORMATION, Constat, constat
from app.utils.designation_lot import NATURES_ANNEXES
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler
from app.utils.montants import montant_fr


def pour_le_conseil(c: Constat, langue: str = LANGUE_PAR_DEFAUT) -> Constat:
    """PURE. Le même constat, dit au CONSEIL (#3780).

    Une alerte s'adresse au propriétaire du lot (« il ne vous ouvre… », « signalez-le au
    conseil syndical ») : sur la fiche que le conseil lit, cette adresse n'a plus de sens.
    Seule la phrase change ; code et gravité restent ceux de l'alerte.
    """
    if c.code != "sans_circulation":
        return c
    phrase = formuler(
        "Aucune circulation ne dessert ce lot dans l'application : il n'ouvre ni ascenseur ni "
        "escalier. À compléter si le règlement en prévoit une.",
        langue,
        "patrimoine",
    )
    return c.model_copy(update={"message": phrase})


def note_de_cle(denominateur: int, somme: int, langue: str = LANGUE_PAR_DEFAUT) -> str | None:
    """PURE. Ce qu'il faut savoir d'une clé dont les parts ne font pas le dénominateur (#2251).

    Dit une fois sous la clé, sans alarmer : c'est la copropriété qui n'est pas complète
    au règlement (une division non reportée, un acte manquant), pas la part du lecteur.
    `None` quand la clé tombe juste.
    """
    ecart = denominateur - somme
    if ecart == 0:
        return None
    valeurs = {
        "somme": montant_fr(somme, ""),
        "denominateur": montant_fr(denominateur, ""),
        "ecart": montant_fr(abs(ecart), ""),
    }
    if ecart > 0:
        return formuler(
            "Les parts que le règlement attribue à l'ensemble des lots totalisent {somme} "
            "pour {denominateur} : il en manque {ecart}, encore à reporter depuis les actes. "
            "Votre part, elle, est celle de l'acte.",
            langue,
            "patrimoine",
            **valeurs,
        )
    return formuler(
        "Les parts que le règlement attribue à l'ensemble des lots totalisent {somme} "
        "pour {denominateur} : il y en a {ecart} de trop, à vérifier dans les actes. "
        "Votre part, elle, est celle de l'acte.",
        langue,
        "patrimoine",
        **valeurs,
    )


def alertes_du_lot(
    nature_declaree: Optional[NatureLot],
    nature: Optional[NatureLot],
    etage: Optional[int],
    numero_usage: Optional[str],
    desservi: bool,
    voit_les_tantiemes: bool,
    parts: list[tuple[str, int, int]],
    numerotee: bool,
    langue: str = LANGUE_PAR_DEFAUT,
) -> list[Constat]:
    """Les constats d'un lot, dans la langue — fonction PURE, du plus important au moins
    important.

    `nature_declaree` : celle que l'état descriptif a posée (`None` tant qu'il n'est pas
    appliqué) ; `nature` : la déclarée, sinon celle que le type désigne. `parts` : les
    `(libellé, numérateur, dénominateur)` du lot. `numerotee` : la copropriété numérote-
    t-elle les lots de cette nature (au moins un a son numéro de porte ou de place) ?

    ⚠️ L'écart d'une CLÉ (la somme de tous les lots ≠ le dénominateur) n'est plus une
    alerte du lot (#2251) : il concerne la copropriété, pas cette part, et se dit une
    fois sous la clé, dans le tableau des charges (`note_de_cle`).
    """
    if nature_declaree is None:
        return [
            constat(
                "designation_absente",
                INFORMATION,
                formuler(
                    "La désignation de ce lot selon le règlement n'est pas encore importée : "
                    "porte ou place, desserte et tantièmes s'afficheront ici quand elle le sera.",
                    langue,
                    "patrimoine",
                ),
            )
        ]
    trouves: list[Constat] = []
    if nature in NATURES_ANNEXES and not desservi:
        trouves.append(
            constat(
                "sans_circulation",
                AVERTISSEMENT,
                formuler(
                    "Aucune circulation ne dessert ce lot dans l'application : il ne vous ouvre "
                    "ni ascenseur ni escalier. Signalez-le au conseil syndical si le règlement "
                    "en prévoit une.",
                    langue,
                    "patrimoine",
                ),
            )
        )
    if voit_les_tantiemes and not parts:
        trouves.append(
            constat(
                "sans_tantieme",
                AVERTISSEMENT,
                formuler(
                    "Aucun tantième n'est enregistré pour ce lot : ses charges ne peuvent pas "
                    "être expliquées ici.",
                    langue,
                    "patrimoine",
                ),
            )
        )
    #  Seulement si la copropriété numérote ce genre de lot : un règlement qui ne numérote
    #  pas les caves les laisse toutes sans numéro, et l'alerte se lisait comme un oubli —
    #  « or le numéro de ma cave est renseigné : 417 », qui est celui du LOT (25/10/2026).
    if nature in NATURES_ANNEXES and not numero_usage and numerotee:
        trouves.append(
            constat(
                "sans_numero_usage",
                INFORMATION,
                formuler(
                    "Le numéro de la place (celui de sa porte ou de son marquage, distinct du "
                    "numéro de lot) n'est pas renseigné.",
                    langue,
                    "patrimoine",
                )
                if nature == NatureLot.parking
                else formuler(
                    "Le numéro de la cave (celui de sa porte ou de son marquage, distinct du "
                    "numéro de lot) n'est pas renseigné.",
                    langue,
                    "patrimoine",
                ),
            )
        )
    if etage is None:
        trouves.append(
            constat(
                "sans_niveau",
                INFORMATION,
                formuler("Le niveau de ce lot n'est pas renseigné.", langue, "patrimoine"),
            )
        )
    return trouves

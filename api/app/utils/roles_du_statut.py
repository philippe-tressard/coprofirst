"""Les rôles qu'un STATUT confère — écrits une fois, pour l'inscription et le changement (#2161).

## 🔴 Pourquoi ce module existe

La règle « un copropriétaire est propriétaire, un locataire est résident, le syndic
est externe » n'était écrite qu'à l'inscription (`routers/auth.py`). Approuver une
demande de changement de statut (`admin/profils.py`) écrivait `statut`, jamais les
rôles. Or l'autorisation lit les RÔLES (`require_proprietaire` →
`has_role(propriétaire, …)`) : un copropriétaire qui avait vendu et était devenu
locataire gardait le carnet, la recherche de locataires, les questions au règlement.

## Ce qu'un changement de statut retire, et ce qu'il garde

Il remplace les rôles que le statut CONFÈRE (`ROLES_DERIVES`) et garde tous les
autres — conseil syndical, administration, opérateur : ceux-là se donnent un par un,
par l'administration, et ne dépendent pas de la nature du lien au lot.
"""

from __future__ import annotations

from app.models.core import RoleUtilisateur, StatutUtilisateur, Utilisateur
from app.models.roles import role_principal
from app.utils.comptes import refuser_statut_technique
from app.utils.journal_securite import journaliser_securite

#: Les statuts qui CONSULTENT seulement (#1911, arbitré le 13/10/2026).
STATUTS_EXTERNES = frozenset(
    {StatutUtilisateur.syndic, StatutUtilisateur.mandataire, StatutUtilisateur.aidant}
)

ROLES_DU_STATUT: dict[StatutUtilisateur, tuple[RoleUtilisateur, ...]] = {
    StatutUtilisateur.copropriétaire_résident: (
        RoleUtilisateur.propriétaire,
        RoleUtilisateur.résident,
    ),
    StatutUtilisateur.copropriétaire_bailleur: (RoleUtilisateur.propriétaire,),
    StatutUtilisateur.locataire: (RoleUtilisateur.résident,),
}

#: Les rôles qu'un statut confère — donc ceux qu'un changement de statut remplace.
ROLES_DERIVES = frozenset(
    {RoleUtilisateur.propriétaire, RoleUtilisateur.résident, RoleUtilisateur.externe}
)


def roles_du_statut(statut: StatutUtilisateur | None) -> tuple[RoleUtilisateur, ...]:
    """PURE. Les rôles que ce statut confère — `résident` pour un statut sans règle."""
    if statut in STATUTS_EXTERNES:
        return (RoleUtilisateur.externe,)
    return ROLES_DU_STATUT.get(statut, (RoleUtilisateur.résident,))


def poser_roles_du_statut(user: Utilisateur, statut: StatutUtilisateur) -> tuple[set, set]:
    """Remplace les rôles dérivés du statut ; rend `(ajoutés, retirés)` pour le journal.

    `role` (le rôle MONTRÉ) suit par `role_principal`, la seule hiérarchie.
    """
    derives = {r.value for r in ROLES_DERIVES}
    avant = list(user.roles)
    nouveaux = [r for r in avant if r not in derives]
    nouveaux += [r.value for r in roles_du_statut(statut) if r.value not in nouveaux]
    user.roles_json = ",".join(nouveaux)
    user.role = role_principal(nouveaux, defaut=nouveaux[0]) or user.role
    return set(nouveaux) - set(avant), set(avant) - set(nouveaux)


def rendre_roles(user: Utilisateur, avant: list[str]) -> None:
    """Les rôles DÉRIVÉS redeviennent ceux d'`avant` ; un rôle donné ou retiré à la main depuis
    (conseil, administration) reste comme il est. Après `changer_statut`, qui a journalisé."""
    derives = {r.value for r in ROLES_DERIVES}
    actuels = list(user.roles)
    rendus = [r for r in avant if r in derives or r in actuels]
    rendus += [r for r in actuels if r not in derives and r not in rendus]
    if rendus:
        user.roles_json = ",".join(rendus)
        user.role = role_principal(rendus, defaut=rendus[0]) or user.role


def changer_statut(user: Utilisateur, statut: StatutUtilisateur, *, acteur_id: int) -> None:
    """LE geste qui change le statut d'un compte existant : statut, rôles, journal.

    🔴 Deux portes écrivaient le statut : l'approbation d'une demande de profil
    (`admin/profils.py`), corrigée par #2161, et la fiche de l'administrateur
    (`admin/utilisateurs.py`), qui le recopiait champ par champ sans toucher aux
    rôles. Un copropriétaire passé locataire par la fiche gardait `propriétaire`.
    Les deux passent ici ; chaque rôle qui change va au journal de sécurité.
    """
    refuser_statut_technique(statut, user.statut)
    user.statut = statut
    ajoutes, retires = poser_roles_du_statut(user, statut)
    #  Codes littéraux : `test_journal_securite` lit chaque code dans l'appel.
    for role in sorted(ajoutes):
        journaliser_securite("role_ajoute", acteur_id=acteur_id, cible_id=user.id, detail=role)
    for role in sorted(retires):
        journaliser_securite("role_retire", acteur_id=acteur_id, cible_id=user.id, detail=role)

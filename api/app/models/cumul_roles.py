"""Les rôles cumulés d'un compte : les lire, en ajouter, en retirer.

Sorti de `models/core.py` le 27/12/2026 (#4226), à son plafond de 500 lignes : ces gestes
ne connaissent que deux colonnes, `role` et `roles_json`, que porte `Utilisateur`.
"""

from app.models.roles import RoleUtilisateur, rang_role, role_principal
from app.utils.valeurs import valeur


class CumulRoles:
    """Ce qu'`Utilisateur` sait faire de ses rôles."""

    @property
    def roles(self) -> list[str]:
        """Liste des rôles de cet utilisateur (depuis roles_json, fallback sur role)."""
        if not self.roles_json:
            v = str(valeur(self.role))
            return [v]
        return [r.strip() for r in self.roles_json.split(",") if r.strip()]

    def has_role(self, *roles: "RoleUtilisateur") -> bool:
        """Retourne True si l'utilisateur possède au moins un des rôles donnés."""
        user_roles = self.roles
        for r in roles:
            rv = str(valeur(r))
            if rv in user_roles:
                return True
        return False

    def ajouter_role(self, role: "RoleUtilisateur | str") -> None:
        """Ajoute un rôle sans doublon. Met aussi à jour `role` (rôle principal)."""
        rv = str(valeur(role))
        current = self.roles
        if rv not in current:
            current.append(rv)
        self.roles_json = ",".join(current)
        self.role = role_principal(current, defaut=rv) or self.role

    def retirer_role(self, role: "RoleUtilisateur | str") -> None:
        """Retire un rôle. Garde au minimum un rôle DE la copropriété (rang > 0) :
        `résident` à défaut — un opérateur sans Admin (#2029) gardait sinon `admin`
        en rôle principal, `role_principal` ne classant pas l'opérateur."""
        rv = str(valeur(role))
        current = [r for r in self.roles if r != rv]
        if not any(rang_role(r) for r in current):
            current.append(RoleUtilisateur.résident.value)
        self.roles_json = ",".join(current)
        self.role = role_principal(current, defaut=RoleUtilisateur.résident.value) or self.role

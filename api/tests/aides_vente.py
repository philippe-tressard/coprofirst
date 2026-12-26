"""Une vente enregistrée, pour les tests (#4129) — sans le geste, qui vient avec son écran."""

from __future__ import annotations

from datetime import datetime

from app.models.ventes import RoleVente, Vente, VenteLot, VentePartie
from app.utils import horloge


def vente_enregistree(
    session, lots, *, vendeurs=(), acheteurs=(), sans_compte=(), le: datetime | None = None
) -> Vente:
    """`acheteurs` : des comptes ; `sans_compte` : des couples (nom, prénom) — prénom vide, une
    société."""
    le = le or horloge.maintenant()
    vente = Vente(date_vente=le.date(), enregistree_le=le)
    session.add(vente)
    session.flush()
    session.add_all([VenteLot(vente_id=vente.id, lot_id=lot.id) for lot in lots])
    for role, comptes in ((RoleVente.vendeur, vendeurs), (RoleVente.acheteur, acheteurs)):
        session.add_all(
            [VentePartie(vente_id=vente.id, role=role.value, compte_id=c.id) for c in comptes]
        )
    session.add_all(
        [
            VentePartie(vente_id=vente.id, role=RoleVente.acheteur.value, nom=nom, prenom=prenom)
            for nom, prenom in sans_compte
        ]
    )
    session.commit()
    return vente

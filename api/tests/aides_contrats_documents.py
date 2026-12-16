"""Des contrats et leurs documents, de plusieurs régimes — l'aide des tests qui jugent
ce qu'une liste de contrats dit de ses documents : leur nombre (#3483), la synthèse ✨
proposable, par lecteur (#3542). Écrite une fois : deux fichiers s'en servent.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.copropriete import Copropriete
from app.models.core import CategorieDocument, Document, ProfilAccesDocument, Ticket
from app.models.prestataires import ContratEntretien, Prestataire


def categorie_reservee(s: Session) -> int:
    """Une catégorie que seule l'administration lit (`CATEGORIES_ADMIN_SEUL`)."""
    existante = s.exec(
        select(CategorieDocument).where(CategorieDocument.code == "texte_reglement")
    ).first()
    if existante:
        return existante.id
    profil = ProfilAccesDocument(code="admin_temoin", libelle="Témoin", roles_autorises="[]")
    s.add(profil)
    s.flush()
    categorie = CategorieDocument(
        code="texte_reglement", libelle="Texte du règlement", profil_acces_id=profil.id
    )
    s.add(categorie)
    s.flush()
    return categorie.id


def contrats_temoins(s: Session, n: int) -> list[int]:
    copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
    presta = Prestataire(nom="Ascenseurs Témoin", specialite="ascenseur")
    s.add_all([copro, presta])
    s.flush()
    contrats = [
        ContratEntretien(copropriete_id=copro.id, prestataire_id=presta.id, libelle=f"C{i}")
        for i in range(n)
    ]
    s.add_all(contrats)
    s.flush()
    return [c.id for c in contrats]


def document_de(s: Session, contrat_id: int, titre: str, **champs) -> None:
    s.add(Document(titre=titre, fichier_nom=f"{titre}.pdf", contrat_id=contrat_id, **champs))


def peupler_regimes(moteur) -> tuple[int, int]:
    """Deux contrats : l'un porte quatre documents de quatre régimes, l'autre aucun."""
    with Session(moteur) as s:
        plein, vide = contrats_temoins(s, 2)
        ticket = Ticket(numero="TK-000001", titre="Panne", description="…")
        s.add(ticket)
        s.flush()
        document_de(s, plein, "contrat-signe")
        document_de(s, plein, "reglement", categorie_id=categorie_reservee(s))
        #  Ni l'une ni l'autre n'est un document de la bibliothèque : la liste les écarte.
        document_de(s, plein, "piece-jointe", ticket_id=ticket.id)
        s.flush()
        fiche = s.exec(select(Document).where(Document.titre == "contrat-signe")).one()
        document_de(s, plein, "annexe", document_parent_id=fiche.id)
        s.commit()
        return plein, vide

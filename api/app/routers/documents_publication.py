"""Prévenir les résidents qu'un document de la bibliothèque est publié.

Sorti de `routers/documents.py` (#3534) : le routeur atteignait les 500 lignes, et la
notification est une notion à part — qui la reçoit, par quel canal, avec quel lien. La
route de téléversement l'appelle ; la règle de lecture reste `document_visible`.
"""

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.models.core import Document, Utilisateur
from app.utils.cloche import sonner
from app.utils.comptes import comptes_ouverts
from app.utils.config_site import config_site
from app.utils.html_sur import html_riche
from app.utils.liens import adresse_du_site, nom_site
from app.utils.visibility import document_visible


def notifier_document_publie(
    doc: Document,
    auteur: Utilisateur,
    background_tasks: BackgroundTasks,
    session: Session,
) -> None:
    """Prévient les résidents qui ont le droit de voir ce document.

    Le modèle `document_publie` existait depuis l'origine sans qu'aucune ligne
    ne l'envoie. Ce n'était pas un modèle mort : le manuel recommande
    « documents = e-mail » et le profil affiche la ligne « Nouveaux documents
    ajoutés » avec ses deux cases. Les deux canaux étaient promis, aucun n'était
    branché — la préférence se réglait dans le vide.

    **Le périmètre de diffusion est celui de la lecture, pas un autre.** La
    liste des destinataires est filtrée par `document_visible`, la même
    fonction que l'endpoint de téléchargement : une notification qui annonce un
    document qu'on ne peut pas ouvrir est au mieux une frustration, au pire la
    divulgation d'un titre confidentiel. Réutiliser la règle plutôt que de la
    réécrire garantit qu'un durcissement ultérieur profite aux deux.

    Envois **individuels** et non groupés : `send_email_group` place tous les
    destinataires en TO, où ils se voient les uns les autres. Le dépôt ne s'en
    sert que pour des groupes internes de quelques personnes (syndic, conseil
    syndical) ; diffuser ainsi à toute la résidence exposerait le carnet
    d'adresses des copropriétaires à chacun d'eux.
    """
    from app.utils.email import send_email
    from app.utils.documents import lien_document

    # Une pièce jointe d'actualité et un document de contrat ne sont pas des
    # publications documentaires : la première est annoncée par l'e-mail de sa
    # publication, le second ne concerne que le CS, déjà à la manœuvre.
    if not doc.categorie_id:
        return

    cfg = config_site(session)
    site_nom = nom_site(cfg.get("site_nom"))
    site_url = adresse_du_site()

    destinataires = comptes_ouverts(session)

    # Ni ici ni dans le modèle l'URL n'est écrite à la main : `/documents`
    # n'existe pas côté front, et c'est exactement la faute qui a produit un 404
    # en pleine page le 26/07/2026. La table `EMPLACEMENTS` sait où vit un
    # document, et `test_liens_front.py` vérifie qu'elle dit vrai.
    #
    #  🔴 `lien_element("doc", doc.id)` SANS CONDITION jusqu'au 09/09/2026 — et
    #  seules TROIS des dix catégories ont une rubrique sur /residence. Les sept
    #  autres — fiche synthétique, attestation, diagnostic, contrats, devis,
    #  document interne — partaient donc avec un lien vers une page où elles ne
    #  sont pas listées : la page bonne, l'élément invisible. C'est le défaut du
    #  28/07/2026 un cran plus loin, et le fil d'actualité savait déjà l'éviter.
    #
    #  ⚠️ PAR DESTINATAIRE, et non une fois pour toute la liste : `lien_document`
    #  dépend de qui regarde.
    for u in destinataires:
        if u.id == auteur.id or not document_visible(u, doc, session):
            continue
        lien_doc = lien_document(doc, u, session)
        sonner(
            session,
            destinataire_id=u.id,
            type="document",
            titre=f"Nouveau document : {doc.titre}",
            #  🔴 `corps=doc.titre` REPÉTAIT le titre, qui est déjà juste au-dessus :
            #  la notification occupait deux lignes pour dire une fois la même
            #  chose. La description, ajoutée le 08/09/2026, dit ce que le document
            #  couvre — c'est exactement ce qu'un corps doit porter. Le titre reste
            #  le repli quand elle est vide (09/09/2026).
            corps=doc.description or doc.titre,
            lien=lien_doc,
        )
        if not u.email:
            continue
        background_tasks.add_task(
            send_email,
            code="document_publie",
            to=u.email,
            context={
                #  `description` transmise depuis le 09/09/2026 : le modèle
                #  l'affiche sous le titre quand elle existe (migration 0185).
                "document": {
                    "titre": doc.titre,
                    "description": html_riche(doc.description),
                    "lien": lien_doc,
                },
                "residence": {"nom": site_nom},
                "app": {"url": site_url},
            },
            session=session,
            # Sans cet identifiant, le profil (`utils/preferences_mail`) ne serait
            # pas consulté : ses cases resteraient décoratives.
            destinataire_id=u.id,
        )
    session.commit()

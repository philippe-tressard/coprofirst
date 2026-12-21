"""Gabarit légal : les deux usages de l'assistant du Suivi des dossiers (#3801, 21/12/2026).

« Résumé des dossiers en cours » (`suivi_affaires/resumes`) et « Fusion de dossiers liés »
(`fusion_en_cours_ia`) transmettent au fournisseur du modèle la matière de chaque dossier —
fil daté compris, par `synthese_affaire/rassemblement.fil_date`, qui écarte les messages
internes au conseil et désigne chaque personne par son rôle. La politique ne les nommait
pas. Deux gestes du conseil, pas des transmissions automatiques : la phrase s'insère avant
« Rien n'est transmis si l'assistant est désactivé », dans la puce de l'assistant.

`test_politique_traitements_reels` exige une mention par usage de `llm_usages.USAGES`.
"""

#: Elle suit la phrase de l'état descriptif (`contenus_legaux_etat_descriptif`).
RESUME_ET_FUSION = (
    "Lorsque le conseil syndical ou l'administrateur demande à l'assistant de "
    "<strong>résumer les dossiers en cours</strong>, ou de proposer le titre et la "
    "description d'une <strong>fusion de dossiers</strong> liés, chaque dossier concerné "
    "est transmis — numéro, catégorie, périmètre, titre, dates, état, description et fil "
    "daté de ses suites et messages, et, pour une fusion, le nom des pièces jointes —, les "
    "personnes désignées par leur rôle, sans les messages réservés au conseil syndical ni "
    "le contenu des pièces jointes\xa0; le texte des messages l'est tel qu'il a été écrit. "
    "Le résumé s'affiche sous le titre du dossier, dans le relevé du conseil et le "
    "courriel de relance du syndic\xa0; la proposition de fusion est relue avant d'être "
    "confirmée. "
)

__all__ = ["RESUME_ET_FUSION"]

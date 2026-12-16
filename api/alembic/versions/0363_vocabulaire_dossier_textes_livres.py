"""L'écran dit « dossier », plus « affaire » : les textes LIVRÉS en base suivent (#3643).

Philippe, 16/12/2026 : « affaire » portait des sens parasites (commerciale, judiciaire,
« une bonne affaire ») ; le mot servi devient « dossier », accords compris. Le code et le
seed changent dans le même lot ; ce qui vit en base — les modèles de courriel, trois
questions de la FAQ, la politique de confidentialité et les trois prompts de l'assistant
— se corrige ici, PASSAGE par passage (`remplacer_passage`) : un passage reformulé depuis
l'administration n'est pas touché, et le reste du texte non plus.

Les passages ont été relevés le 16/12/2026 sur la base servie (lecture seule sur l'actif),
pas dans le seed : ils sont RECOPIÉS ici, figés — une migration ne dépend pas d'un seed
qui bouge. La phrase de conservation de la politique en sort égale à
`CONSERVATION_AFFAIRES` (`conservation_politique.politique_annonce` reste vrai).

Une question de la FAQ change : ses passages viennent en DERNIER (la ligne se trouve par
sa question), et au retour en premier, retrouvée par sa question nouvelle.

Données seules : l'image précédente lit les mêmes colonnes (#1757). L'historique déjà
écrit (cloches, synthèses, journaux) garde « affaire ».

Revision ID: 0363
Revises: 0362
"""

from alembic import op

from app.utils.textes_livres import remplacer_passage

revision = "0363"
down_revision = "0362"
branch_labels = None
depends_on = None

#: (table, colonne clé, clé avant, clé après, colonne, passage avant, passage après).
#: Les noms de table et de colonne sont des constantes de ce fichier.
PASSAGES = [
    ('modele_email', 'code', 'ticket_statut_change', 'ticket_statut_change', 'libelle', 'Statut d’affaire modifié', 'Statut de dossier modifié'),
    ('modele_email', 'code', 'ticket_statut_change', 'ticket_statut_change', 'sujet', 'Affaire #{{ ticket.numero }} mise à jour', 'Dossier #{{ ticket.numero }} mis à jour'),
    ('modele_email', 'code', 'nouvel_arrivant_bal', 'nouvel_arrivant_bal', 'corps_html', 'ou ouvrez une affaire depuis l’application.</p>{%', 'ou ouvrez un dossier depuis l’application.</p>{%'),
    ('modele_email', 'code', 'ticket_bug_admin', 'ticket_bug_admin', 'libelle', 'Affaire de type', 'Dossier de type'),
    ('modele_email', 'code', 'ticket_bug_admin', 'ticket_bug_admin', 'sujet', 'via les Affaires — {{', 'via les Dossiers — {{'),
    ('modele_email', 'code', 'ticket_bug_admin', 'ticket_bug_admin', 'corps_html', '<p>Une affaire de type', '<p>Un dossier de type'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'libelle', 'Affaire transmise au syndic', 'Dossier transmis au syndic'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'sujet', 'Commentaire — Affaire #{{ ticket.numero', 'Commentaire — Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'sujet', '%}{{ prefixe_copro }}Affaire #{{ ticket.numero', '%}{{ prefixe_copro }}Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'else %}📋 Affaire transmise par le', 'else %}📋 Dossier transmis par le'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'ajouté sur l’affaire <strong>#{{ ticket.numero', 'ajouté sur le dossier <strong>#{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', '%}.{% else %}Une affaire a été transmise à votre', '%}.{% else %}Un dossier a été transmis à votre'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ ticket.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'style="margin:12px 0 8px;font-size:15px;color:#1E3A5F">Affaires liées</h3>{% for a', 'style="margin:12px 0 8px;font-size:15px;color:#1E3A5F">Dossiers liés</h3>{% for a'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ a.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ a.numero'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', '}} · créée le {{', '}} · créé le {{'),
    ('modele_email', 'code', 'ticket_syndic', 'ticket_syndic', 'corps_html', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter l’affaire</a></p>', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter le dossier</a></p>'),
    ('modele_email', 'code', 'ticket_nouveau_message', 'ticket_nouveau_message', 'libelle', 'message sur une affaire', 'message sur un dossier'),
    ('modele_email', 'code', 'ticket_nouveau_message', 'ticket_nouveau_message', 'sujet', 'message — Affaire #{{ ticket.numero', 'message — Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_nouveau_message', 'ticket_nouveau_message', 'corps_html', 'sur votre affaire</h2><p style="margin:0 0', 'sur votre dossier</h2><p style="margin:0 0'),
    ('modele_email', 'code', 'ticket_nouveau_message', 'ticket_nouveau_message', 'corps_html', 'ajouté sur l’affaire <strong>#{{ ticket.numero', 'ajouté sur le dossier <strong>#{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_nouveau_message', 'ticket_nouveau_message', 'corps_html', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Voir l’affaire</a></p>', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Voir le dossier</a></p>'),
    ('modele_email', 'code', 'ticket_externe', 'ticket_externe', 'libelle', 'Notification d’affaire (email externe)', 'Notification de dossier (email externe)'),
    ('modele_email', 'code', 'ticket_externe', 'ticket_externe', 'sujet', '}}Relance — Affaire #{{ ticket.numero', '}}Relance — Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_externe', 'ticket_externe', 'sujet', '%}{{ prefixe_copro }}Affaire #{{ ticket.numero', '%}{{ prefixe_copro }}Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_externe', 'ticket_externe', 'corps_html', 'else %}🔧 Affaire{% endif %}', 'else %}🔧 Dossier{% endif %}'),
    ('modele_email', 'code', 'ticket_externe', 'ticket_externe', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ ticket.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_nouveau_cs', 'ticket_nouveau_cs', 'libelle', 'Nouvelle affaire — notification', 'Nouveau dossier — notification'),
    ('modele_email', 'code', 'ticket_nouveau_cs', 'ticket_nouveau_cs', 'sujet', '🎫 Affaire #{{ ticket.numero', '🎫 Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_nouveau_cs', 'ticket_nouveau_cs', 'corps_html', '0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🎫 Nouvelle affaire</h2><p style="margin:0 0 16px">Une affaire vient d\'être', '0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🎫 Nouveau dossier</h2><p style="margin:0 0 16px">Un dossier vient d\'être'),
    ('modele_email', 'code', 'ticket_nouveau_cs', 'ticket_nouveau_cs', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ ticket.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_nouveau_cs', 'ticket_nouveau_cs', 'corps_html', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter l’affaire</a></p>', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter le dossier</a></p>'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'libelle', 'Affaire transmise par un', 'Dossier transmis par un'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'sujet', 'vous transmet l’affaire #{{ ticket.numero', 'vous transmet le dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'corps_html', '0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🔗 Une affaire vous est transmise</h2><p style="margin:0 0', '0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🔗 Un dossier vous est transmis</h2><p style="margin:0 0'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'corps_html', 'vous transmet l’affaire <strong>#{{ ticket.numero', 'vous transmet le dossier <strong>#{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'corps_html', 'ne verrez l’affaire que si', 'ne verrez le dossier que si'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'corps_html', 'compte peut la lire.</p><p style="text-align:center;margin:0"><a', 'compte peut le lire.</p><p style="text-align:center;margin:0"><a'),
    ('modele_email', 'code', 'ticket_partage', 'ticket_partage', 'corps_html', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Voir l’affaire</a></p>', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Voir le dossier</a></p>'),
    ('modele_email', 'code', 'synthese_a_valider', 'synthese_a_valider', 'libelle', 'Synthèse d’une affaire close à valider', 'Synthèse d’un dossier clos à valider'),
    ('modele_email', 'code', 'synthese_a_valider', 'synthese_a_valider', 'sujet', 'valider — Affaire #{{ ticket.numero', 'valider — Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'synthese_a_valider', 'synthese_a_valider', 'corps_html', 'style="margin:0 0 16px">L’affaire ci-dessous est', 'style="margin:0 0 16px">Le dossier ci-dessous est'),
    ('modele_email', 'code', 'synthese_a_valider', 'synthese_a_valider', 'corps_html', '« Synthèse de l’affaire ».{% else', '« Synthèse du dossier ».{% else'),
    ('modele_email', 'code', 'synthese_a_valider', 'synthese_a_valider', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ ticket.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'libelle', 'de votre affaire', 'de votre dossier'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'sujet', 'Commentaire — Affaire #{{ ticket.numero', 'Commentaire — Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'sujet', 'de votre affaire #{{ ticket.numero', 'de votre dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'de votre affaire{% endif %}</h2><p', 'de votre dossier{% endif %}</h2><p'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'ajouté sur l’affaire <strong>#{{ ticket.numero', 'ajouté sur le dossier <strong>#{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'une copie de l’affaire <strong>#{{ ticket.numero', 'une copie du dossier <strong>#{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'vous concerne, déposée sur le', 'vous concerne, déposé sur le'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ ticket.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ ticket.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'style="margin:12px 0 8px;font-size:15px;color:#1E3A5F">Affaires liées</h3>{% for a', 'style="margin:12px 0 8px;font-size:15px;color:#1E3A5F">Dossiers liés</h3>{% for a'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Affaire #{{ a.numero', 'style="margin:0 0 4px;font-size:13px;color:#5A6070">Dossier #{{ a.numero'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', '}} · créée le {{', '}} · créé le {{'),
    ('modele_email', 'code', 'ticket_copie_auteur', 'ticket_copie_auteur', 'corps_html', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter l’affaire</a></p>', 'style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Consulter le dossier</a></p>'),
    ('modele_email', 'code', 'relance_syndic', 'relance_syndic', 'libelle', 'Relance des affaires syndic non résolues', 'Relance des dossiers syndic non résolus'),
    ('modele_email', 'code', 'relance_syndic', 'relance_syndic', 'sujet', 'prefixe_copro }}Relance d’affaire(s) sans avancée', 'prefixe_copro }}Relance de dossier(s) sans avancée'),
    ('modele_email', 'code', 'relance_syndic', 'relance_syndic', 'corps_html', '16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🔔 Relance d’affaire(s) sans avancée', '16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">🔔 Relance de dossier(s) sans avancée'),
    ('faq_item', 'question', "L'application fonctionne-t-elle hors connexion ?", "L'application fonctionne-t-elle hors connexion ?", 'reponse', 'fonctions principales (affaires, documents, accès)', 'fonctions principales (dossiers, documents, accès)'),
    ('faq_item', 'question', "Que voit le conseil syndical lorsqu'il traite mon affaire ?", "Que voit le conseil syndical lorsqu'il traite mon dossier ?", 'reponse', 'la page <strong>Affaires</strong>, où il', 'la page <strong>Dossiers</strong>, où il'),
    ('faq_item', 'question', "Pourquoi mes anciennes affaires n'apparaissent plus dans la liste principale ?", "Pourquoi mes anciens dossiers n'apparaissent plus dans la liste principale ?", 'reponse', 'Les affaires résolues ou annulées passent automatiquement', 'Les dossiers résolus ou annulés passent automatiquement'),
    ('faq_item', 'question', "Pourquoi mes anciennes affaires n'apparaissent plus dans la liste principale ?", "Pourquoi mes anciens dossiers n'apparaissent plus dans la liste principale ?", 'reponse', 'la page Affaires, après un', 'la page Dossiers, après un'),
    ('config_site', 'cle', 'llm_description_prompt', 'llm_description_prompt', 'valeur', "COMMENTAIRE : LE RAPPEL DE L'AFFAIRE, À LA DEMANDE", 'COMMENTAIRE : LE RAPPEL DU DOSSIER, À LA DEMANDE'),
    ('config_site', 'cle', 'llm_description_prompt', 'llm_description_prompt', 'valeur', "qui résume\nl'affaire — puis enchaîne", "qui résume\nle dossier — puis enchaîne"),
    ('config_site', 'cle', 'llm_synthese_affaires_en_cours_prompt', 'llm_synthese_affaires_en_cours_prompt', 'valeur', "chacune des affaires encore ouvertes. Chaque résumé s'affiche sous le titre de l'affaire dans le rapport « Suivi des affaires »", "chacun des dossiers encore ouverts. Chaque résumé s'affiche sous le titre du dossier dans le rapport « Suivi des dossiers »"),
    ('config_site', 'cle', 'llm_synthese_affaires_en_cours_prompt', 'llm_synthese_affaires_en_cours_prompt', 'valeur', '- Pour CHAQUE affaire : une ou deux phrases', '- Pour CHAQUE dossier : une ou deux phrases'),
    ('config_site', 'cle', 'llm_synthese_affaires_en_cours_prompt', 'llm_synthese_affaires_en_cours_prompt', 'valeur', "où elle en est, ce qu'elle attend et de qui.", "où il en est, ce qu'il attend et de qui."),
    ('config_site', 'cle', 'llm_synthese_affaires_en_cours_prompt', 'llm_synthese_affaires_en_cours_prompt', 'valeur', "syndical, l'auteur de l'affaire, un résident,", "syndical, l'auteur du dossier, un résident,"),
    ('config_site', 'cle', 'llm_reponse_courriel_prompt', 'llm_reponse_courriel_prompt', 'valeur', 'courriel sur une affaire de copropriété,', 'courriel sur un dossier de copropriété,'),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', "la synthèse d'une affaire close d'une copropriété,", "la synthèse d'un dossier clos d'une copropriété,"),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', "agi, comment l'affaire s'est conclue. Si elle a été annulée, dis pourquoi", "agi, comment le dossier s'est conclu. S'il a été annulé, dis pourquoi"),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', 'de temps elle a duré.', 'de temps il a duré.'),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', "aucun. Si l'affaire est passée par l'assemblée", "aucun. Si le dossier est passé par l'assemblée"),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', "- Si l'affaire a été rouverte, dis-le :", '- Si le dossier a été rouvert, dis-le :'),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', "ou compliqué l'affaire (attentes, relances", 'ou compliqué le dossier (attentes, relances'),
    ('config_site', 'cle', 'llm_synthese_affaire_prompt', 'llm_synthese_affaire_prompt', 'valeur', 'concrète pour la prochaine affaire du même', 'concrète pour le prochain dossier du même'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'formulaires (créer une affaire, répondre, voter,', 'formulaires (créer un dossier, répondre, voter,'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'pour eux&nbsp;: une affaire, avec votre', 'pour eux&nbsp;: un dossier, avec votre'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'courriel</strong> sur une affaire — sans', 'courriel</strong> sur un dossier — sans'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "quel dans l'affaire. Il en", 'quel dans le dossier. Il en'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "l'adresse des affaires&nbsp;: chaque message", "l'adresse des dossiers&nbsp;: chaque message"),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'auteur dans une affaire réservée au conseil', 'auteur dans un dossier réservé au conseil'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "la <strong>synthèse d'une affaire close</strong> du carnet", "la <strong>synthèse d'un dossier clos</strong> du carnet"),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "une fois l'affaire résolue ou annulée, son titre,", 'une fois le dossier résolu ou annulé, son titre,'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'deux autres affaires résolues sur le', 'deux autres dossiers résolus sur le'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'clôture de celles-ci, jamais leur', 'clôture de ceux-ci, jamais leur'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "autres lecteurs de l'affaire le voient.</p></li><li><p><strong>Acheminement", 'autres lecteurs du dossier le voient.</p></li><li><p><strong>Acheminement'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'commune — affaires et leur', 'commune — dossiers et leur'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "— ajoutée à l'affaire, refusée, écartée", '— ajoutée au dossier, refusée, écartée'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "correspondant connu qu'aucune affaire ne désigne&nbsp;:", "correspondant connu qu'aucun dossier ne désigne&nbsp;:"),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', '— dans une affaire ou à', '— dans un dossier ou à'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', "l'application l'ait renouvelé.</p></li><li><p><strong>Affaires (pannes, travaux,", "l'application l'ait renouvelé.</p></li><li><p><strong>Dossiers (pannes, travaux,"),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', ': quand une affaire est terminée, nous la gardons un', ': quand un dossier est terminé, nous le gardons un'),
    ('config_site', 'cle', 'politique_confidentialite', 'politique_confidentialite', 'valeur', 'Le texte de l’affaire reste. Les', 'Le texte du dossier reste. Les'),
    ('config_site', 'cle', 'llm_fusion_affaires_prompt', 'llm_fusion_affaires_prompt', 'valeur', 'FUSIONNER des affaires liées qui traitent', 'FUSIONNER des dossiers liés qui traitent'),
    ('config_site', 'cle', 'llm_fusion_affaires_prompt', 'llm_fusion_affaires_prompt', 'valeur', 'besoin : la plus ancienne absorbe les', 'besoin : le plus ancien absorbe les'),
    ('config_site', 'cle', 'llm_fusion_affaires_prompt', 'llm_fusion_affaires_prompt', 'valeur', 'commun à toutes les affaires, sans numéro', 'commun à tous les dossiers, sans numéro'),
    ('config_site', 'cle', 'llm_fusion_affaires_prompt', 'llm_fusion_affaires_prompt', 'valeur', 'que chaque affaire y apporte,', 'que chaque dossier y apporte,'),
    ('config_site', 'cle', 'llm_fusion_affaires_prompt', 'llm_fusion_affaires_prompt', 'valeur', "syndical, l'auteur de l'affaire, un résident,", "syndical, l'auteur du dossier, un résident,"),
    #  Les réglages d'une page enregistrés par l'admin (Admin › Présentation › Menu et pages,
    #  `page_config_<page>`, JSON) : enregistrer une page y fige ses libellés d'alors, que les
    #  défauts de `pages.ts` ne remplacent plus. Seuls les fragments restés tels quels changent.
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', '"titre":"Mes affaires"', '"titre":"Mes dossiers"'),
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', '"navLabel":"Affaires"', '"navLabel":"Dossiers"'),
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', 'conseil syndical et les affaires de la résidence', 'conseil syndical et les dossiers de la résidence'),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', 'Les affaires de la résidence se traitent depuis la page', 'Les dossiers de la résidence se traitent depuis la page'),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', '>Affaires</a>', '>Dossiers</a>'),
    #  …et les onglets que la page enregistrée emporte (`configDepuisPage`).
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', 'Les actualités et les affaires en cours.', 'Les actualités et les dossiers en cours.'),
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', 'Les affaires suivies, par état.', 'Les dossiers suivis, par état.'),
    ('config_site', 'cle', 'page_config_mes-demandes', 'page_config_mes-demandes', 'valeur', 'Les affaires closes et les actualités passées.', 'Les dossiers clos et les actualités passées.'),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', 'de l’état des affaires ouvertes aux', 'de l’état des dossiers ouverts aux'),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', 'Courriels affaires"', 'Courriels dossiers"'),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', "reçu à l'adresse des affaires", "reçu à l'adresse des dossiers"),
    ('config_site', 'cle', 'page_config_espace-cs', 'page_config_espace-cs', 'valeur', 'ajouté à une affaire, refusé', 'ajouté à un dossier, refusé'),
    ('faq_item', 'question', "Que voit le conseil syndical lorsqu'il traite mon affaire ?", "Que voit le conseil syndical lorsqu'il traite mon dossier ?", 'question', 'traite mon affaire ?', 'traite mon dossier ?'),
    ('faq_item', 'question', "Pourquoi mes anciennes affaires n'apparaissent plus dans la liste principale ?", "Pourquoi mes anciens dossiers n'apparaissent plus dans la liste principale ?", 'question', "Pourquoi mes anciennes affaires n'apparaissent plus", "Pourquoi mes anciens dossiers n'apparaissent plus"),
]


def jouer(conn, sens: str) -> int:
    """Applique les passages (`sens` = "aller" ou "retour") ; rend combien ont pris."""
    pris = 0
    liste = PASSAGES if sens == "aller" else list(reversed(PASSAGES))
    for table, cle, cle_avant, cle_apres, colonne, avant, apres in liste:
        if sens == "aller":
            pris += remplacer_passage(conn, table, {cle: cle_avant}, colonne, avant, apres)
        else:
            #  Au retour, une question déjà rendue à l'ancienne ne se retrouve que par elle.
            valeur = cle_apres if (table, colonne) == ("faq_item", "question") else cle_avant
            pris += remplacer_passage(conn, table, {cle: valeur}, colonne, apres, avant)
    return pris


def upgrade() -> None:
    jouer(op.get_bind(), "aller")


def downgrade() -> None:
    jouer(op.get_bind(), "retour")

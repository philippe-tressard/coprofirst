"""Ce que la politique dit de QUI LIT QUOI, et des personnes SANS COMPTE (#2917, #2957).

## 🔴 Pourquoi (audit du 23/11/2026)

La section « 4. Destinataires » disait, depuis la première version (07/09/2026) :
« Les données sont accessibles uniquement aux membres du conseil syndical et à
l'administrateur. » C'était faux, et sur une page publique : un résident lit le nom de
l'auteur d'une affaire, d'une annonce ou d'une réponse, l'annuaire du conseil syndical
et du syndic, l'annonce d'une arrivée ; un locataire lit les coordonnées de son
bailleur. Le test de la politique lisait l'autre moitié du paragraphe (« ni cédées »),
la CESSION, jamais l'ACCÈS.

La phrase dit désormais ce que l'API sert, rôle par rôle, sans changer aucun droit
(arbitrage par délégation de Philippe à la coordination, 23/11/2026 : « la politique dit
la vérité du code »). Un accès jugé excessif se traite par un ticket de sécurité, pas en
rétrécissant ce texte. Chaque accès nommé est lié
à son déclencheur dans le code par `test_politique_qui_lit_quoi.py`. Ce qu'elle promet
de NE PAS montrer — l'adresse et le téléphone d'un résident à un autre, hors les cas
nommés — vient de l'inventaire des routes du 23/11/2026 : aucun contrôle ne le tient
encore, et une route qui rendrait l'un ou l'autre la rendrait fausse.

⚠️ Comme le reste du gabarit : un choix d'ingénierie, pas un avis juridique ; modèle à
faire relire (`standards/14`).
"""

#: La phrase d'origine, recopiée littéralement : la migration la cherche dans le texte
#: servi, et le test de la politique refuse qu'elle revienne.
ACCES_ANCIEN = (
    "Les données sont accessibles uniquement aux membres du conseil syndical et à l'administrateur."
)

#: Ce qui la remplace : elle FERME le paragraphe ouvert par le titre, pose la liste, et
#: en rouvre un pour la suite de la section (accès technique de l'opérateur, cession).
QUI_LIT_QUOI = (
    "Chacun ne lit que ce que son rôle lui ouvre\xa0:</p><ul>"
    "<li><strong>le conseil syndical et l'administrateur</strong> accèdent aux données "
    "nécessaires à la gestion de la copropriété\xa0;</li>"
    "<li><strong>les autres comptes de la copropriété</strong> peuvent lire votre nom, et ce "
    "que vous publiez pour eux\xa0: un dossier, avec votre nom et votre bâtiment\xa0; une "
    "actualité, avec votre nom\xa0; une annonce, avec votre nom et votre adresse "
    "électronique, sauf si vous décochez cette option\xa0; une réponse ou un commentaire, "
    "avec votre nom, votre bâtiment et votre qualité (copropriétaire, locataire…)\xa0; un "
    "avis dont vous avez accepté la publication. Ils lisent aussi l'annonce de votre arrivée "
    "si elle est publiée (nom, bâtiment, étage s'il est renseigné, et le nom de l'occupant "
    "précédent), l'annuaire du conseil syndical (nom, bâtiment, étage, photo) et celui du "
    "syndic, avec ses coordonnées\xa0;</li>"
    "<li><strong>votre locataire</strong> lit votre nom, votre adresse électronique et votre "
    "téléphone\xa0; un copropriétaire qui enregistre un bail peut retrouver le compte d'un "
    "locataire par son nom ou par son adresse, dont il ne voit qu'une forme masquée\xa0;</li>"
    "<li><strong>une délégation</strong> fait lire à l'aidant ce que lit la personne "
    "aidée.</li></ul><p>Hors ces cas, votre adresse électronique et votre téléphone ne sont "
    "montrés à aucun autre résident."
)

#: Le message de bienvenue du conseil (#3935, migration 0400) : il annonce un locataire
#: même sans compte, et le conseil peut l'envoyer au groupe de messagerie. La phrase d'avant
#: reste dans `QUI_LIT_QUOI`, telle que la 0349 l'a posée : c'est elle que la 0400 remplace.
ANNONCE_ARRIVEE = (
    "Ils lisent aussi l'annonce de votre arrivée si elle est publiée (nom, bâtiment, étage "
    "s'il est renseigné, et le nom de l'occupant précédent), l'annuaire du conseil syndical"
)
ANNONCE_ARRIVEE_DU_CONSEIL = (
    "Ils lisent aussi l'annonce de votre arrivée si elle est publiée (nom, bâtiment, étage "
    "s'il est renseigné, et le nom de l'occupant précédent). Le conseil syndical peut la "
    "publier pour un nouveau locataire, même sans compte (nom et bâtiment seulement), et "
    "l'envoyer alors au groupe de messagerie de la résidence. Ils lisent encore l'annuaire "
    "du conseil syndical"
)
#: (phrase d'avant, phrase servie) : le message de bienvenue vaut pour tout arrivant, et il peut
#: s'y opposer (#4342, migration 0446). Texte accepté par Philippe le 29/12/2026.
BIENVENUE_AU_GROUPE = (
    "(nom et bâtiment seulement), et l'envoyer alors au groupe de messagerie de la résidence.",
    "(nom et bâtiment seulement). À votre arrivée, il peut aussi envoyer un message de "
    "bienvenue au groupe de messagerie de la résidence (nom et bâtiment seulement), sauf si "
    "vous lui demandez de ne pas le faire.",
)
QUI_LIT_QUOI_BIENVENUE = QUI_LIT_QUOI.replace(
    ANNONCE_ARRIVEE, ANNONCE_ARRIVEE_DU_CONSEIL.replace(*BIENVENUE_AU_GROUPE)
)

#: Les personnes dont le site garde l'identité SANS qu'elles aient de compte (#2957) :
#: le locataire saisi par son bailleur (`models/bailleur.LocationBail.locataire_*`), les
#: membres du syndic (`models/gouvernance.MembreSyndic`) et les contacts des prestataires
#: (`models/prestataires.Prestataire.contacts_json`). Puce de « 2. Données collectées ».
PERSONNES_SANS_COMPTE = (
    "<li><strong>Personnes sans compte\xa0:</strong> un copropriétaire bailleur peut "
    "enregistrer l'identité de son locataire (nom, prénom, adresse électronique, téléphone) "
    "pour un bail, que ce locataire ait un compte ou non\xa0; l'administration de la "
    "copropriété tient les coordonnées des membres du syndic et des contacts des "
    "prestataires. Ces personnes ont les mêmes droits que les titulaires d'un compte "
    "(point\xa06).</li>"
)

#: La conservation d'un bail, telle que le code la pratique : aucune purge à la fin du
#: bail ; il part avec le compte du bailleur (`utils/suppression_compte`, étape 10). La
#: suppression du compte du LOCATAIRE ne retire que son rattachement : l'identité saisie
#: par le bailleur reste au bail. Écrire une durée de fin de bail exigerait d'abord la
#: purge qui l'applique (`standards/14` §1 : une durée sans purge est fictive).
CONSERVATION_BAUX = (
    "<li>Baux enregistrés par un bailleur, avec l'identité du locataire qu'il y a saisie\xa0: "
    "conservés tant que le compte du bailleur existe, et supprimés avec lui.</li>"
)


#: Les mêmes puces depuis le locataire arrivant que saisit le conseil (#3778, migration
#: 0379) : le conseil enregistre lui aussi l'identité d'un locataire sans compte, son
#: inscription l'efface (aucun bail rattaché n'en gardait en production le 20/12/2026,
#: compté sur l'actif), et un bail peut n'avoir aucun bailleur inscrit. Les deux
#: précédentes restent, telles que la 0349 les a posées : c'est elles que la 0379
#: remplace, et la 0349 ne change pas.
PERSONNES_SANS_COMPTE_ARRIVANT = (
    "<li><strong>Personnes sans compte\xa0:</strong> un copropriétaire bailleur, ou le "
    "conseil syndical à l'arrivée d'un locataire, peut enregistrer l'identité de ce "
    "locataire (nom, prénom, adresse électronique, téléphone) pour un bail, que ce "
    "locataire ait un compte ou non\xa0; quand il s'inscrit, son compte remplace "
    "l'identité saisie, qui est effacée. L'administration de la copropriété tient les "
    "coordonnées des membres du syndic et des contacts des prestataires. Ces personnes "
    "ont les mêmes droits que les titulaires d'un compte (point\xa06).</li>"
)
#: #3804 : un point du conseil garde ses intervenants extérieurs (`models/points_conseil`,
#: `PresentPoint`, nature « invité ») — prénom, nom, entreprise, fonction, téléphone,
#: courriel —, saisis par le conseil. La puce les nomme ; leur durée est #3803.
SYNDIC_ET_PRESTATAIRES = (
    "L'administration de la copropriété tient les coordonnées des membres du syndic et des "
    "contacts des prestataires."
)
SYNDIC_PRESTATAIRES_ET_INTERVENANTS = SYNDIC_ET_PRESTATAIRES.removesuffix(".") + (
    ", et le conseil syndical celles des <strong>intervenants extérieurs</strong> présents à "
    "un point du conseil (prénom, nom, entreprise, fonction et, s'ils sont donnés, téléphone "
    "et adresse électronique)."
)
PERSONNES_SANS_COMPTE_POINTS = PERSONNES_SANS_COMPTE_ARRIVANT.replace(
    SYNDIC_ET_PRESTATAIRES, SYNDIC_PRESTATAIRES_ET_INTERVENANTS
)
CONSERVATION_BAUX_ARRIVANT = (
    "<li>Baux enregistrés par un bailleur, avec l'identité du locataire qu'il y a saisie\xa0: "
    "conservés tant que le compte du bailleur existe, et supprimés avec lui. Un bail que le "
    "conseil syndical enregistre pour un lot dont le copropriétaire n'a pas de compte est "
    "conservé jusqu'à ce que ce copropriétaire le reprenne en s'inscrivant, ou que le "
    "conseil le supprime.</li>"
)


#: La fin du bail (#3778, arbitré le 21/12/2026, migration 0384) : le courriel et le
#: téléphone saisis s'effacent, le nom reste (`utils/locataire_du_bail.effacer_contact`,
#: rattrapage des baux déjà terminés par la 0383). La précédente reste, telle que la 0379
#: l'a posée : c'est elle que la 0384 remplace.
CONSERVATION_BAUX_FIN = (
    "<li>Baux enregistrés par un bailleur, avec l'identité du locataire qu'il y a saisie\xa0: "
    "conservés tant que le compte du bailleur existe, et supprimés avec lui. À la fin du "
    "bail, l'adresse électronique et le téléphone saisis sont effacés\xa0; le nom et le "
    "prénom restent, pour l'historique du lot. Un bail que le conseil syndical enregistre "
    "pour un lot dont le copropriétaire n'a pas de compte est conservé jusqu'à ce que ce "
    "copropriétaire le reprenne en s'inscrivant, ou que le conseil le supprime.</li>"
)


#: L'historique des gestes faits sur un bail (#3974, arbitré le 23/12/2026), tel que la 0407
#: l'a posé : c'est elle que la 0414 remplace par `CONSERVATION_HISTORIQUE_LOCATIONS`.
CONSERVATION_HISTORIQUE_BAUX = (
    "<li>Historique des baux\xa0: chaque geste fait sur un bail (création, correction, fin, "
    "suppression, objets et badges remis ou rendus) est conservé avec son auteur et sa date, "
    "comme preuve en cas de litige. Le nom, l'adresse électronique, le téléphone et les notes "
    "saisis n'y sont pas recopiés. Le bailleur, le conseil syndical et le locataire du bail "
    "peuvent le lire. Il est effacé trois ans après la fin du bail ou sa suppression, ou après "
    "le dernier geste enregistré s'il est plus tardif\xa0; supprimer le bail ou le compte du "
    "bailleur ne l'efface pas avant. Le nom d'un auteur en disparaît avec son compte.</li>"
)

#: Le même, avec le lot rendu par son locataire et le commentaire (#4055, arbitré le
#: 25/12/2026) : qui le lit, et la durée que `utils/purge_historique_bail` applique.
CONSERVATION_HISTORIQUE_LOCATIONS = (
    "<li>Historique des baux et des lots loués\xa0: chaque geste (création, correction, fin, "
    "suppression, lot rendu par le locataire ou retiré par le bailleur, objets et badges remis "
    "ou rendus) est conservé avec son auteur et sa date, comme preuve en cas de litige. Le nom, "
    "l'adresse électronique, le téléphone et les notes saisis n'y sont pas recopiés. Le "
    "locataire, le bailleur et le conseil syndical peuvent y ajouter un commentaire, daté, qui "
    "ne se modifie pas. Le bailleur, le conseil syndical et le locataire concerné peuvent lire "
    "l'ensemble. Il est effacé trois ans après la fin du bail ou sa suppression, ou après le "
    "dernier geste enregistré s'il est plus tardif\xa0; pour un lot loué sans bail, trois ans "
    "après le geste. Supprimer le bail ou un compte ne l'efface pas avant, commentaires "
    "compris\xa0; le nom d'un auteur en disparaît avec son compte.</li>"
)

#: L'anglais des trois puces d'aujourd'hui, lu par `contenus_legaux_en` : à côté du français
#: qu'il traduit, pour qu'une retouche de l'un montre l'autre (#3303).
#: Où l'acheteur d'un lot se nomme, comme en français (#4129).
LEURS_DROITS_EN = "These people have the same rights"
PERSONNES_SANS_COMPTE_EN = (
    "<li><strong>People without an account:</strong> a landlord co-owner, or the co-owners' "
    "council when a tenant moves in, may record the identity of that tenant (surname, first "
    "name, e-mail address, telephone) for a lease, whether or not that tenant has an account; "
    "when the tenant signs up, their account replaces the identity entered, which is erased. "
    "The administration of the co-owned building (copropriété) keeps the contact details of the "
    "members of the managing agent's team and of the contractors' contacts, and the co-owners' "
    "council those of the "
    "<strong>outside participants</strong> present at a meeting of the co-owners' council (first "
    "name, surname, company, position and, if given, telephone "
    "and e-mail address). These people have the same rights as account holders (point\xa06).</li>"
)
CONSERVATION_BAUX_EN = (
    "<li>Leases recorded by a landlord, with the tenant's identity entered in them: kept as "
    "long as the landlord's account exists, and deleted with it. At the end of the lease, the "
    "e-mail address and telephone entered are erased; the surname and first name remain, for "
    "the unit's history. A lease that the co-owners' council records for a unit whose co-owner "
    "has no account is kept until that co-owner takes it over by signing up, or until the "
    "co-owners' council deletes it.</li>"
)
CONSERVATION_HISTORIQUE_LOCATIONS_EN = (
    "<li>History of leases and rented units: each action (creation, correction, end, deletion, "
    "unit returned by the tenant or withdrawn by the landlord, items and access fobs handed "
    "over or returned) is kept with its author and date, as evidence in case of a dispute. The "
    "name, e-mail address, telephone and notes entered are not copied into it. The tenant, the "
    "landlord and the co-owners' council may add a dated comment to it, which cannot be "
    "changed. The landlord, the co-owners' council and the tenant concerned may read all of it. "
    "It is erased three years after the end of the lease or its deletion, or after the last "
    "action recorded if that is later; for a unit rented without a lease, three years after the "
    "action. Deleting the lease or an account does not erase it any earlier, comments included; "
    "an author's name disappears from it with their account.</li>"
)


__all__ = [
    "ANNONCE_ARRIVEE",
    "ANNONCE_ARRIVEE_DU_CONSEIL",
    "BIENVENUE_AU_GROUPE",
    "QUI_LIT_QUOI_BIENVENUE",
    "ACCES_ANCIEN",
    "CONSERVATION_BAUX",
    "CONSERVATION_BAUX_ARRIVANT",
    "CONSERVATION_BAUX_EN",
    "CONSERVATION_BAUX_FIN",
    "CONSERVATION_HISTORIQUE_BAUX",
    "CONSERVATION_HISTORIQUE_LOCATIONS",
    "CONSERVATION_HISTORIQUE_LOCATIONS_EN",
    "LEURS_DROITS_EN",
    "PERSONNES_SANS_COMPTE",
    "PERSONNES_SANS_COMPTE_ARRIVANT",
    "PERSONNES_SANS_COMPTE_EN",
    "PERSONNES_SANS_COMPTE_POINTS",
    "SYNDIC_ET_PRESTATAIRES",
    "SYNDIC_PRESTATAIRES_ET_INTERVENANTS",
    "QUI_LIT_QUOI",
]

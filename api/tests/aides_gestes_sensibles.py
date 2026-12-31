"""Les gestes sensibles : chaque fonction de `app/` qui écrit au journal de sécurité.

## Pourquoi une table ici (#2941, audit du 23/11/2026)

`GESTES_SENSIBLES` vivait dans `test_journal_securite.py`, tenue à la main : 24
entrées quand 41 fonctions de `app/` appelaient `journaliser_securite`. Retirer
l'appel de `routers/montres.py` ou de `routers/ecrans.py` laissait le test vert.
La table est désormais confrontée, dans les deux sens, à ce que le code ÉMET
(`test_journal_securite.test_les_emettrices_sont_exactement_les_gestes_declares`) :
toute émettrice y figure avec sa raison, toute entrée émet.

Sortie du fichier de tests pour qu'il reste sous 500 lignes (`standards/02` §6).
Un module d'aide, pas un `test_*.py` : `test_aides_de_tests_source_unique.py`
refuse l'import depuis un autre fichier de tests.

Chaque raison dit ce que la ligne permet de savoir APRÈS COUP.
"""

#: (fichier relatif à `app/`, fonction) → ce que la ligne permet de savoir après coup.
GESTES_SENSIBLES = {
    ("utils/courriel_delegation.py", "apres_ecriture"): "un signataire admis pour le domaine "
    "d'un autre (#2554) — un tiers de plus à qui l'on confie l'authenticité des réponses",
    ("utils/acces_gestes.py", "journaliser_acces"): "ce qu'un badge ouvre, posé ou "
    "changé par le conseil — une porte physique (#2217) ; la dérivation ne fait que proposer",
    ("routers/auth.py", "login"): "une connexion refusée — sans elle, une attaque "
    "par force brute est freinée par le rate limit mais jamais signalée",
    ("routers/auth_mot_de_passe.py", "change_password"): "un mot de passe changé par son porteur",
    ("routers/auth_mot_de_passe.py", "reset_password"): "un mot de passe réinitialisé "
    "par jeton — le chemin qu'emprunterait quelqu'un qui a pris la boîte mail",
    ("routers/admin/utilisateurs.py", "ajouter_role"): "une élévation de rôle : c'est "
    "le geste qui donne des droits, et rien ne nommait l'admin qui l'a fait",
    ("routers/admin/utilisateurs.py", "retirer_role"): "un retrait de rôle",
    ("utils/roles_du_statut.py", "changer_statut"): "les rôles qu'un changement de statut "
    "ajoute ou retire — la fiche de l'administrateur et la demande approuvée (claude-config#603)",
    ("routers/admin/utilisateurs.py", "ban_communaute"): "un bannissement",
    ("routers/auth.py", "refresh"): "un jeton de rafraîchissement rejoué — le seul "
    "signal d'un vol de session, et toutes les sessions du compte viennent de fermer",
    ("routers/auth.py", "logout"): "une session fermée par son porteur, jetons d'accès "
    "compris (23/11/2026) — la ligne qui date la fin d'une session",
    ("auth/appartenance.py", "exiger_lot_du_bailleur"): "un bail demandé sur le lot "
    "d'un autre — l'écran ne le propose pas, la requête a été forgée (#1535)",
    #  Le cycle de vie d'un compte (#1548, audit du 02/10/2026) : #1040 avait posé
    #  la porte, la liste s'arrêtait aux mots de passe et aux rôles.
    ("auth/appartenance.py", "exiger_lots_proposes_au_locataire"): "un locataire qui "
    "se dit locataire d'un lot qu'on ne lui proposait pas — requête forgée",
    ("utils/rattachement_locataire.py", "rattacher_lots_declares"): "un locataire "
    "rattaché sur sa seule déclaration : il reçoit les badges du lot",
    ("routers/admin/comptes.py", "traiter_compte"): "un compte validé ou refusé — "
    "le geste qui OUVRE l'accès, fait par le conseil syndical",
    ("routers/admin/utilisateurs.py", "modifier_utilisateur"): "un compte désactivé ou "
    "réactivé par l'administration",
    ("utils/depart_compte/fermeture.py", "fermer_apres_depart"): "le compte d'une personne "
    "partie (#4132), fermé trente jours après par la tâche, sans acteur, ou avant par le conseil",
    ("routers/admin/utilisateurs.py", "supprimer_utilisateur"): "un compte effacé "
    "définitivement — après lui, il ne reste QUE cette ligne pour dire qui l'a fait",
    ("utils/restes_comptes_supprimes.py", "rattraper"): "le rattrapage des identifiants et "
    "des fichiers laissés par les comptes supprimés avant #3805 (#3832) — à blanc ou "
    "appliqué : la seule trace de ce qui a été effacé, et quand",
    ("utils/effacements.py", "rejouer_effacements"): "le rejeu, sur le nœud qui prend la "
    "main, des fichiers effacés sur l'autre (#3878) — à blanc ou armé : la seule trace de "
    "ce qui a été effacé du volume du pair, et quand",
    ("utils/nettoyage_images.py", "lancer_le_nettoyage"): "le départ d'un passage sur les "
    "images stockées (#4159), à blanc ou appliqué : ce qui reste quand un redémarrage le coupe",
    ("utils/nettoyage_images.py", "_traiter"): "le retrait des métadonnées des "
    "images stockées avant la v4.36.0 — à blanc ou appliqué : la seule trace de ce qui a été "
    "réécrit, et quand",
    ("utils/rangement_racine.py", "ranger_la_racine"): "le retrait des copies restées à la "
    "racine du volume (#4142) — à blanc ou appliqué : la seule trace de ce qui a été effacé, "
    "et quand",
    ("utils/fichiers_non_rattaches.py", "relever_chaque_nuit"): "le relevé de la nuit des "
    "fichiers envoyés que rien ne cite : la liste se relit avant tout effacement",
    ("utils/effacement_non_rattaches.py", "_effacer_un"): "un fichier envoyé que rien ne cite, "
    "effacé : la seule trace de ce qui est parti, et quand",
    ("utils/effacement_non_rattaches.py", "effacer"): "le bilan de cet effacement, et ce qui "
    "l'a arrêté",
    ("routers/delegations.py", "create_delegation"): "une délégation créée : un "
    "tiers va lire au nom d'un résident",
    ("routers/delegations.py", "accepter_delegation"): "une délégation acceptée — "
    "c'est à cet instant que la lecture au nom d'autrui commence",
    ("utils/revocation_delegation.py", "revoquer"): "une délégation révoquée",
    ("utils/verification_adresse.py", "demander_changement_adresse"): "un changement "
    "d'adresse demandé, par le titulaire ou l'administrateur — le premier geste d'un "
    "détournement de compte, que rien ne traçait (#1549)",
    ("utils/verification_adresse.py", "_confirmer_changement"): "une nouvelle adresse "
    "confirmée : c'est désormais elle qui reçoit le mot de passe oublié (#1549)",
    #  La purge des comptes inactifs (#1580) : personne n'agit, le planificateur
    #  efface. Après lui, il ne reste QUE cette ligne pour dire qu'un compte a
    #  existé et pourquoi il n'est plus là.
    ("utils/purge_comptes/tache.py", "_supprimer"): "un compte effacé par la purge "
    "des comptes inactifs, sans acteur humain",
    ("utils/purge_comptes/tache.py", "_avertir"): "l'avertissement qui ouvre le délai "
    "de trente jours avant l'effacement",
    ("utils/purge_comptes/tache.py", "_signaler"): "un compte d'administration inactif "
    "épargné par la purge, et signalé — dormant, il reste une porte ouverte (#1580)",
    ("utils/purge_comptes/tache.py", "_supprimer_ferme"): "un compte fermé effacé à "
    "l'échéance de sa fermeture (#1822), sans acteur humain — il n'en reste que cette ligne",
    ("utils/fusion_conciliation.py", "appliquer"): "une fusion conciliée : la principale "
    "change de lecteurs et des personnes liront ce qu'elles ne lisaient pas",
    #  Les émettrices que la liste tenue à la main avait laissées dehors — relevées
    #  par l'audit du 23/11/2026 (#2941), quand la liste s'est dérivée du code.
    ("auth/cle_maintenance.py", "exiger_cle_maintenance"): "la fausse clé de maintenance "
    "présentée (#2365) — qui la présente l'a prise dans le faux `.env.bak` ; S6 en fait un FAIL",
    ("routers/ecrans.py", "interroger_appairage"): "la TV qui retire son jeton — l'instant "
    "où l'appareil commence à lire ce que voit le compte (#3182)",
    ("routers/montres.py", "emettre_montre"): "une montre reliée au compte (#2771) : un "
    "jeton de plus qui lit la cloche hors du téléphone, sans biométrie",
    ("routers/montres.py", "retirer_montre"): "une montre retirée par son porteur — la "
    "fin de la fenêtre qu'ouvrait la ligne `montre_reliee`",
    ("routers/televisions.py", "appairer_television"): "la TV d'un compte appairée depuis "
    "son profil (#3182) : un appareil de plus lira ce que le compte voit, devant qui passe "
    "dans la pièce — la ligne nomme le compte qui l'a admise",
    ("routers/televisions.py", "retirer_television"): "une TV retirée par son compte — la "
    "fin de la fenêtre qu'ouvrait la ligne `television_appairee`",
    ("auth/passkeys.py", "enregistrer"): "une passkey ajoutée au compte (#3775) : un moyen "
    "DURABLE d'entrer, posé depuis une session — c'est ce que poserait d'abord qui l'a prise",
    ("auth/passkeys.py", "retirer"): "une passkey retirée par son titulaire, et le nombre de "
    "sessions fermées avec elle — la fin de la fenêtre qu'ouvrait `passkey_ajoutee`",
    ("auth/passkeys.py", "_refuser"): "une connexion par passkey refusée (#3775) : passkey "
    "inconnue, défi échu ou rejoué, signature fausse — le pendant du mot de passe faux",
    ("auth/identites_externes.py", "lier"): "Google ou Apple lié au compte (#3775) : un moyen "
    "DURABLE d'entrer, comme une passkey",
    ("auth/identites_externes.py", "retirer"): "ce lien retiré par son titulaire, et le nombre "
    "de sessions fermées avec lui",
    ("auth/identites_externes.py", "_refuser"): "un retour de Google ou d'Apple refusé (#3775) : "
    "tentative inconnue, échue ou d'un autre onglet, jeton d'identité qui ne prouve rien",
    ("auth/remise_app.py", "_refuser"): "un code d'app inconnu, échu, sans son secret ou d'un "
    "compte changé depuis (#3905) — la réponse ne dit pas lequel, la ligne si",
    ("auth/remise_app.py", "_refuser_un_code_deja_servi"): "un code d'app présenté deux fois "
    "(#3905) : un vol probable, la session qu'il avait ouverte est fermée",
    ("auth/preuve_identite.py", "exiger_preuve"): "le mot de passe redemandé à qui est déjà "
    "connecté (mot de passe ou adresse à changer, passkey à ajouter, suppression demandée), et "
    "faux ou absent — quelqu'un tient la session sans le secret (#3775)",
    (
        "auth/preuve_identite.py",
        "exiger_preuve_du_site",
    ): "un rôle d'administration demandé sans le "
    "mot de passe attendu : la session est ouverte, son titulaire n'a rien prouvé (#4231)",
    (
        "auth/moyens_d_entree.py",
        "repondre",
    ): "ce que la personne garde et retire de ses passkeys et "
    "de ses liens après une réinitialisation (#4231)",
    ("auth/passkey_admin.py", "exiger_passkey_a_la_connexion"): "le mot de passe seul présenté "
    "par un administrateur qui doit entrer par sa passkey (#3775, lot 1b) : refusé",
    ("auth/passkey_admin.py", "fermer_les_sessions_sans_passkey"): "les sessions ouvertes par le "
    "mot de passe seul, fermées quand la passkey devient exigée",
    ("auth/passkey_admin.py", "servir_secours"): "le lien de secours servi : toutes les "
    "passkeys de l'administrateur retirées et ses sessions fermées (#3775, lot 1b)",
    ("routers/auth_passkeys.py", "demander_le_lien_de_secours"): "le lien de secours demandé "
    "sur la preuve du mot de passe, envoyé — ou refusé, le mot de passe étant faux (#3775)",
    ("utils/demande_suppression.py", "deposer_demande"): "la suppression de son compte "
    "demandée (#2699), ou refusée sur un mot de passe faux — sur un compte volé, le premier "
    "geste pour effacer ses traces",
    ("utils/demande_suppression.py", "retirer"): "une demande de suppression retirée par la "
    "personne : le délai de traitement ne court plus",
    ("utils/demande_suppression.py", "_effacer"): "le compte effacé, par son titulaire ou "
    "par l'administration — après lui, il ne reste QUE cette ligne pour dire qui l'a fait",
    ("utils/points_conseil_validation.py", "valider_par_present"): "un compte rendu de "
    "point CS / Syndic validé par le lien d'un présent, sans compte — le jeton seul l'identifie",
    ("utils/points_conseil_validation.py", "valider_point"): "un compte rendu qui fait foi "
    "par la main du conseil : il change l'état des affaires abordées (#2082)",
    ("utils/points_conseil_validation.py", "valider_pour"): "l'administrateur qui valide AU "
    "NOM d'un présent (#2082) — un geste pour autrui, qui doit se relire",
    ("utils/points_conseil_validation.py", "auto_valider"): "un compte rendu validé d'office "
    "au bout de sept jours (#2042), sans acteur — ses textes deviennent lisibles à l'affaire",
    ("routers/bailleur/arrivants.py", "enregistrer_arrivant"): "le conseil saisit le "
    "locataire arrivant d'un lot (#3778) : les coordonnées d'une personne sans compte, "
    "saisies par un tiers, et le bail qu'il remplace terminé",
    ("routers/admin/arrivants.py", "accueil_arrivant"): "le conseil envoie au groupe de la "
    "résidence le nom d'un arrivant (#4342) : l'annonce porte ce nom, jamais celui de qui l'a "
    "envoyée",
    ("routers/bailleur/bienvenue.py", "publier_bienvenue"): "le conseil publie le nom d'un "
    "locataire à toute la résidence, et peut l'envoyer au groupe (#3935) : l'annonce d'un "
    "locataire inscrit porte son nom à lui, jamais celui de qui l'a publiée",
    ("routers/acces/demandes.py", "supprimer"): "la demande de badge d'une personne sans compte, "
    "effacée à sa demande par l'administrateur (#4404) : rien d'autre ne dit qu'elle a existé",
    ("utils/bailleur_du_lot.py", "adopter_baux_sans_bailleur"): "un copropriétaire devient "
    "le bailleur d'un bail saisi par le conseil (#3778) : les badges lui reviendront",
    ("utils/bailleur_du_lot.py", "liberer_les_baux"): "un compte dont le lien au lot est retiré "
    "n'en est plus le bailleur : il ne lit ni ne modifie plus ses baux",
    ("routers/admin/comptes.py", "_journaliser_les_lots"): "le conseil confirme que les lots du "
    "fichier au seul nom de famille d'un compte sont les siens : il les reçoit",
    ("routers/admin/arrivees.py", "confirmer_societe"): "le conseil confirme que la société "
    "déclarée par un compte est celle du fichier (#4130) : il en reçoit les lots",
    ("utils/vente_geste.py", "enregistrer"): "la vente d'un lot (#4129) : le vendeur perd ses "
    "accès, l'acheteur les reçoit, un compte peut changer de profil",
    ("utils/vente_annulation.py", "annuler"): "la vente annulée : les mêmes accès reviennent",
    ("utils/vente_acheteurs.py", "corriger_le_nom"): "le nom d'un acheteur sans compte (#4129), "
    "corrigé ou effacé à sa demande : la ligne prouve que son droit a été exercé",
    ("utils/vente_acheteurs.py", "_donner_les_lots"): "l'acheteur que le conseil a noté sans "
    "compte (#4129) devient copropriétaire de ses lots, reconnu à son inscription ou confirmé "
    "par le conseil : il en a les accès",
    ("utils/second_locataire/gestes.py", "meme_foyer"): "un second locataire reconnu du même foyer "
    "(#4323) : il reçoit le lot et les badges qui restent",
    ("utils/second_locataire/gestes.py", "depart"): "le conseil enregistre le départ d'un "
    "locataire remplacé (#4323) : il perd son lot et ses badges, l'autre les reçoit",
    ("utils/locataire_du_bail.py", "rattacher_aux_baux_saisis"): "un locataire inscrit "
    "rattaché au bail que le conseil a saisi à son nom (#3778) : il en garde les badges",
    ("utils/rattachement_bailleur.py", "rattacher_au_bailleur"): "un locataire rattaché "
    "d'office au bail ou au logement de son bailleur, par le seul nom (#1136) : il en "
    "reçoit les badges",
    ("utils/rattachement_locataire.py", "remettre_badges_manquants"): "les badges d'un lot "
    "remis à un locataire par le rattrapage de l'appariement (#2267) — une porte physique "
    "qui change de main",
    ("routers/admin/export_copropriete.py", "_lancer"): "l'export complet de la "
    "copropriété (#1749) — comptes, adresses et fichiers dans une archive ; la ligne dit "
    "quel administrateur l'a fait écrire (#2941)",
}

"""Ce que l'assistant reçoit : les phrases rendues exactes (#3303), et l'entrée en anglais.

Deux phrases servies étaient fausses :
- « jamais le nom … de la personne qu'elle concerne » : la question au règlement part telle
  qu'elle est écrite (`question_reglement.format.construire_message`), et rien n'y masque un
  nom — les noms protégés ne masquent que les citations AFFICHÉES ;
- « Trois transmissions sont automatiques » : la tâche `transcription_pv` en est une quatrième.

Les phrases d'avant restent dans leurs modules, FIGÉES : des migrations livrées s'y ancrent.
La 0426 les remplace dans le texte servi.

« Les personnes désignées par leur rôle » ne vaut que pour l'AUTEUR de chaque texte et, depuis
#4137, pour la ligne « Mail reçu de … » (`synthese_affaire/correspondants`). Les textes partent
tels quels, y compris ceux que le site écrit avec un nom (`ticket_arrivant.corps_demarches`,
« Saisi pour »), et la synthèse nomme les prestataires. Tout dossier clos y passe, sauf un bug
(`synthese_affaire/production.peut_etre_produite`), confidentiel ou réservé compris.

⚠️ **Projet, à faire relire**, comme les autres rubriques (`standards/14`).
"""

from app.utils.question_reglement.transcription import AGE_MAX_AUTO

#: La marque à compléter reste en français : elle s'adresse à l'administrateur (#3303).
A_RENSEIGNER_EN = "<strong>À RENSEIGNER</strong>"

NOM_JAMAIS_TRANSMIS = (
    "sont transmis, jamais le nom de qui la pose ni de la personne qu'elle concerne."
)
QUESTION_TELLE_QUELLE = (
    "sont transmis. Le nom de qui la pose n'y est pas joint\xa0; la question, elle, part "
    "exactement comme elle est écrite\xa0: n'y mettez ni nom ni autre donnée personnelle."
)

#: « La seconde » n'en suppose que deux.
SECONDE = " La seconde\xa0: la <strong>synthèse"
DEUXIEME = " La deuxième\xa0: la <strong>synthèse"

TROIS_AUTOMATIQUES = "Trois transmissions sont automatiques"
QUATRE_AUTOMATIQUES = "Quatre transmissions sont automatiques"

#: La suite de `CAPTURES_BUG`, dans la même entrée.
PV_AUTOMATIQUE = (
    " La quatrième\xa0: un <strong>procès-verbal d'assemblée générale</strong> déposé "
    f"depuis moins de {AGE_MAX_AUTO.days}\xa0jours et pas encore transcrit est transmis "
    "en entier, noms compris s'il en porte, pour "
    "en transcrire les résolutions."
)

_TELS_QUELS = (
    "tels quels, noms compris s'ils en portent, y compris ceux que le site rédige (l'arrivée "
    "d'un résident, par exemple)\xa0; seule change la ligne «\xa0Mail reçu de …\xa0», en tête d'un "
    "courriel\xa0: un rôle y remplace chaque nom"
)
_PAR_SON_ROLE = "l'auteur de chaque texte étant désigné par son rôle"
_MEME_RESERVE = "même confidentiel ou réservé au conseil syndical"
_LU_ENSUITE = "avant que les autres lecteurs du dossier le voient."

#: (servi, exact) dans `RESUME_ET_FUSION`.
RESUME_EXACT = (
    (
        "chaque dossier concerné est transmis",
        f"chaque dossier concerné, {_MEME_RESERVE}, est transmis",
    ),
    (
        "les personnes désignées par leur rôle, sans les messages",
        f"{_PAR_SON_ROLE}, sans les messages",
    ),
    ("le texte des messages l'est tel qu'il a été écrit", f"les textes partent {_TELS_QUELS}"),
)
#: (servi, exact) dans `SYNTHESE_AFFAIRE_CLOSE`.
SYNTHESE_EXACTE = (
    (
        " d'un dossier clos</strong> du carnet d'entretien — une fois",
        f" d'un dossier clos</strong>, {_MEME_RESERVE}, sauf un «\xa0Bug\xa0» — une fois",
    ),
    (
        "ni les notes internes, les personnes désignées par leur rôle",
        f"ni les notes internes, {_PAR_SON_ROLE}",
    ),
    (
        _LU_ENSUITE,
        f"{_LU_ENSUITE} Les textes partent {_TELS_QUELS}. Les prestataires du dossier sont nommés.",
    ),
)


def rendre_exact(texte: str, paires: tuple[tuple[str, str], ...]) -> str:
    """La phrase figée, chacun de ses passages remplacé par le sien."""
    for servi, exact in paires:
        texte = texte.replace(servi, exact)
    return texte


ASSISTANT_EN = (
    "<li><strong>Writing assistant (language model)</strong> — when a member of the "
    "co-owners' council asks for a rewording or for the summary of a contract, the text "
    "concerned — and, for a contract, the <strong>content of the attached documents</strong> "
    f"— is sent to the configured language model service. {A_RENSEIGNER_EN}: which one, and from which "
    "country it operates. When a <strong>question about the co-ownership rules</strong> "
    "(règlement de copropriété) is asked — by a member of the co-owners' council, or by a "
    "co-owner if the administrator allows it —, the question and the full text of the "
    "co-ownership rules uploaded by the administrator — which may name the parties to "
    "notarial deeds — are sent. The name of the person asking is not attached; the question "
    "itself is sent exactly as it is written: do not put anyone's name or any other personal "
    "data in it. The question and its answer remain in the application with the name of their"
    " author, readable only by that author, the co-owners' council and the administrator; "
    "they enter the FAQ only once reviewed by the co-owners' council, without an author, and,"
    " when their author's account is deleted, they are kept without a name. To protect the "
    "people named in the deeds, the administrator may enter their names in the list of "
    "<strong>protected names</strong>: a quotation from the co-ownership rules shows these "
    "names to the administration only. This list is readable by the administration only, is "
    "sent to no service, and is kept, like the text of the co-ownership rules, until the "
    "administrator changes or clears it. The <strong>general meeting decisions</strong> "
    "(assemblée générale) validated by the administrator — the resolutions alone, without the"
    " attendance sheet or the names of the voters — are sent with the co-ownership rules. To "
    "obtain them, the administrator may have the assistant <strong>transcribe the minutes of "
    "a general meeting</strong> (procès-verbal), automatically for recent minutes: the "
    "minutes are then sent in full, names included if they contain any, and their "
    "transcription is used to answer questions only once reviewed and validated by the "
    "administrator. The same text of the co-ownership rules is sent when the co-owners' "
    "council or the administrator asks the assistant to <strong>read the schedule of units "
    "(état descriptif de division)</strong> to fill in the units workshop — without the name "
    "of the person asking; the resulting table (units, type, level, co-ownership shares) "
    "enters the property records only once reviewed and applied by them. When the co-owners' "
    "council or the administrator asks the assistant to <strong>summarise the open "
    "cases</strong>, or to propose the title and description of a <strong>merger of related "
    "cases</strong>, each case concerned, even one that is confidential or reserved for the "
    "co-owners' council, is sent — number, category, scope, title, dates, status, description"
    " and dated thread of its follow-ups and messages, and, for a merger, the names of the "
    "attachments —, the author of each text being referred to by their role, without the "
    "messages reserved for the co-owners' council or the content of the attachments; the "
    "texts are sent as they are, names included if they contain any, including those the site"
    " writes (a resident's arrival, for example); only the line “Mail reçu de …” (“E-mail "
    "received from …”) at the top of an e-mail changes: a role replaces each name there. The "
    "summary is shown under the case's title, in the co-owners' council's report and in the "
    "reminder e-mail to the managing agent; the proposed merger is reviewed before it is "
    "confirmed. Nothing is sent if the assistant is disabled. Four transmissions are "
    "automatic, each only if the administration enables its use. The first: the <strong>reply"
    " received by e-mail</strong> on a case — without the message it quotes — is sent to "
    "remove the signature, the legal notices and the blank lines; the text received is kept "
    "as is in the case. The same applies to <strong>forwarded e-mails</strong> sent by a "
    "member of the co-owners' council to the e-mail address for cases: each message of the "
    "thread is sent separately, then filed with its author's name, address and date in a case"
    " reserved for the co-owners' council. The second: the <strong>summary of a closed "
    "case</strong>, even one that is confidential or reserved for the co-owners' council, "
    "except a “Bug” — once the case is resolved or cancelled, its title, description, dated "
    "follow-ups and reminders and its messages not reserved for the co-owners' council, "
    "without attachments or internal notes, the author of each text being referred to by "
    "their role — and, when the equipment has already been the subject of at least two other "
    "cases resolved on the same scope within 24 months, their numbers and closing dates, "
    "never their content —, are sent to draft a report, which the co-owners' council reviews "
    "and validates before the case's other readers see it. The texts are sent as they are, "
    "names included if they contain any, including those the site writes (a resident's "
    "arrival, for example); only the line “Mail reçu de …” (“E-mail received from …”) at the "
    "top of an e-mail changes: a role replaces each name there. The case's contractors are "
    "named. The third: the <strong>images attached to a “Bug” case</strong> or to a reply "
    "from its author, when bug reports to the publisher are enabled, are sent as they are — "
    "with what they show, names included if any — to draft a description of them (screen, "
    "message displayed), with the instruction not to copy any name or contact details into "
    "it; only this description goes to the publisher, the images stay in the case. The "
    "fourth: the <strong>minutes of a general meeting</strong> (procès-verbal) uploaded less "
    f"than {AGE_MAX_AUTO.days} days ago and not yet transcribed are sent in full, names included if they "
    "contain any, so that the resolutions can be transcribed.</li>"
)

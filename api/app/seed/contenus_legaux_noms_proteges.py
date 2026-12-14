"""Gabarit légal : les noms protégés du règlement (14/12/2026).

Une donnée neuve : les noms de personnes citées dans les actes, que l'administrateur
saisit pour qu'une citation du règlement ne les montre qu'à l'administration
(`utils/question_reglement/noms_declares`). Tant que cette saisie existe,
`test_politique_confidentialite_couvre_le_code.py` exige que la politique la nomme.

Une seule rédaction, lue par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par
la migration 0361 (textes déjà servis). À faire relire (`standards/14`). La version
anglaise n'est pas touchée : elle n'est servie que relue par un juriste (#3303).
"""

#: Elle suit la phrase des questions au règlement, dans la même entrée.
NOMS_PROTEGES = (
    "Pour protéger les personnes citées dans les actes, l'administrateur peut saisir leurs "
    "noms dans la liste des <strong>noms protégés</strong>\xa0: une citation du règlement "
    "ne montre ces noms qu'à l'administration. Cette liste n'est lisible que de "
    "l'administration, n'est transmise à aucun service, et se conserve, comme le texte du "
    "règlement, jusqu'à ce que l'administrateur la modifie ou la vide. "
)

__all__ = ["NOMS_PROTEGES"]

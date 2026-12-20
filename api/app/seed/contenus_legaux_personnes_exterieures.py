"""La personne extérieure à qui un badge du lot est confié, dans la politique (#3777).

Le conseil syndical ou un copropriétaire du lot note l'infirmier, le proche ou l'artisan
qui a un badge du lot en main (`utils/acces_personne_exterieure`). La politique le dit
deux fois : ce qui est collecté (« 2. Données collectées », après les personnes sans
compte) et combien de temps (« 5. Durée de conservation », après les baux) — la durée
étant celle que le code applique : la fiche s'efface avec la remise.

L'anglais suit le français ; il n'est servi que relu par un juriste
(`utils/textes_legaux/traductions`).
"""

#: « 2. Données collectées » — après `PERSONNES_SANS_COMPTE`.
PERSONNES_EXTERIEURES = (
    "<li><strong>Personnes extérieures\xa0:</strong> le conseil syndical ou un copropriétaire "
    "peut noter la personne à qui un badge ou une télécommande de son lot est confié "
    "(infirmier, proche, artisan…)\xa0: sa fonction, son nom et, s'ils sont donnés, son "
    "téléphone et son adresse électronique. Seuls le conseil syndical et les copropriétaires "
    "du lot les lisent\xa0; ils ne figurent ni dans les journaux ni dans les notifications.</li>"
)

#: « 5. Durée de conservation » — après `CONSERVATION_BAUX`.
CONSERVATION_PERSONNES_EXTERIEURES = (
    "<li>Personne extérieure à qui un badge est confié\xa0: effacée dès que le badge est "
    "repris, change de mains, est déclaré perdu ou est supprimé.</li>"
)

PERSONNES_EXTERIEURES_EN = (
    "<li><strong>Outside people:</strong> the co-owners' council or a co-owner may record the "
    "person to whom an access fob or a remote control of their unit is entrusted (nurse, "
    "relative, tradesperson…): their role, their name and, if given, their telephone and "
    "e-mail address. Only the co-owners' council and the unit's co-owners read them; they "
    "appear neither in the logs nor in the notifications.</li>"
)

CONSERVATION_PERSONNES_EXTERIEURES_EN = (
    "<li>Outside person to whom an access fob is entrusted: deleted as soon as the access fob is "
    "taken back, changes hands, is reported lost or is deleted.</li>"
)

__all__ = [
    "CONSERVATION_PERSONNES_EXTERIEURES",
    "CONSERVATION_PERSONNES_EXTERIEURES_EN",
    "PERSONNES_EXTERIEURES",
    "PERSONNES_EXTERIEURES_EN",
]

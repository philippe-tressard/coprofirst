"""Le chemin du manuel de chaque langue : une source au serveur, publiée aux apps, une
copie au site (#3355).

## Pourquoi (12/12/2026)

Le chemin du manuel de chaque langue s'écrivait à trois endroits — le serveur
(`app/utils/manuel_pdf.CHEMINS_DU_MANUEL`), le site (`MANUELS` de
`front/src/lib/api/manuel.ts`) et les apps (coprofirst-android#485, coprofirst-ios#554),
sans qu'aucune pièce publiée ne le porte : un chemin renommé ouvrait une page 404 dans
l'app, et aucun contrôle ne le voyait. Le serveur le publie dans
`api/app/contrat/constantes-clients.json` (`cheminsDuManuel`), que les apps génèrent au
build.

Front et API ne partagent aucun fichier (#335) : le site garde UNE copie nommée, que ce
test compare au serveur — le motif de `test_longueur_mot_de_passe_front.py`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.contrat import constantes_clients
from app.utils.manuel_pdf import CHEMINS_DU_MANUEL

_RACINE = Path(__file__).resolve().parents[2]
_COPIE = _RACINE / "front" / "src" / "lib" / "api" / "manuel.ts"


def _copie_du_site() -> dict[str, str]:
    source = _COPIE.read_text(encoding="utf-8")
    bloc = re.search(r"const MANUELS[^=]*=\s*\{(.*?)\};", source, re.DOTALL)
    assert bloc, f"{_COPIE} : `const MANUELS = {{…}}` introuvable"
    return dict(re.findall(r"(\w+):\s*'([^']+)'", bloc.group(1)))


def test_les_chemins_du_manuel_sont_publies_aux_apps():
    publiees = json.loads(constantes_clients.REFERENCE.read_text(encoding="utf-8"))
    assert publiees["constantes"]["cheminsDuManuel"]["valeur"] == CHEMINS_DU_MANUEL


def test_le_site_dit_les_chemins_du_serveur():
    copie = _copie_du_site()
    assert copie, "cas zéro : aucun chemin lu dans la copie du site"
    assert copie == CHEMINS_DU_MANUEL


def test_aucun_autre_fichier_du_site_n_ecrit_un_chemin_du_manuel():
    """Le site lit `manuel.adresse(langue)` : un chemin écrit ailleurs divergerait."""
    fautifs = [
        str(f.relative_to(_RACINE))
        for f in (_RACINE / "front" / "src").rglob("*")
        if f.suffix in {".ts", ".svelte"}
        and f != _COPIE
        and "/i18n/" not in f.as_posix()
        and any(c in f.read_text(encoding="utf-8") for c in CHEMINS_DU_MANUEL.values())
    ]
    assert not fautifs, fautifs

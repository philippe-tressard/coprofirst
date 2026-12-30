"""Le dépôt d'une app, tel que `check_versions_en_circulation` le lit — sans réseau."""

from __future__ import annotations


class DepotDApp:
    """Les fichiers d'une app, comme `SourcesDeLApp` les rend : nommés sans leur extension."""

    def __init__(self, **fichiers: str) -> None:
        self.fichiers = fichiers

    def lire(self, _revision: str, chemin: str) -> str:
        return self.fichiers[chemin.rsplit("/", 1)[-1].partition(".")[0]]

"""TIFF s'indexe par position : on y écrit sur place, à taille constante."""

from __future__ import annotations

import struct

from app.utils.images_metadonnees.exif import ImageNonLue

_TIFF_TAILLES = dict(zip(range(1, 14), (1, 1, 2, 4, 8, 1, 1, 2, 4, 8, 4, 8, 4)))
_TIFF_SOUS_PAGES, _TIFF_BANDES, _TIFF_TUILES = 330, (273, 279), (324, 325)
#: Les balises qui décrivent les pixels, leur rangement, leur compression et leurs couleurs.
_TIFF_GARDEES = frozenset(
    {*range(254, 260), 262, 263, 264, 265, 266, 273, 274, *range(277, 285), 286, 287}
    | {*range(288, 294), 296, 297, 301, *range(317, 326), 326, 327, 328, _TIFF_SOUS_PAGES}
    | {332, 334, 336, *range(338, 348), *range(512, 522), 529, 530, 531, 532, 559, 34675}
    | {32995, 32996, 32997, 32998}
)
#: Les balises qui mènent à un répertoire de renseignements : EXIF, GPS, interopérabilité.
_TIFF_RENSEIGNEMENTS = frozenset({34665, 34853, 40965})
#: Les positions (bandes, tuiles, pages) qu'un fichier peut demander de lire, en tout : une
#: bande par ligne sur des dizaines de pages y tient ; au-delà, il viserait la mémoire du nœud.
_TIFF_POSITIONS_MAX = 500_000


class Tiff:
    """Un TIFF qu'on allège sur place : les entrées partent, leurs valeurs deviennent des zéros."""

    def __init__(self, data: bytes):
        self.data = bytearray(data)
        self.ordre = "<" if data[:2] == b"II" else ">"
        self.gardes: list[tuple[int, int]] = []
        self.effaces: list[tuple[int, int]] = []
        self.lus = 0
        self.positions = 0

    def entrees(self, debut: int) -> list[tuple[int, bytes, int, int, int]]:
        """`(balise, entrée, type, position de la valeur, longueur)` d'un répertoire."""
        (nombre,) = struct.unpack_from(self.ordre + "H", self.data, debut)
        lues = []
        for rang in range(nombre):
            position = debut + 2 + 12 * rang
            balise, genre, n, adresse = struct.unpack_from(self.ordre + "HHII", self.data, position)
            longueur = _TIFF_TAILLES.get(genre, len(self.data) + 1) * n
            valeur = position + 8 if longueur <= 4 else adresse
            if valeur + longueur > len(self.data):
                raise ImageNonLue("TIFF")
            #  Des répertoires superposés feraient relire le fichier sans fin.
            self.lus += 12 + longueur
            if self.lus > 2 * len(self.data):
                raise ImageNonLue("TIFF")
            lues.append(
                (balise, bytes(self.data[position : position + 12]), genre, valeur, longueur)
            )
        return lues

    def nombres(self, genre: int, valeur: int, longueur: int) -> list[int]:
        lettre = "H" if genre == 3 else "I"
        n = longueur // _TIFF_TAILLES[genre]
        self.positions += n
        if genre not in (3, 4, 13) or self.positions > _TIFF_POSITIONS_MAX:
            raise ImageNonLue("TIFF")
        return list(struct.unpack_from(f"{self.ordre}{n}{lettre}", self.data, valeur))

    def renseignements(self, debut: int, vus: set[int]) -> None:
        """Marque à effacer un répertoire de renseignements, et ceux où il mène."""
        if debut in vus:
            return
        vus.add(debut)
        entrees = self.entrees(debut)
        self.effaces.append((debut, debut + 6 + 12 * len(entrees)))
        for balise, _entree, genre, valeur, longueur in entrees:
            if balise in _TIFF_RENSEIGNEMENTS:
                for suite in self.nombres(genre, valeur, longueur):
                    self.renseignements(suite, vus)
            elif longueur > 4:
                self.effaces.append((valeur, valeur + longueur))

    def page(self, debut: int, vus: set[int]) -> list[int]:
        """Allège une page. Rend les pages où elle mène."""
        entrees = self.entrees(debut)
        (suivante,) = struct.unpack_from(self.ordre + "I", self.data, debut + 2 + 12 * len(entrees))
        pages, restent, par_balise = [suivante], [], {}
        for balise, entree, genre, valeur, longueur in entrees:
            if balise in _TIFF_RENSEIGNEMENTS:
                for suite in self.nombres(genre, valeur, longueur):
                    self.renseignements(suite, vus)
            elif balise not in _TIFF_GARDEES:
                if longueur > 4:
                    self.effaces.append((valeur, valeur + longueur))
            else:
                restent.append(entree)
                if longueur > 4:
                    self.gardes.append((valeur, valeur + longueur))
                if balise in (_TIFF_SOUS_PAGES, *_TIFF_BANDES, *_TIFF_TUILES):
                    par_balise[balise] = self.nombres(genre, valeur, longueur)
        pages += par_balise.get(_TIFF_SOUS_PAGES, [])
        for positions, longueurs in (_TIFF_BANDES, _TIFF_TUILES):
            for p, n in zip(par_balise.get(positions, []), par_balise.get(longueurs, [])):
                self.gardes.append((p, p + n))
        table = struct.pack(self.ordre + "H", len(restent)) + b"".join(restent)
        table += struct.pack(self.ordre + "I", suivante)
        fin = debut + 6 + 12 * len(entrees)
        self.data[debut:fin] = table.ljust(fin - debut, b"\x00")
        self.gardes.append((debut, debut + len(table)))
        return pages

    def allege(self) -> bytes:
        a_lire, vus = [struct.unpack_from(self.ordre + "I", self.data, 4)[0]], set()
        while a_lire:
            debut = a_lire.pop()
            if debut and debut not in vus:
                vus.add(debut)
                a_lire += self.page(debut, vus)
        return self.effacer()

    def effacer(self) -> bytes:
        """Met à zéro ce qui part — et renonce si une valeur gardée s'y trouve."""
        fin_gardee = 0
        gardes = sorted(self.gardes)
        rang = 0
        for debut, fin in sorted(self.effaces):
            while rang < len(gardes) and gardes[rang][0] < fin:
                fin_gardee = max(fin_gardee, gardes[rang][1])
                rang += 1
            if fin_gardee > debut:
                raise ImageNonLue("TIFF")
            self.data[debut:fin] = bytes(fin - debut)
        return bytes(self.data)

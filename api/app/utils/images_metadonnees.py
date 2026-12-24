"""Ne garder d'une image que ce qui l'affiche — **sans la réencoder**.

Un document de la copropriété peut être une image : un plan, un relevé, un scan. Elle garde
sa qualité au pixel près (`fichiers.enregistrer_televersement`), là où une photo jointe est
réencodée (`images.reencoder_jpeg`). Ce module retire donc le reste **dans le conteneur**.

- **Liste blanche** : on nomme ce qui sert à l'affichage — données de l'image, tables, profil
  de couleurs, transparence, animation —, et tout le reste part, connu ou non.
- **L'orientation reste**, seule, dans un EXIF neuf : sans elle, une photo prise de travers
  se retournerait à l'écran.
- **Ce qui suit l'image part aussi** : la vidéo d'une photo animée, l'image de complément HDR.
  Un écran HDR montre alors l'image ordinaire. De même, un espace de couleurs dit par le seul
  EXIF, sans profil joint, ne se lit plus — un navigateur ne le lisait pas.
- Deux conteneurs s'indexent par position (TIFF, HEIF et AVIF) : on y écrit **sur place**, à
  taille constante, sans rien déplacer.

Aucun décodeur, aucune bibliothèque C : des octets lus par Python, en un temps borné par la
taille du fichier. La règle « aucune image décodée dans le process de l'API » tient (#2396).
Ce qui ne se lit pas lève `ImageNonLue`, et l'appelant décide. 🔒 `test_images_metadonnees.py`.
"""

from __future__ import annotations

import re
import struct
import zlib

ORIENTATION = 0x0112


class ImageNonLue(ValueError):
    """Un conteneur que ce module ne sait pas lire. Le message nomme le format, jamais le fichier."""


def _exif_neuf(orientation: int | None) -> bytes:
    """Un EXIF qui ne dit que l'orientation — ou rien."""
    entrees = struct.pack(">HHIHH", ORIENTATION, 3, 1, orientation, 0) if orientation else b""
    return b"MM\x00*" + struct.pack(">IH", 8, len(entrees) // 12) + entrees + b"\x00" * 4


def _orientation(exif: bytes) -> int | None:
    """L'orientation que dit un EXIF, si elle change l'affichage (2 à 8)."""
    exif = exif.removeprefix(b"Exif\x00\x00")
    ordre = {b"II*\x00": "<", b"MM\x00*": ">"}.get(exif[:4])
    try:
        if ordre is None:
            return None
        (debut,) = struct.unpack_from(ordre + "I", exif, 4)
        (nombre,) = struct.unpack_from(ordre + "H", exif, debut)
        for rang in range(nombre):
            balise, genre, _n, valeur = struct.unpack_from(
                ordre + "HHIH", exif, debut + 2 + 12 * rang
            )
            if balise == ORIENTATION:
                return valeur if genre == 3 and 2 <= valeur <= 8 else None
    except struct.error:
        pass
    return None


# ── Les conteneurs en suite de blocs : on recopie ceux qu'on garde ────────────

#: Après une donnée compressée, le prochain marqueur : ni octet échappé, ni reprise.
_MARQUEUR = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")
#: Les segments d'application qui servent à l'affichage : JFIF, profil de couleurs, et le
#: marqueur Adobe, sans lequel une image en quatre encres s'affiche en négatif.
_APP_GARDES = {0xE0: b"JFIF\x00", 0xE2: b"ICC_PROFILE\x00", 0xEE: b"Adobe"}


def _jpeg(data: bytes) -> bytes:
    garde, i, exif_lu = [data[:2]], 2, False
    while True:
        if data[i] != 0xFF:
            raise ImageNonLue("JPEG")
        while data[i + 1] == 0xFF:  # remplissage
            i += 1
        marqueur = data[i + 1]
        if marqueur == 0xD9:
            return b"".join([*garde, b"\xff\xd9"])
        fin = i + 2 + struct.unpack_from(">H", data, i + 2)[0]
        if fin < i + 4 or fin > len(data):
            raise ImageNonLue("JPEG")
        if marqueur == 0xDA:
            suite = _MARQUEUR.search(data, fin)
            if suite is None:  # tronquée : elle s'affiche en partie, comme avant
                return b"".join([*garde, data[i:]])
            fin = suite.start()
        corps = data[i + 4 : fin]
        if marqueur == 0xE1:
            if corps.startswith(b"Exif\x00\x00") and not exif_lu:
                exif_lu = True
                if orientation := _orientation(corps):
                    exif = b"Exif\x00\x00" + _exif_neuf(orientation)
                    garde.append(b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif)
        elif not (0xE0 <= marqueur <= 0xEF or marqueur == 0xFE) or (
            marqueur in _APP_GARDES and corps.startswith(_APP_GARDES[marqueur])
        ):
            garde.append(data[i:fin])
        i = fin


#: Les blocs facultatifs d'un PNG qui changent son affichage. Un bloc critique (initiale
#: majuscule) se garde toujours.
_PNG_GARDES = frozenset(
    b"tRNS gAMA cHRM sRGB iCCP cICP mDCV cLLI sBIT bKGD hIST pHYs sPLT acTL fcTL fdAT".split()
)


def _png(data: bytes) -> bytes:
    garde, i = [data[:8]], 8
    while True:
        longueur, genre = struct.unpack_from(">I4s", data, i)
        fin = i + 12 + longueur
        if fin > len(data):
            if genre != b"IDAT":
                raise ImageNonLue("PNG")
            return b"".join([*garde, data[i:]])  # tronquée : affichée en partie, comme avant
        if genre == b"eXIf":
            if orientation := _orientation(data[i + 8 : fin - 4]):
                bloc = genre + _exif_neuf(orientation)
                garde.append(
                    struct.pack(">I", len(bloc) - 4) + bloc + struct.pack(">I", zlib.crc32(bloc))
                )
        elif genre[:1].isupper() or genre in _PNG_GARDES:
            garde.append(data[i:fin])
        if genre == b"IEND":
            return b"".join(garde)
        i = fin


_WEBP_IMAGE = frozenset({b"VP8 ", b"VP8L", b"ALPH", b"ANMF"})
_WEBP_GARDES = _WEBP_IMAGE | {b"VP8X", b"ANIM", b"ICCP"}
_WEBP_A_EXIF, _WEBP_A_XMP = 0x08, 0x04


def _webp(data: bytes) -> bytes:
    if data[8:12] != b"WEBP":
        raise ImageNonLue("WebP")
    limite = min(len(data), 8 + struct.unpack_from("<I", data, 4)[0])
    garde, i, orientation = [], 12, None
    while i + 8 <= limite:
        genre, longueur = struct.unpack_from("<4sI", data, i)
        fin = i + 8 + longueur
        if fin > limite and genre not in _WEBP_IMAGE:
            raise ImageNonLue("WebP")
        if genre == b"EXIF":
            orientation = orientation or _orientation(data[i + 8 : fin])
        elif genre in _WEBP_GARDES:
            garde.append(bytearray(data[i : min(fin, limite)]))
            if longueur % 2 and fin <= limite:
                garde[-1] += b"\x00"
        i = fin + longueur % 2
    if not garde:
        raise ImageNonLue("WebP")
    if garde[0][:4] == b"VP8X":
        garde[0][8] &= ~(_WEBP_A_EXIF | _WEBP_A_XMP)
        if orientation:
            exif = _exif_neuf(orientation)
            garde[0][8] |= _WEBP_A_EXIF
            garde.append(bytearray(b"EXIF" + struct.pack("<I", len(exif)) + exif))
    corps = b"WEBP" + b"".join(garde)
    return b"RIFF" + struct.pack("<I", len(corps)) + corps


#: Les extensions d'application d'un GIF qui servent à l'affichage : la boucle, le profil.
_GIF_APPLICATIONS = frozenset({b"NETSCAPE2.0", b"ANIMEXTS1.0", b"ICCRGBG1012"})
_GIF_TEXTE, _GIF_REGLAGE, _GIF_APPLICATION = 0x01, 0xF9, 0xFF


def _gif(data: bytes) -> bytes:
    def palette(drapeaux: int) -> int:
        return 3 << ((drapeaux & 7) + 1) if drapeaux & 0x80 else 0

    i = 13 + palette(data[10])
    garde = [data[:i]]
    while data[i] != 0x3B:
        image = data[i] == 0x2C
        if not image and data[i] != 0x21:
            raise ImageNonLue("GIF")
        fin = i + 11 + palette(data[i + 9]) if image else i + 2
        while fin < len(data) and data[fin]:
            fin += 1 + data[fin]
        fin += 1
        if fin > len(data):
            if not image:
                raise ImageNonLue("GIF")
            return b"".join([*garde, data[i:]])  # tronquée : affichée en partie, comme avant
        if (
            image
            or data[i + 1] in (_GIF_TEXTE, _GIF_REGLAGE)
            or (data[i + 1] == _GIF_APPLICATION and data[i + 3 : i + 14] in _GIF_APPLICATIONS)
        ):
            garde.append(data[i:fin])
        i = fin
        if i == len(data):  # sans marque de fin : bien des lecteurs l'acceptent
            return b"".join(garde)
    return b"".join([*garde, b"\x3b"])


# ── Les conteneurs indexés par position : on écrit sur place ──────────────────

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


class _Tiff:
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
        if genre not in (3, 4, 13):
            raise ImageNonLue("TIFF")
        lettre = "H" if genre == 3 else "I"
        n = longueur // _TIFF_TAILLES[genre]
        self.positions += n
        if self.positions > _TIFF_POSITIONS_MAX:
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


#: Les boîtes de premier niveau d'un HEIF ou d'un AVIF ; une autre (vidéo jointe, bloc d'un
#: fabricant) devient une boîte vide de même taille.
_HEIF_GARDEES = frozenset({b"ftyp", b"meta", b"mdat", b"idat", b"free", b"skip"})
_XMP_VIDE = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"/>'


def _boites(data: bytes, debut: int, fin: int):
    """`(genre, début, début du contenu, fin)` de chaque boîte entre deux positions."""
    while debut < fin:
        taille, genre = struct.unpack_from(">I4s", data, debut)
        contenu = debut + 8
        if taille == 1:
            (taille,) = struct.unpack_from(">Q", data, contenu)
            contenu += 8
        elif taille == 0:
            taille = fin - debut
        if debut + taille > fin or contenu > debut + taille:
            raise ImageNonLue("HEIF")
        yield genre, debut, contenu, debut + taille
        debut += taille


class _Lecteur:
    """Des entiers de tailles variables, l'un après l'autre."""

    def __init__(self, data: bytes, position: int):
        self.data, self.position = data, position

    def entier(self, taille: int) -> int:
        self.position += taille
        if self.position > len(self.data):
            raise ImageNonLue("HEIF")
        return int.from_bytes(self.data[self.position - taille : self.position], "big")


def _heif_renseignements(data: bytes, debut: int, fin: int) -> dict[int, bytes]:
    """Les éléments de `iinf` qui ne sont pas des images : `{numéro: genre}`."""
    lecteur = _Lecteur(data, debut)
    version = lecteur.entier(4) >> 24
    lecteur.entier(4 if version else 2)
    trouves = {}
    for genre, _debut, contenu, _fin in _boites(data, lecteur.position, fin):
        lecteur = _Lecteur(data, contenu)
        version = lecteur.entier(4) >> 24
        if genre != b"infe" or version < 2:
            raise ImageNonLue("HEIF")
        numero = lecteur.entier(2 if version == 2 else 4)
        lecteur.entier(2)
        element = data[lecteur.position : lecteur.position + 4]
        if element in (b"Exif", b"mime"):
            trouves[numero] = element
    return trouves


def _heif_places(data: bytes, debut: int, idat: int | None, numeros) -> dict[int, list]:
    """Où `iloc` range chacun des `numeros` : `{numéro: [(début, fin), …]}`."""
    lecteur = _Lecteur(data, debut)
    version = lecteur.entier(4) >> 24
    tailles = lecteur.entier(2)
    t_position, t_longueur, t_base, t_index = (tailles >> d & 0xF for d in (12, 8, 4, 0))
    if not t_longueur:  # des morceaux sans longueur se liraient sans avancer, sans fin
        raise ImageNonLue("HEIF")
    places = {}
    for _ in range(lecteur.entier(2 if version < 2 else 4)):
        numero = lecteur.entier(2 if version < 2 else 4)
        methode = lecteur.entier(2) & 0xF if version else 0
        ailleurs = lecteur.entier(2)
        base = lecteur.entier(t_base)
        morceaux = []
        for _ in range(lecteur.entier(2)):
            lecteur.entier(t_index if version else 0)
            position, longueur = lecteur.entier(t_position), lecteur.entier(t_longueur)
            morceaux.append((base + position, longueur))
        if numero not in numeros:
            continue
        origine = {0: 0, 1: idat}.get(methode)
        if ailleurs or origine is None:
            raise ImageNonLue("HEIF")
        places[numero] = [(origine + p, origine + p + n) for p, n in morceaux]
        if any(d == f or f > len(data) for d, f in places[numero]):
            raise ImageNonLue("HEIF")
    return places


def _heif_vider(propre: bytearray, debut: int, contenu: int, fin: int) -> None:
    propre[debut + 4 : debut + 8] = b"free"
    propre[contenu:fin] = bytes(fin - contenu)


def _heif_sequence(data: bytes, propre: bytearray, debut: int, fin: int) -> None:
    """Une rafale range ses renseignements dans `moov`, et dans chacune de ses pistes."""
    for genre, d, contenu, f in _boites(data, debut, fin):
        if genre in (b"udta", b"meta", b"uuid"):
            _heif_vider(propre, d, contenu, f)
        elif genre == b"trak":
            _heif_sequence(data, propre, contenu, f)


def _heif(data: bytes) -> bytes:
    propre, metas, touches = bytearray(data), [], 0
    for genre, debut, contenu, fin in _boites(data, 0, len(data)):
        if genre == b"meta":
            metas.append({g: (c, f) for g, _d, c, f in _boites(data, contenu + 4, fin)})
        elif genre == b"moov":
            _heif_sequence(data, propre, contenu, fin)
        elif genre not in _HEIF_GARDEES:
            _heif_vider(propre, debut, contenu, fin)
    if not metas:
        raise ImageNonLue("HEIF")
    for boites in metas:
        if b"iinf" not in boites:
            continue
        elements = _heif_renseignements(data, *boites[b"iinf"])
        if not elements:
            continue
        if b"iloc" not in boites:
            raise ImageNonLue("HEIF")
        idat = boites[b"idat"][0] if b"idat" in boites else None
        places = _heif_places(data, boites[b"iloc"][0], idat, elements)
        for numero, morceaux in places.items():
            longueur = sum(f - d for d, f in morceaux)
            touches += longueur
            if touches > len(data):  # des éléments superposés
                raise ImageNonLue("HEIF")
            if elements[numero] == b"Exif":
                recu = b"".join(data[d:f] for d, f in morceaux)
                saut = 4 + int.from_bytes(recu[:4], "big")
                neuf = b"\x00" * 4 + _exif_neuf(_orientation(recu[saut:]))
                neuf = neuf if len(neuf) <= longueur else b""
                neuf = neuf.ljust(longueur, b"\x00")
            else:
                neuf = _XMP_VIDE if len(_XMP_VIDE) <= longueur else b""
                neuf = neuf.ljust(longueur)
            for d, f in morceaux:
                propre[d:f], neuf = neuf[: f - d], neuf[f - d :]
    return bytes(propre)


# ── La porte ──────────────────────────────────────────────────────────────────


def _format(data: bytes):
    """`(nom, fonction)` d'après les premiers octets."""
    if data[4:8] == b"ftyp":
        return "HEIF", _heif
    for marque, nom, fonction in (
        (b"\xff\xd8\xff", "JPEG", _jpeg),
        (b"\x89PNG\r\n\x1a\n", "PNG", _png),
        (b"RIFF", "WebP", _webp),
        (b"GIF8", "GIF", _gif),
        (b"II*\x00", "TIFF", lambda d: _Tiff(d).allege()),
        (b"MM\x00*", "TIFF", lambda d: _Tiff(d).allege()),
        (b"BM", "BMP", lambda d: d),  # ce format n'a pas de place pour un renseignement
    ):
        if data.startswith(marque):
            return nom, fonction
    raise ImageNonLue("inconnu")


def nettoyer(data: bytes) -> bytes:
    """L'image sans ce qui ne sert pas à l'afficher. Lève `ImageNonLue` si elle ne se lit pas."""
    nom, fonction = _format(data)
    try:
        return fonction(data)
    except (struct.error, IndexError, RecursionError) as exc:
        raise ImageNonLue(nom) from exc

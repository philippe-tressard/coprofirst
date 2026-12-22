"""Les apps qui présentent une passkey du site : leur origine WebAuthn (#3904).

Une passkey présentée par l'app Android (Credential Manager) ne vient pas de
`https://<hôte>` : le système écrit dans la réponse l'origine
`android:apk-key-hash:<empreinte>`, l'empreinte SHA-256 du certificat qui a signé
l'app installée, en base64url sans remplissage. Personne d'autre que le système ne
l'écrit : une app d'un autre signataire présente SA propre empreinte.

L'app iOS (ASAuthorization) présente, elle, `https://<hôte>` : rien à ajouter.

## La liste est fermée

- **La clé de signature actuelle de Google Play, seule** (Play App Signing) : l'app
  installée depuis Google Play porte la signature de Google, jamais celle du poste, et
  c'est l'actuelle, classique, qu'elle présente. Les deux autres clés de la Play Console
  (post-quantique, précédente) figurent dans `assetlinks.json` pour les liens, mais
  aucun appareil ne les a présentées : les admettre ici se décide sur un constat réel.
- **Jamais la clé de débogage du poste** : `assetlinks.json` la déclare pour ouvrir les
  liens dans les essais, mais une app de débogage n'entre pas avec la passkey d'un
  compte réel.
- **Aucune origine reçue n'est jugée par sa forme** : `android:apk-key-hash:` suivi
  d'une empreinte inconnue est refusé comme une autre origine.

L'image de l'API ne contient pas `front/` : les empreintes s'écrivent donc ici, et
🔒 `tests/test_liens_d_application.py` exige que `assetlinks.json` porte exactement
celles-ci, plus celle de débogage en dernier. 🔒 `tests/test_passkeys_apps.py`.
"""

from __future__ import annotations

import base64

#: Les clés de signature d'application de Google Play, celles de la Play Console (#2860).
EMPREINTES_GOOGLE_PLAY: tuple[str, ...] = (
    "6F:9E:CD:9F:D5:30:CC:3B:18:AE:5E:70:D9:B6:41:90:C2:6A:7E:09:0D:F3:28:92:53:B4:BC:E8:9C:A9:59:6C",
    "E4:C8:3A:71:64:0F:2E:7C:D3:55:7F:CC:D4:D0:49:54:6B:72:52:99:B5:2C:B9:61:45:E3:73:BC:5F:9C:9A:2F",
    "D3:AF:97:EC:A6:6F:22:1A:1C:29:7F:67:B7:64:CA:83:E8:18:9C:38:1B:C3:57:DD:B7:2B:9A:9F:1E:19:7D:B2",
)

PREFIXE_ANDROID = "android:apk-key-hash:"


def origine_android(empreinte: str) -> str:
    """`AA:BB:…` (32 octets) → l'origine que Credential Manager écrit pour cette signature."""
    octets = bytes.fromhex(empreinte.replace(":", ""))
    if len(octets) != 32:
        raise ValueError(f"empreinte SHA-256 attendue, {len(octets)} octets reçus")
    return PREFIXE_ANDROID + base64.urlsafe_b64encode(octets).rstrip(b"=").decode("ascii")


#: La clé que présente une installation depuis Google Play : l'actuelle, classique.
EMPREINTE_SIGNATURE_PLAY = EMPREINTES_GOOGLE_PLAY[0]

#: Les origines des apps admises, calculées une fois.
ORIGINES_ANDROID: tuple[str, ...] = (origine_android(EMPREINTE_SIGNATURE_PLAY),)

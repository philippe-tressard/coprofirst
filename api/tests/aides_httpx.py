"""Le client HTTP factice des tests : il remplace `httpx.Client` ou `httpx.AsyncClient` (#3441).

Neuf fichiers réécrivaient le même faux client — `__init__` muet, `__enter__` ou
`__aenter__`, un `get` ou un `post` qui note la requête et rend une réponse — et huit
leur fausse réponse, chacun avec ses champs. Ici, une fois : la classe à substituer,
et la réponse.

    appels = []
    monkeypatch.setattr(httpx, "AsyncClient", faux_client(FausseReponse({"ok": 1}), appels))
"""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx


@dataclass
class Appel:
    """Une requête reçue par le faux client."""

    methode: str  #: "get", "post"
    url: str | None
    kwargs: dict  #: les arguments nommés de la requête (`json=`, `headers=`…)
    client: dict = field(default_factory=dict)  #: ceux du client qui l'a envoyée (`timeout=`…)


class FausseReponse:
    """Une réponse : code, corps JSON (ou illisible), texte, contenu binaire."""

    def __init__(self, charge=None, *, code=200, texte="", contenu=b"", illisible=False):
        self.status_code = code
        self._charge = {} if charge is None else charge
        self.text = texte
        self.content = contenu
        self._illisible = illisible

    def json(self):
        if self._illisible:
            raise ValueError("pas du JSON")
        return self._charge

    def raise_for_status(self):
        #  L'exception du vrai client : le code l'intercepte par son type (WhatsApp, 413 et 5xx).
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("GET", "http://exemple.test"),
                response=self,
            )


def faux_client(repondre, appels: list | None = None, *, asynchrone: bool = True) -> type:
    """La classe à substituer à `httpx.AsyncClient` — à `httpx.Client` si `asynchrone=False`.

    `repondre` : une réponse, rendue à chaque requête ; une liste, dépilée ; une
    exception, levée ; ou un appelable `repondre(appel)` qui rend l'un des deux
    premiers ou une exception. `appels` reçoit un `Appel` par requête.
    """

    def traiter(methode: str, args: tuple, kwargs: dict, client: dict):
        appel = Appel(methode, args[0] if args else kwargs.get("url"), kwargs, client)
        if appels is not None:
            appels.append(appel)
        reponse = repondre
        if isinstance(reponse, list):
            reponse = reponse.pop(0)
        elif callable(reponse) and not isinstance(reponse, BaseException):
            reponse = reponse(appel)
        if isinstance(reponse, BaseException):
            raise reponse
        return reponse

    class _Client:
        def __init__(self, *args, **kwargs):
            self._kwargs = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def get(self, *args, **kwargs):
            return traiter("get", args, kwargs, self._kwargs)

        def post(self, *args, **kwargs):
            return traiter("post", args, kwargs, self._kwargs)

    class _ClientAsynchrone(_Client):
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, *args, **kwargs):
            return traiter("get", args, kwargs, self._kwargs)

        async def post(self, *args, **kwargs):
            return traiter("post", args, kwargs, self._kwargs)

    return _ClientAsynchrone if asynchrone else _Client


def brancher(monkeypatch, repondre, *, asynchrone: bool = True) -> list[Appel]:
    """Substitue le faux client à `httpx` le temps du test ; rend la liste des requêtes."""
    import httpx

    appels: list[Appel] = []
    classe = faux_client(repondre, appels, asynchrone=asynchrone)
    monkeypatch.setattr(httpx, "AsyncClient" if asynchrone else "Client", classe)
    return appels

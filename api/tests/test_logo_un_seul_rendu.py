"""Le logo se rend une fois, et n'est jamais refusé — la route est publique (`utils/logo`)."""

from __future__ import annotations

import contextvars
import threading

from app.utils import logo, tours


def test_des_requetes_simultanees_ne_rendent_le_logo_qu_une_fois(monkeypatch, tmp_path):
    source = tmp_path / "logo.png"
    source.write_bytes(b"x")
    rendus: list = []
    commence, suite = threading.Event(), threading.Event()

    def carres(_octets, _crans):
        rendus.append(tours._cle_courante())
        commence.set()
        assert suite.wait(10)
        return {16: b"png"}

    monkeypatch.setattr(logo, "carres_png", carres)
    lus: list = []

    def lire():
        with tours.visite("192.0.2.4", None):
            lus.append(logo._carres(source, "essai"))

    fils = [threading.Thread(target=contextvars.copy_context().run, args=(lire,)) for _ in range(6)]
    for f in fils:
        f.start()
    assert commence.wait(10)
    suite.set()
    for f in fils:
        f.join(10)
    assert lus == [{16: b"png"}] * 6
    assert rendus == [None], "un seul rendu, et il attend sans pouvoir être refusé"

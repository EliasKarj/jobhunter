"""Toimintaloki: mitä jobhunter tekee juuri nyt, yksi aikaleimattu rivi per tapahtuma (data/activity.log).

Erillään teknisestä lokista (jobhunter.log), jotta sitä on helppo seurata: monitor.ps1 näyttää sen
konsoli-ikkunassa reaaliajassa. Toistuvat edistymisviestit (esim. "Indeksi: 120/3000") kirjataan
korkeintaan viiden sekunnin välein, ettei ikkuna täyty niistä.
"""
from __future__ import annotations

import datetime as dt
import re
import threading
import time

from datadir import DATA

PATH = DATA / "activity.log"
MAX_BYTES = 1_000_000
THROTTLE_S = 5.0
_lock = threading.Lock()
_last: dict[str, float] = {}


def log(msg: str, level: str = "info") -> None:
    """level: info | ok | warn | error (monitor värittää rivin tason mukaan)."""
    msg = " ".join(str(msg).split())
    if not msg:
        return
    shape = re.sub(r"\d+", "#", msg)           # sama viesti eri luvuilla = edistymisviesti
    now = time.time()
    with _lock:
        if shape != msg and now - _last.get(shape, 0) < THROTTLE_S:
            return
        _last[shape] = now
        if len(_last) > 500:
            _last.clear()
        line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} [{level.upper():5}] {msg}\n"
        try:
            PATH.parent.mkdir(parents=True, exist_ok=True)
            if PATH.exists() and PATH.stat().st_size > MAX_BYTES:
                PATH.replace(PATH.with_suffix(".log.1"))
            with PATH.open("a", encoding="utf-8") as f:
                f.write(line)
        except (OSError, ValueError):
            pass   # loki ei saa koskaan kaataa varsinaista työtä


class Status(dict):
    """webapp.status, joka kirjaa muuttuneet viestit, varoitukset ja virheet toimintalokiin."""

    LEVEL = {"message": "info", "warning": "warn", "error": "error"}

    def __setitem__(self, key, value):
        old = self.get(key)
        super().__setitem__(key, value)
        if key in self.LEVEL and value and value != old:
            log(value, "ok" if key == "message" and str(value).startswith("Valmis") else self.LEVEL[key])

    def update(self, *a, **kw):  # dict.update ei kutsu __setitem__:ia
        for k, v in dict(*a, **kw).items():
            self[k] = v

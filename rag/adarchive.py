"""Pysyvä ilmoitusarkisto: ilmoitus säilyy luettavana, vaikka se poistuisi Duunitorista tai indeksistä.

Arkistoon tallennetaan jokainen ilmoitus, johon käyttäjä on tarttunut: seuratut ja haetut (state.json,
applications.json), räätälöidyt CV:t (cvs.json), hakemusluonnokset (drafts.json) ja evaluointimerkinnät.
Jokaisesta tallennetaan teksti ja metatiedot (JSON) ja, jos sivu on vielä välimuistissa, alkuperäinen HTML.
Arkistoa ei koskaan karsita. Hakujen välimuisti (data/cache) sen sijaan karsitaan, koska haku lataa sivut
uudelleen jo 12 tunnin jälkeen: arkistoon kopioidaan ensin kaikki suojattujen ilmoitusten sivut.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import time
from pathlib import Path

from . import config

ARCHIVE = config.DATA / "archive" / "ads"
CACHE = config.DATA / "cache"
CACHE_KEEP_DAYS = 7          # välimuistin sivut, joita ei ole luettu tähän aikaan, poistetaan
FIELDS = ("url", "source", "title", "company", "city", "places", "posted", "deadline", "lang", "clean_text",
          "first_seen", "last_seen")


def key(url: str) -> str:
    """Sama tunniste kuin hakujen välimuistissa (jobhunter.http_get)."""
    return hashlib.sha1(url.encode()).hexdigest()


def _read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def user_urls() -> set[str]:
    """Kaikki ilmoitukset, joihin käyttäjä on tarttunut (ks. moduulin kuvaus)."""
    urls: set[str] = set()
    apps = _read(config.DATA / "applications.json", {}).get("apps", [])
    urls |= {a.get("url") for a in (apps.values() if isinstance(apps, dict) else apps) if isinstance(a, dict)}
    for name in ("cvs.json", "drafts.json"):
        d = _read(config.DATA / name, {})
        urls |= set(d) if isinstance(d, dict) else set()
    state = _read(config.DATA / "results" / "state.json", {})
    urls |= {u for u, v in state.items() if isinstance(v, dict) and (v.get("saved") or v.get("applied"))}
    return {u for u in urls if isinstance(u, str) and u.startswith("http")}


def load(url: str) -> dict | None:
    return _read(ARCHIVE / f"{key(url)}.json", None)


def save(job: dict, text: str | None = None, origin: str = "index") -> bool:
    """Tallenna ilmoitus arkistoon. Olemassa olevaa ei korvata lyhyemmällä tai tyhjällä tekstillä.
    Palauttaa True, jos jotain kirjoitettiin."""
    url = job.get("url")
    if not url:
        return False
    text = (text if text is not None else job.get("clean_text")) or ""
    k = key(url)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    old = load(url)
    if old and len(old.get("clean_text") or "") >= len(text):
        wrote = False
    else:
        rec = {f: job.get(f) for f in FIELDS if job.get(f) is not None}
        rec.update(url=url, clean_text=text, archived=dt.datetime.now().isoformat(timespec="seconds"), origin=origin)
        if old:   # aiemmat metatiedot säilyvät, jos uudessa lähteessä niitä ei ole
            rec = {**old, **{k2: v for k2, v in rec.items() if v}}
        (ARCHIVE / f"{k}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        wrote = True
    html = CACHE / f"{k}.html"
    if html.exists() and not (ARCHIVE / f"{k}.html").exists():
        shutil.copy2(html, ARCHIVE / f"{k}.html")
        wrote = True
    return wrote


def as_job(url: str) -> dict | None:
    """Arkistoitu ilmoitus samassa muodossa kuin indeksin jobs-rivi (grounding.find_job)."""
    rec = load(url)
    if not rec or not rec.get("clean_text"):
        return None
    job = {f: rec.get(f) for f in FIELDS}
    job.update(job_id=f"archived:{key(url)}", url=url, content_hash=key(rec["clean_text"]), archived=True)
    return job


def protect(store=None, urls: set[str] | None = None) -> dict:
    """Arkistoi käyttäjän ilmoitukset: indeksistä, jos ne ovat siellä, muuten hakemuksen tallennetusta
    ilmoitustekstistä (applications.json: posting_text). Kutsutaan ennen indeksin ja välimuistin karsintaa."""
    urls = user_urls() if urls is None else urls
    rows = {}
    if store is not None and urls:
        q = ",".join("?" * len(urls))
        rows = {r["url"]: dict(r) for r in store.db.execute(f"SELECT * FROM jobs WHERE url IN ({q})", tuple(urls))}
    apps = _read(config.DATA / "applications.json", {}).get("apps", [])
    posted = {a.get("url"): a for a in (apps.values() if isinstance(apps, dict) else apps) if isinstance(a, dict)}
    n = missing = 0
    for u in urls:
        if u in rows:
            n += save(rows[u])
        elif (a := posted.get(u)) and a.get("posting_text"):
            n += save({"url": u, "title": a.get("title"), "company": a.get("company"), "city": a.get("location"),
                       "deadline": a.get("deadline"), "source": a.get("source")}, a["posting_text"], "application")
        else:
            n += save({"url": u}, "", "cache") if (CACHE / f"{key(u)}.html").exists() else 0
            missing += load(u) is None or not (load(u) or {}).get("clean_text")
    return {"archived": n, "without_text": missing}


def prune_cache(keep: set[str] | None = None, days: float = CACHE_KEEP_DAYS, now: float | None = None) -> dict:
    """Poista välimuistista sivut, joita ei ole päivitetty `days` päivään. Suojattujen ilmoitusten sivut on jo
    kopioitu arkistoon (protect), ja ne jätetään varmuuden vuoksi myös välimuistiin."""
    if not CACHE.exists():
        return {"removed": 0, "freed_mb": 0.0}
    keep_keys = {key(u) for u in (user_urls() if keep is None else keep)}
    cutoff = (now or time.time()) - days * 86400
    removed, freed = 0, 0
    for f in CACHE.glob("*.html"):
        if f.stem in keep_keys:
            continue
        try:
            st = f.stat()
            if st.st_mtime < cutoff:
                f.unlink()
                removed += 1
                freed += st.st_size
        except OSError:
            continue
    return {"removed": removed, "freed_mb": round(freed / 1e6, 1)}

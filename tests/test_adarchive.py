import json
import os
import time

import pytest

from rag import adarchive, grounding


@pytest.fixture()
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(adarchive.config, "DATA", tmp_path)
    monkeypatch.setattr(adarchive, "ARCHIVE", tmp_path / "archive" / "ads")
    monkeypatch.setattr(adarchive, "CACHE", tmp_path / "cache")
    (tmp_path / "cache").mkdir()
    return tmp_path


def _cache(data, url, age_days=0.0, body="<html>ilmoitus</html>"):
    f = data / "cache" / f"{adarchive.key(url)}.html"
    f.write_text(body, encoding="utf-8")
    t = time.time() - age_days * 86400
    os.utime(f, (t, t))
    return f


def test_user_urls_cover_applications_cvs_drafts_and_state(data):
    (data / "applications.json").write_text(json.dumps({"apps": [{"url": "https://a/1"}]}), encoding="utf-8")
    (data / "cvs.json").write_text(json.dumps({"https://a/2": {}}), encoding="utf-8")
    (data / "drafts.json").write_text(json.dumps({"https://a/3": {}}), encoding="utf-8")
    (data / "results").mkdir()
    (data / "results" / "state.json").write_text(json.dumps({"https://a/4": {"saved": True}, "https://a/5": {}}),
                                                 encoding="utf-8")
    assert adarchive.user_urls() == {"https://a/1", "https://a/2", "https://a/3", "https://a/4"}


def test_save_keeps_longest_text_and_copies_html(data):
    url = "https://duunitori.fi/tyopaikat/tyo/x"
    _cache(data, url)
    assert adarchive.save({"url": url, "title": "Kehittäjä", "clean_text": "Pitkä ilmoitusteksti"})
    assert not adarchive.save({"url": url, "clean_text": "lyhyt"})          # lyhyempi ei korvaa
    rec = adarchive.load(url)
    assert rec["clean_text"] == "Pitkä ilmoitusteksti" and rec["title"] == "Kehittäjä"
    assert (adarchive.ARCHIVE / f"{adarchive.key(url)}.html").exists()


def test_protect_uses_application_posting_text_when_not_in_index(data):
    url = "https://a/poistunut"
    (data / "applications.json").write_text(json.dumps({"apps": [
        {"url": url, "title": "Tuki", "company": "Firma", "posting_text": "Haemme tukihenkilöä."}]}), encoding="utf-8")
    res = adarchive.protect(None)
    assert res["archived"] == 1 and res["without_text"] == 0
    job = adarchive.as_job(url)
    assert job["clean_text"] == "Haemme tukihenkilöä." and job["archived"] and job["title"] == "Tuki"


def test_find_job_falls_back_to_archive(data):
    class Empty:
        class db:  # noqa: N801
            @staticmethod
            def execute(*a):
                class R:
                    def fetchone(self):
                        return None
                return R()
    with pytest.raises(LookupError):
        grounding.find_job(Empty, "https://a/ei-missaan")
    adarchive.save({"url": "https://a/vanha", "clean_text": "Vanha ilmoitus"})
    assert grounding.find_job(Empty, "https://a/vanha")["clean_text"] == "Vanha ilmoitus"


def test_prune_cache_removes_only_old_unprotected(data):
    old = _cache(data, "https://a/vanha", age_days=10)
    fresh = _cache(data, "https://a/uusi", age_days=1)
    mine = _cache(data, "https://a/oma", age_days=30)
    res = adarchive.prune_cache({"https://a/oma"})
    assert res["removed"] == 1 and not old.exists() and fresh.exists() and mine.exists()

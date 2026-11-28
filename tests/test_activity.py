import activity


def test_log_lines_levels_and_progress_throttle(tmp_path, monkeypatch):
    monkeypatch.setattr(activity, "PATH", tmp_path / "activity.log")
    monkeypatch.setattr(activity, "_last", {})
    activity.log("Haku alkoi")
    for i in range(50):                                  # edistymisviestit: vain ensimmäinen viiden sekunnin sisällä
        activity.log(f"Indeksi: {i}/50")
    activity.log("Haku alkoi")                           # sama ei-numeerinen viesti kirjataan aina
    activity.log("Yhteys katkesi", "error")
    lines = (tmp_path / "activity.log").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4
    assert "[INFO ] Indeksi: 0/50" in lines[1] and "[ERROR] Yhteys katkesi" in lines[3]


def test_status_logs_changes_only(tmp_path, monkeypatch):
    monkeypatch.setattr(activity, "PATH", tmp_path / "activity.log")
    monkeypatch.setattr(activity, "_last", {})
    st = activity.Status(running=False, message="", error=None)
    st.update(running=True, message="Haetaan Duunitorista")
    st["message"] = "Haetaan Duunitorista"               # ei muutosta: ei uutta riviä
    st["error"] = "Duunitori ei vastaa"
    st["message"] = "Valmis: 42 uutta"
    text = (tmp_path / "activity.log").read_text(encoding="utf-8")
    assert text.count("Haetaan Duunitorista") == 1
    assert "[ERROR] Duunitori ei vastaa" in text and "[OK   ] Valmis: 42 uutta" in text
    assert st["running"] is True


def test_log_never_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(activity, "PATH", tmp_path / "ei" / "\0virheellinen")
    activity.log("ei kaadu")

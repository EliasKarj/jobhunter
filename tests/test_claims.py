from rag import claims, cvtailor as ct, panel
from tests.test_panel import CV, OK, make, plan

SRC = "Web app that loads GPX files. Set up CI/CD with GitHub Actions. Third-year IT student."


def test_inferred_claims_flagged_only_when_source_lacks_them():
    # maltillinen luonteenpiirre ("fast learner") sallitaan hakijan linjauksen mukaan; johtaminen ja tulos eivät
    assert set(claims.unsupported_claims("Fast learner who led the team and improved performance.", SRC)) == {"led", "improv"}
    assert set(claims.unsupported_claims("Expert with excellent skills.", SRC)) == {"expert", "excellent"}   # liioittelu
    assert claims.unsupported_claims("Built apps, demonstrating a focus on data.", SRC) == ["demonstrat"]
    assert claims.unsupported_claims("Rakensin sovelluksen ja paransin sen nopeutta.", SRC) == ["paransi"]
    # lähde sanoo saman: sallittu
    assert claims.unsupported_claims("Improved CI speed.", SRC + " Improved CI speed by caching.") == []
    assert claims.unsupported_claims("Web app for GPX files with CI/CD (GitHub Actions).", SRC) == []


def test_rewrite_with_inferred_claim_rejected():
    ctx = "Web app that loads GPX files."
    r = ct.check_rewrite("Web app that loads GPX files.", "Production-grade web app that loads GPX files.", ctx)
    assert any("production" in x for x in r)
    assert not ct.check_rewrite("Web app that loads GPX files.", "Web app for loading GPX files.", ctx)


def test_summary_soft_trait_allowed_but_overstatement_falls_back():
    ok = "Third-year IT student and fast learner with DevOps skills (Docker, Linux)."
    assert not any("fast learner" in r for f in ct.check_summary(ok, ct.parse(CV)) for r in f["reasons"])
    bad = "Third-year IT student with expert DevOps skills (Docker, Linux)."
    assert any("expert" in r for f in ct.check_summary(bad, ct.parse(CV)) for r in f["reasons"])


def test_novel_words_go_to_fact_checker():
    p, _, llms = make({"tailor": [plan(summary="Third-year IT student with DevOps skills (Docker, Linux), very curious.")],
                       **{a: [OK] for a in panel.REVIEWERS}})
    p.run()
    user = llms["fact_checker"].calls[0]["messages"][0]["content"] if isinstance(llms["fact_checker"].calls[0], dict) \
        else str(llms["fact_checker"].calls[0])
    assert "NEW_WORDS" in user and "curious" in user


def test_cliches_flagged_unless_candidate_wrote_them():
    from rag.claims import cliches
    assert cliches("Built a RAG app, demonstrating a focus on data.", "Built a RAG app.") == ["demonstrating a"]
    assert cliches("Olen intohimoinen ohjelmoija nykypäivän maailmassa.", "") == ["intohimoinen", "nykypäivän"]
    assert cliches("Passionate about Rust.", "I am passionate about Rust.") == []    # hakijan oma sanavalinta
    assert cliches("Configured elevated privileges and navigation.", "") == []      # tekninen sana ei ole fraasi
    assert cliches("Tein sen \u2014 nopeasti.", "") == ["\u2014"]


def test_rewrite_with_cliche_is_rejected():
    from rag.cvtailor import check_rewrite
    orig = "Built a job search assistant with RAG."
    assert any("tekoälyn" in r for r in check_rewrite(orig, orig + " Leveraging RAG seamlessly.", orig))


def test_modest_traits_allowed_overpromising_not():
    from rag.claims import unsupported_claims
    src = "Rakensin työnhakutyökalun Pythonilla."
    assert unsupported_claims("Olen innokas pääsemään oppimaan Kubernetesia.", src) == []
    assert unsupported_claims("Olen luotettava, ahkera ja nopea oppija.", src) == []
    # osaamisen taso, kokemus ja tulokset liputetaan edelleen
    assert set(unsupported_claims("Olen kokenut ja erinomainen Python-kehittäjä.", src)) == {"kokenut", "erinomai"}
    assert unsupported_claims("Johdin tiimiä ja paransin suorituskykyä.", src)


def test_voice_rule_in_every_prompt():
    from rag import package
    for lang in ("fi", "en"):
        assert "PROFIILI" in package.VOICE[lang] or "PROFILE" in package.VOICE[lang]
    assert "lämmin" in package.SYSTEM["fi"] and "warm" in package.SYSTEM["en"]


def test_smartly_false_positives_are_not_flagged():
    """Oikeasta Smartly-luonnoksesta (28.11.) löytyneet väärät liputukset."""
    from rag.verify import check, tech_terms
    from rag.claims import unsupported_claims
    assert tech_terms("The question of how you notice a problem before users do got me hooked.") == []
    assert unsupported_claims("I like the tasks in the posting, such as improving pipeline reliability.", "", motivation=True) == []
    assert unsupported_claims("Teamwork suits me, and feedback helps me improve my work.", "") == []
    assert unsupported_claims("I improved the pipeline speed.", "")            # oma tulosväite liputetaan yhä
    prof = {"P1": "Netwatch: Docker Compose lab with webhook alerts. HotelReservationProgram: Jenkins pipeline."}
    for s in ["The Vulcan team builds the tools other engineers use every day, and that interests me.",
              "Devbox, Vault and Artifactory are new to me.", "That is why the program caught my attention.",
              "I want to learn how a developer platform is run for a whole company."]:
        c = check(s, prof, {"A1": "Devbox, Vault, Artifactory, developer platform"})[0]
        assert c.status == "ok", (s, c.reasons)


def test_tools_like_is_not_motivation():
    from rag.verify import check
    c = check("I know tools like Kubernetes.", {"P1": "Docker Compose"}, {"A1": "Kubernetes"})[0]
    assert c.status == "flag"                       # "like" vertailuna ei tee lauseesta motivaatiolausetta

"""The rule set must never contradict the QNX 8.0 C Library Reference it was built from."""
from ntoscout import rules as R
from ntoscout.scanner import api_db, qnx_headers


def test_api_rule_symbols_are_not_documented_for_qnx():
    db = api_db()
    documented = [s for r in R.API_RULES for s in r["symbols"] if s in db]
    assert documented == [], f"rule claims missing, but QNX 8.0 documents: {documented}"


def test_header_rules_not_documented_for_qnx():
    hs = qnx_headers()
    assert [h for h in R.HEADER_RULES if not h.endswith("/") and h in hs] == []


def test_rule_ids_unique_and_docs_are_https():
    ids = [r["id"] for r in R.API_RULES + R.IDENT_RULES + R.STRING_RULES]
    assert len(ids) == len(set(ids))
    for r in R.API_RULES + R.IDENT_RULES + R.STRING_RULES + list(R.EXTRA_RULE_DOCS.values()):
        assert r["docs"] and all(d.startswith("https://") for d in r["docs"])


def test_api_db_has_expected_shape():
    db = api_db()
    assert len(db) > 2000
    assert db["inotify_init"]["libs"][0] == "fsnotify"
    assert db["regcomp"]["libs"] == ["regex"]
    assert db["socket"]["libs"] == ["socket"]
    assert "c" in db["pthread_create"]["libs"]
    assert "MsgSend" in db and "ThreadCtl" in db

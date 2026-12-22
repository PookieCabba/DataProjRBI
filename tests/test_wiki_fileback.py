"""Tests for filing chat answers back into the wiki (chat/wiki_fileback.py and /api/wiki/save)."""

from datetime import date
import json
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import pytest

from api.main import app, reset_rate_limits
from chat import sessions, wiki_answerer
from chat.wiki_fileback import WikiSaveError, answer_page_path, save_answer_page
from chat.wiki_answerer import load_wiki_pages
from config import Config
from scripts.wiki_lint import lint_wiki

QUESTION = "How often is KYC updated for high-risk customers in this test?"
ANSWER = "At least once every two years [Para 42(1), p. 42]."


@pytest.fixture
def wiki(tmp_path: Path) -> Path:
    """Return a throwaway copy of the real wiki, so tests never write to ``wiki/``."""
    target = tmp_path / "wiki"
    shutil.copytree("wiki", target)
    return target


def _snapshot(wiki_dir: Path) -> dict[str, str]:
    return {
        p.relative_to(wiki_dir).as_posix(): p.read_text(encoding="utf-8")
        for p in wiki_dir.rglob("*.md")
    }


def test_save_writes_page_index_and_log_and_stays_lint_clean(wiki: Path) -> None:
    res = save_answer_page(QUESTION, ANSWER, ["42(1)"], wiki_dir=wiki, today=date(2026, 12, 22))
    assert res["status"] == "saved"
    page = (wiki / res["path"]).read_text(encoding="utf-8")
    for heading in ("## Question", "## Direct Answer", "## Supporting Provisions", "## Sources"):
        assert heading in page
    assert ANSWER in page
    assert res["path"] in (wiki / "index.md").read_text(encoding="utf-8")
    log = (wiki / "log.md").read_text(encoding="utf-8")
    assert f"## [2026-12-22] ingest | {QUESTION}" in log
    assert lint_wiki(wiki_dir=wiki) == []


def test_same_question_is_saved_only_once(wiki: Path) -> None:
    save_answer_page(QUESTION, ANSWER, ["42(1)"], wiki_dir=wiki)
    before = _snapshot(wiki)
    res = save_answer_page(QUESTION.upper(), "Other text.", ["42(1)"], wiki_dir=wiki)
    assert res["status"] == "already_saved"
    assert _snapshot(wiki) == before


def test_two_answers_share_one_index_table(wiki: Path) -> None:
    first = save_answer_page(QUESTION, ANSWER, ["42(1)"], wiki_dir=wiki)
    second = save_answer_page("Is a | b [ok]: yes?", "Yes.", ["28(3)"], wiki_dir=wiki)
    index = (wiki / "index.md").read_text(encoding="utf-8")
    assert first["path"] in index and second["path"] in index
    assert "_No pages yet._" not in index
    assert lint_wiki(wiki_dir=wiki) == []


def test_unverified_inline_citations_are_removed(wiki: Path) -> None:
    answer = "Rule A [Para 999, p. 1]. Rule B [Para 42(1), p. 42; Para 28(3), p. 36]."
    res = save_answer_page(QUESTION, answer, ["42(1)"], wiki_dir=wiki)
    page = (wiki / res["path"]).read_text(encoding="utf-8")
    assert "Rule A. Rule B. [Para 42(1), p. 42]" in page
    assert "999" not in page


def test_answer_without_verified_citation_is_rejected(wiki: Path) -> None:
    before = _snapshot(wiki)
    with pytest.raises(WikiSaveError):
        save_answer_page(QUESTION, ANSWER, ["999(9)"], wiki_dir=wiki)
    assert _snapshot(wiki) == before


def test_lint_failure_restores_every_file(wiki: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = _snapshot(wiki)
    results = iter([[], ["answers/x.md: broken"]])
    monkeypatch.setattr("chat.wiki_fileback.lint_wiki", lambda **kwargs: next(results))
    with pytest.raises(WikiSaveError):
        save_answer_page(QUESTION, ANSWER, ["42(1)"], wiki_dir=wiki)
    assert _snapshot(wiki) == before


def test_answers_are_loaded_only_when_asked(wiki: Path) -> None:
    res = save_answer_page(QUESTION, ANSWER, ["42(1)"], wiki_dir=wiki)
    assert res["path"] not in [p["path"] for p in load_wiki_pages(wiki)]
    assert res["path"] in [p["path"] for p in load_wiki_pages(wiki, include_answers=True)]


@pytest.fixture
def client(wiki: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    sessions.clear_all()
    reset_rate_limits()
    monkeypatch.setattr(wiki_answerer, "DEFAULT_WIKI_DIR", wiki)
    monkeypatch.setattr(
        "api.main.load_config",
        lambda: Config(
            gemini_api_key="test-key",
            llm_provider="gemini",
            llm_model="test-model",
            db_path=Path("data/nl2sql.db"),
            max_rows=500,
            query_timeout_seconds=10,
        ),
    )
    route = {"route": "rules", "standalone_question": QUESTION, "sub_questions": [], "reason": "x"}
    monkeypatch.setattr("chat.router.generate", lambda *args, **kwargs: json.dumps(route))
    return TestClient(app)


def _mock_answer(monkeypatch: pytest.MonkeyPatch, coverage: str) -> None:
    monkeypatch.setattr(
        "chat.orchestrator.get_rules_answer",
        lambda *args, **kwargs: {
            "answer": ANSWER,
            "citations": [{"para_path": "42(1)", "pages": "42"}],
            "unverified_citations": [],
            "coverage": coverage,
            "reason": "ok",
            "chunks_used": [],
            "wiki_pages": ["topics/periodic-kyc-updation.md"],
        },
    )


def test_api_saves_the_answer_given_in_chat(
    client: TestClient, wiki: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _mock_answer(monkeypatch, "full")
    chat = client.post("/api/chat", json={"session_id": "s1", "message": "high-risk KYC?"}).json()
    assert chat["can_save_to_wiki"] is True
    body = {"session_id": "s1", "question": chat["standalone_question"]}
    saved = client.post("/api/wiki/save", json=body)
    assert saved.status_code == 200
    assert saved.json()["status"] == "saved"
    assert saved.json()["path"] == answer_page_path(QUESTION)
    assert "topics/periodic-kyc-updation.md" in (wiki / saved.json()["path"]).read_text("utf-8")
    assert client.post("/api/wiki/save", json=body).json()["status"] == "already_saved"


def test_api_refuses_partial_unknown_and_other_session_answers(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _mock_answer(monkeypatch, "partial")
    chat = client.post("/api/chat", json={"session_id": "s1", "message": "high-risk KYC?"}).json()
    assert chat["can_save_to_wiki"] is False
    body = {"session_id": "s1", "question": QUESTION}
    assert client.post("/api/wiki/save", json=body).status_code == 404
    _mock_answer(monkeypatch, "full")
    client.post("/api/chat", json={"session_id": "s1", "message": "high-risk KYC?"})
    other = {"session_id": "s2", "question": QUESTION}
    assert client.post("/api/wiki/save", json=other).status_code == 404

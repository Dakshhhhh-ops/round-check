"""Local-only is a privacy choice: whatever happens to Ollama, no text may go to a hosted provider."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from roundcheck import llm  # noqa: E402
from test_api import api, client, confirm_body  # noqa: E402
from test_background_read import GUESS, until  # noqa: E402
from web.backend import flow  # noqa: E402


@pytest.fixture
def net(monkeypatch, tmp_path):
    """Hosted keys are set and Ollama can be stopped; every outgoing AI request is recorded, none is sent."""
    state = {"up": True, "urls": []}

    def post(url, **kw):
        state["urls"].append(url)
        raise llm.requests.ConnectionError("no network in tests")

    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setenv(k, "fake-key")
    monkeypatch.setenv("ROUNDCHECK_CACHE_DIR", str(tmp_path))  # an empty cache, not this laptop's
    monkeypatch.setattr(flow, "ollama_running", lambda: state["up"])
    monkeypatch.setattr(llm, "ollama_up", lambda: state["up"])
    monkeypatch.setattr(llm.requests, "post", post)
    return state


def new_session():
    return client.post("/api/sessions").json()["session_id"]


def hosted(net):
    return [u for u in net["urls"] if "127.0.0.1" not in u]


def local_session():
    sid = new_session()
    assert api("PUT", sid, "/settings", json={"mode": "local"}).json()["mode"] == "local"
    return sid


def finish(sid):
    """Sample, guesses, terms, report (reads the deck) and a what-if question: every place that can call an AI."""
    assert api("POST", sid, "/sample").status_code == 200
    api("POST", sid, "/guesses", json=GUESS)
    view = until(lambda: (v := api("GET", sid, "/terms").json()).get("documents") and v, 20)
    assert api("POST", sid, "/terms/confirm", json=confirm_body(view)).status_code == 200
    assert api("POST", sid, "/reveal", json={}).status_code == 200
    until(lambda: "summary" in api("GET", sid, "/report").json(), 20)
    api("POST", sid, "/whatif/plan", json={"question": "What if participation is capped at 2x?"})
    until(lambda: api("GET", sid, "/whatif").json().get("status") != "reading", 20)


def test_the_recorder_sees_hosted_calls(net):
    finish(new_session())  # hosted mode: proves the two tests below can fail
    assert hosted(net)


def test_ollama_stopping_turns_ai_off_and_never_goes_hosted(net):
    sid = local_session()
    net["up"] = False
    finish(sid)
    assert hosted(net) == []
    snap = api("GET", sid, "").json()
    assert snap["settings"]["mode"] == "no_llm"
    assert any("Ollama stopped" in n for n in snap["notices"])
    net["up"] = True  # coming back does not switch AI on again by itself
    assert api("GET", sid, "").json()["settings"]["mode"] == "no_llm"


def test_ollama_failing_while_it_reads_never_goes_hosted(net):
    finish(local_session())
    assert net["urls"] and hosted(net) == []


def test_mode_changing_between_two_checks_passes_no_keys(net):
    s = flow.Session()
    s.keys, s.mode = {"groq": "typed-key"}, "local"
    assert s.use_llm()
    net["up"] = False
    assert s.llm_kwargs() == {"api_keys": {}, "local_only": True}

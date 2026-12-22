"""ClearLease AI features (ai.py) and the Groq provider. A scripted fake model stands in for Groq,
so these tests check what code does with model output: verify, drop, block, compare."""
import io
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

import ai
import db
import api
import llm
from scripts.seed_db import seed
from tests.test_api import MANAGER, TENANT, app_env, login  # noqa: F401  (fixture)


class FakeLLM:
    name = "fake"

    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def complete_json(self, task, system, user, schema):
        self.calls.append((task, user))
        a = self.answers[task]
        return a(user) if callable(a) else a


@pytest.fixture
def conn(tmp_path):
    return seed(tmp_path / "ai.db")


@pytest.fixture
def fake(monkeypatch):
    def use(**answers):
        model = FakeLLM(**answers)
        monkeypatch.setattr(llm, "get_llm", lambda provider=None: model)
        return model
    return use


# --- intake -------------------------------------------------------------------------------
def test_mock_intake_finds_repeat_with_verified_quote(conn, monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    d = ai.intake(conn, "4B", "The living room ceiling is dripping again after the rain.")
    assert d["simulated"] and d["category"] == "water leak" and d["room"] == "living room"
    assert d["recurrence"]["id"] == "MR-48213-1" and d["recurrence"]["verified"]


def test_intake_drops_invented_quote_and_bad_values(conn, fake):
    fake(intake={"title": "Leak again", "room": "attic", "category": "roofing", "urgency": "panic",
                 "recurrence": {"request_id": "MR-48213-1", "quote": "Water pours through the roof every night."}})
    d = ai.intake(conn, "4B", "Leak again in the living room.")
    assert d["recurrence"] is None
    assert (d["room"], d["category"], d["urgency"]) == ("", "", "routine")
    assert d["simulated"] is False


def test_intake_never_links_another_units_request(conn, fake):
    fake(intake={"title": "Tap drips", "recurrence": {"request_id": "MR-47410-1",
                                                       "quote": "The bathroom tap drips all night even when it's turned off hard."}})
    assert ai.intake(conn, "4B", "My bathroom tap drips.")["recurrence"] is None


def test_intake_accepts_real_quote(conn, fake):
    fake(intake={"title": "Ceiling leak", "room": "living room", "category": "water leak", "urgency": "urgent",
                 "recurrence": {"request_id": "MR-48213-1", "quote": "The living room ceiling leaks when it rains."}})
    d = ai.intake(conn, "4B", "Ceiling leaking again.")
    assert d["recurrence"]["quote"] == "The living room ceiling leaks when it rains."


# --- lease answers ------------------------------------------------------------------------
def test_lease_answer_keeps_only_verified_quotes(conn, fake):
    fake(lease_qa={"covered": True, "answer": "Smoking isn't allowed.",
                   "quotes": [{"clause_number": 14, "quote": "Smoking is not permitted in the apartment or anywhere in the building."},
                              {"clause_number": 14, "quote": "Smoking is allowed on balconies after 9 PM."}]})
    a = ai.ask_lease(conn, "Can I smoke?")
    assert a["covered"] and [c["quote"] for c in a["clauses"]] == ["Smoking is not permitted in the apartment or anywhere in the building."]


def test_lease_answer_without_verified_quote_becomes_not_covered(conn, fake):
    fake(lease_qa={"covered": True, "answer": "Yes, there's a gym on the ground floor.",
                   "quotes": [{"clause_number": 27, "quote": "Tenants may use the gym on the ground floor."}]})
    a = ai.ask_lease(conn, "Is there a gym?")
    assert a == {"covered": False, "answer": ai.NOT_COVERED, "clauses": [], "simulated": False}


def test_lease_quote_with_wrong_number_is_rejected(conn, fake):
    fake(lease_qa={"covered": True, "answer": "Rent is $1,950.",
                   "quotes": [{"clause_number": 1, "quote": "Rent is $1,950 per month, due on the first day of each month and paid through the online portal."}]})
    assert ai.ask_lease(conn, "How much is rent?")["covered"] is False


# --- fine check ---------------------------------------------------------------------------
SMOKE = {"clause_number": 14, "covers": "yes",
         "quote": "Smoking is not permitted in the apartment or anywhere in the building. Management may charge a fine of up to $100 for each occurrence."}


def test_fine_amount_is_compared_by_code_not_sent_to_model(conn, fake):
    model = fake(fine_check=SMOKE, fine_explain={"explanation": "Smoking isn't allowed. Clause 14 allows up to $100."})
    assert ai.check_fine(conn, 300, "Smoking on the balcony")["outcome"] == "exceeds_max"
    ok = ai.check_fine(conn, 75, "Smoking on the balcony")
    assert ok["outcome"] == "supported" and ok["verified"] and ok["explanation"].endswith("$100.")
    fine_prompts = [u for t, u in model.calls if t == "fine_check"]
    assert all("300" not in u.split("WHAT HAPPENED")[1] and "75" not in u.split("WHAT HAPPENED")[1] for u in fine_prompts)


def test_fine_with_invented_quote_is_blocked(conn, fake):
    fake(fine_check={"clause_number": 11, "covers": "yes", "quote": "Bikes in hallways carry a fine of up to $200."})
    r = ai.check_fine(conn, 50, "Bike in the hallway")
    assert r["outcome"] == "no_clause" and "isn't in your lease" in r["detail"]


def test_fine_partly_is_vague_and_no_is_blocked(conn, fake):
    fake(fine_check={"clause_number": 11, "covers": "partly", "quote": "Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or stairways, and Management may remove them without notice."})
    assert ai.check_fine(conn, 50, "Bike in the hallway")["outcome"] == "vague"
    fake(fine_check={"clause_number": None, "covers": "no", "closest_clause_number": 27})
    r = ai.check_fine(conn, 50, "Didn't shovel the steps")
    assert r["outcome"] == "no_clause" and r["closest"] == "Clause 27, Parking and Storage."


def test_fine_yes_over_a_sentence_without_a_fine_is_vague(conn, fake):
    # seen live: the model said clause 11 fully covers a bike in the hallway, quoting the sentence
    # that bans bikes. Clause 11's $500 fine is for trash removal, so code must not call it supported.
    fake(fine_check={"clause_number": 11, "covers": "yes", "quote": "Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or stairways, and Management may remove them without notice."})
    r = ai.check_fine(conn, 50, "Bike stored in the hallway")
    assert r["outcome"] == "vague" and "explanation" not in r


def test_explanation_with_made_up_amount_falls_back(conn, fake):
    fake(fine_check=SMOKE, fine_explain={"explanation": "Smoking is banned. You owe $250."})
    r = ai.check_fine(conn, 100, "Smoking inside")
    assert "$250" not in r["explanation"] and "$100" in r["explanation"]


# --- assistant ----------------------------------------------------------------------------
def test_assistant_routes(conn, fake):
    fake(assistant_route=lambda u: {"intent": "lease_question"} if "?" in u else {"intent": "new_problem"},
         lease_qa={"covered": False, "answer": "", "quotes": []},
         intake={"title": "Sink leaks", "room": "kitchen", "category": "plumbing", "urgency": "urgent"})
    assert ai.assistant(conn, "4B", "Is there a gym?")["kind"] == "lease"
    d = ai.assistant(conn, "4B", "The kitchen sink leaks under the cabinet")
    assert d["kind"] == "draft" and d["category"] == "plumbing" and d["description"].startswith("The kitchen sink")


def test_assistant_reply_is_trimmed_and_has_fallback(conn, fake):
    fake(assistant_route={"intent": "other", "reply": ""})
    assert ai.assistant(conn, "4B", "hello there friend")["text"] == ai.HELP


# --- API, end to end (mock provider) ---------------------------------------------------
def test_manager_fine_flow(app_env):
    c = login(TestClient(api.app), MANAGER)
    ok = c.post("/api/fines/check", data={"unit": "4B", "amount": "100", "reason": "Trash bags left in the hallway"}).json()
    assert ok["outcome"] == "supported" and ok["check_id"]
    assert c.post("/api/fines", data={"check_id": "made-up"}).status_code == 400
    issued = c.post("/api/fines", data={"check_id": ok["check_id"]}).json()
    assert issued["status"] == "issued" and issued["clause"]["number"] == 11 and issued["verified"]
    assert c.post("/api/fines", data={"check_id": ok["check_id"]}).status_code == 400  # one check, one fine

    bike = c.post("/api/fines/check", data={"unit": "2A", "amount": "75", "reason": "Bike stored in the hallway"}).json()
    assert bike["outcome"] == "vague"
    assert c.post("/api/fines", data={"check_id": bike["check_id"]}).status_code == 400  # must confirm
    assert c.post("/api/fines", data={"check_id": bike["check_id"], "confirm": "1", "clause_number": "11"}).json()["unit_id"] == "2A"

    blocked = c.post("/api/fines/check", data={"unit": "4B", "amount": "50", "reason": "Didn't shovel the front steps"}).json()
    assert blocked["outcome"] == "no_clause" and "check_id" not in blocked
    assert "blocked" in {f["status"] for f in c.get("/api/fines").json()}
    assert c.post("/api/fines/check", data={"unit": "N-101", "amount": "50", "reason": "Trash"}).status_code == 400

    c.post("/api/logout"); login(c, TENANT)
    tenant_fines = c.get("/api/fines").json()
    assert "blocked" not in {f["status"] for f in tenant_fines}
    assert any(f["reason"] == "Trash bags left in the hallway" for f in tenant_fines)
    assert c.post("/api/fines/check", data={"unit": "4B", "amount": "10", "reason": "x"}).status_code == 403


def test_tenant_ai_endpoints(app_env):
    c = login(TestClient(api.app), TENANT)
    d = c.post("/api/intake", data={"description": "The living room ceiling is dripping again"}).json()
    assert d["recurrence"]["id"] == "MR-48213-1"
    a = c.post("/api/lease/ask", data={"question": "Is there a gym I can use?"}).json()
    assert a["covered"] is False and a["answer"] == ai.NOT_COVERED
    assert c.post("/api/assistant", data={"message": "Who pays for pest control?"}).json()["kind"] == "lease"


def test_missing_groq_key_is_a_clear_error(app_env, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    c = login(TestClient(api.app), TENANT)
    res = c.post("/api/lease/ask", data={"question": "Can I smoke?"})
    assert res.status_code == 502 and "GROQ_API_KEY" in res.json()["detail"]


# --- Groq provider ------------------------------------------------------------------------
class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_groq_provider_request_and_parse(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    sent = {}

    def fake_urlopen(req, timeout):
        sent["body"], sent["auth"] = json.loads(req.data), req.headers["Authorization"]
        return FakeResponse(json.dumps({"choices": [{"message": {"content": '{"intent": "other", "reply": "Hi"}'}}]}).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    out = llm.GroqLLM().complete_json("assistant_route", "Classify.", "hello", {"type": "object"})
    assert out == {"intent": "other", "reply": "Hi"}
    assert sent["auth"] == "Bearer test-key" and sent["body"]["response_format"] == {"type": "json_object"}
    assert sent["body"]["model"] == llm.GroqLLM.DEFAULT_MODEL and sent["body"]["temperature"] == 0
    assert "JSON schema" in sent["body"]["messages"][0]["content"]


def test_groq_rate_limit_and_bad_json(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    def limited(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr("urllib.request.urlopen", limited)
    with pytest.raises(llm.LLMError, match="busy"):
        llm.GroqLLM().complete_json("t", "s", "u", {})
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda req, timeout: FakeResponse(b'{"choices": [{"message": {"content": "not json"}}]}'))
    with pytest.raises(llm.LLMError, match="valid JSON"):
        llm.GroqLLM().complete_json("t", "s", "u", {})


def test_groq_retries_a_short_rate_limit_once(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "only-model")  # no fallback: the wait-and-retry path
    llm.GroqLLM._cache.clear()
    slept, calls = [], []
    monkeypatch.setattr("time.sleep", lambda s: slept.append(s))

    def flaky(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            body = b'{"error": {"message": "Rate limit reached ... Please try again in 2.5s."}}'
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(body))
        return FakeResponse(b'{"choices": [{"message": {"content": "{\\"ok\\": 1}"}}]}')

    monkeypatch.setattr("urllib.request.urlopen", flaky)
    assert llm.GroqLLM().complete_json("t", "retry", "u", {}) == {"ok": 1}
    assert len(calls) == 2 and slept and 2.5 <= slept[0] < 3


def test_groq_long_rate_limit_fails_fast(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    llm.GroqLLM._cache.clear()
    monkeypatch.setattr("time.sleep", lambda s: pytest.fail("should not wait"))

    def limited(req, timeout):
        body = b'{"error": {"message": "Please try again in 1m20s."}}'
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(body))

    monkeypatch.setattr("urllib.request.urlopen", limited)
    with pytest.raises(llm.LLMError, match="busy"):
        llm.GroqLLM().complete_json("t", "long", "u", {})


def test_groq_same_prompt_answered_from_cache(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    llm.GroqLLM._cache.clear()
    calls = []

    def once(req, timeout):
        calls.append(1)
        return FakeResponse(b'{"choices": [{"message": {"content": "{\\"clauses\\": [1]}"}}]}')

    monkeypatch.setattr("urllib.request.urlopen", once)
    first = llm.GroqLLM().complete_json("t", "cache", "same question", {})
    first["clauses"].append(99)  # a caller changing its copy must not change the cache
    assert llm.GroqLLM().complete_json("t", "cache", "same question", {}) == {"clauses": [1]}
    llm.GroqLLM().complete_json("t", "cache", "another question", {})
    assert len(calls) == 2


# The model only sees the clauses that share words with the question. If the right clause is
# missed, the answer turns into "not covered", so every example question and fine reason must
# still reach its clause.
SELECTION_CASES = [
    ("Who pays for pest control?", {21}), ("Can I keep a bike in the hallway?", {11}),
    ("How long do repairs take?", {4}), ("When is rent due and what is the late fee?", {1}),
    ("Can the landlord enter without notice?", {29}), ("Can I get my deposit back?", {2}),
    ("Are there quiet hours?", {17}), ("Can I smoke on the balcony?", {14}), ("Can I hang pictures on the wall?", {7}),
    ("Can I have a dog?", {16}), ("Can I sublet my room on Airbnb?", {24, 25}), ("My heater is broken, who fixes it?", {4, 6}),
    ("Can I charge my electric scooter inside?", {20}), ("What happens if I move out late?", {33}),
    ("How do I break my lease early?", {35}), ("Do I need renter's insurance?", {30}), ("Can I change the locks?", {23}),
    ("Who shovels the snow?", {27}), ("Can I grill on the roof deck?", {18}),
    ("Trash bags left in the hallway", {11}), ("Smoking on the balcony", {14}), ("Bike stored in the hallway", {11}),
    ("Didn't shovel the front steps", {27}), ("Disabled the smoke detector", {12}), ("Loud party after midnight", {17}),
    ("Kept a cat without permission", {16}), ("Went up on the roof", {13}), ("Put LED strip lights on the bedroom wall", {8}),
    ("No shower curtain at inspection", {9}), ("Rented the unit on Airbnb for a weekend", {25}),
]


@pytest.mark.parametrize("question,expected", SELECTION_CASES)
def test_relevant_clauses_reach_the_right_clause(question, expected):
    clauses = db.parse_lease(open("sample_data/lease.md", encoding="utf-8").read())
    picked = {c["number"] for c in ai._relevant_clauses(clauses, question)}
    assert expected <= picked and len(picked) <= ai.LEASE_CLAUSES_SENT


def test_lease_prompt_is_much_smaller_and_lists_every_title():
    clauses = db.parse_lease(open("sample_data/lease.md", encoding="utf-8").read())
    prompt = ai._lease_for(clauses, "Who pays for pest control?")
    assert len(prompt) < len(ai._clauses_text(clauses)) / 2
    assert all(f"{c['number']}. {c['title']}" in prompt for c in clauses)
    assert "no clause shares words" in ai._lease_for(clauses, "Is there a gym I can use?")


def test_groq_falls_back_to_next_model_when_busy(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    llm.GroqLLM._cache.clear()
    tried = []

    def first_busy(req, timeout):
        model = json.loads(req.data)["model"]
        tried.append(model)
        if model == llm.GroqLLM.DEFAULT_MODELS[0]:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b'{"error": {}}'))
        assert json.loads(req.data).get("reasoning_effort") == "low"  # gpt-oss keeps its reasoning short
        return FakeResponse(b'{"choices": [{"message": {"content": "{\\"ok\\": 2}"}}]}')

    monkeypatch.setattr("urllib.request.urlopen", first_busy)
    assert llm.GroqLLM().complete_json("t", "fallback", "u", {}) == {"ok": 2}
    assert tried == list(llm.GroqLLM.DEFAULT_MODELS[:2])


def test_groq_skips_a_retired_model_but_stops_on_a_bad_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "old-model, new-model")
    llm.GroqLLM._cache.clear()

    def retired(req, timeout):
        if json.loads(req.data)["model"] == "old-model":
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b"model_decommissioned"))
        return FakeResponse(b'{"choices": [{"message": {"content": "{\\"ok\\": 3}"}}]}')

    llm.GroqLLM._unavailable.clear()
    monkeypatch.setattr("urllib.request.urlopen", retired)
    assert llm.GroqLLM().complete_json("t", "retired", "u", {}) == {"ok": 3}
    asked = []
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: (asked.append(json.loads(req.data)["model"]),
                        FakeResponse(b'{"choices": [{"message": {"content": "{}"}}]}'))[1])
    llm.GroqLLM().complete_json("t", "retired-again", "u", {})
    assert asked == ["new-model"]  # the missing model isn't asked again
    llm.GroqLLM._unavailable.clear()

    calls = []

    def bad_key(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr("urllib.request.urlopen", bad_key)
    with pytest.raises(llm.LLMError, match="rejected the API key"):
        llm.GroqLLM().complete_json("t", "badkey", "u", {})
    assert len(calls) == 1


def test_env_file_loader(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\n\nCL_T_A=groq\nCL_T_B="quoted value"\nexport CL_T_C=x  # note\n'
                   "CL_T_D=from-file\nnot a setting\n", encoding="utf-8")
    for name in ("CL_T_A", "CL_T_B", "CL_T_C"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CL_T_D", "from-shell")  # a real environment variable wins
    names = llm.load_env_file(env)
    import os
    assert sorted(names) == ["CL_T_A", "CL_T_B", "CL_T_C"]
    assert (os.environ["CL_T_A"], os.environ["CL_T_B"], os.environ["CL_T_C"]) == ("groq", "quoted value", "x")
    assert os.environ["CL_T_D"] == "from-shell"
    for name in names:
        monkeypatch.delenv(name)
    assert llm.load_env_file(tmp_path / "missing.env") == []


def test_tests_ignore_the_project_env_file():
    import os
    assert os.environ.get("CLEARLEASE_IGNORE_ENV_FILE") == "1" and not os.environ.get("GROQ_API_KEY")

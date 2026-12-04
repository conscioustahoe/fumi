import json

from conftest import H

STEPS = [
    {"op": "make_thing", "body": '{"name": "a"}', "captures": {"thing_id": "id"}, "expect": {"status": 201}},
    {"op": "get_thing", "params": {"thing_id": "{{thing_id}}"}},
]


def create(c, name="Make and read", steps=STEPS):
    r = c.post("/api/flows", headers=H, json={"name": name, "steps": steps})
    assert r.status_code == 200, r.text
    return r.json()


def test_flows_are_files_in_the_repo(client, repo):
    out = create(client)
    assert out["flow"] == "make-and-read"
    saved = json.loads((repo / "fumi" / "flows" / "make-and-read.json").read_text())
    assert saved["steps"][0]["body"] == {"name": "a"}  # stored as JSON so it diffs well
    assert out["workspace"]["flows"][0]["name"] == "Make and read"
    assert create(client)["flow"] == "make-and-read-2"  # never over an existing one


def test_a_body_with_a_bare_variable_stays_text(client, repo):
    create(client, steps=[{"op": "make_thing", "body": '{"n": {{n}}}'}])
    saved = json.loads((repo / "fumi" / "flows" / "make-and-read.json").read_text())
    assert saved["steps"][0]["body"] == '{"n": {{n}}}'


def test_bad_flows_are_refused_or_shown(client, repo):
    assert client.post("/api/flows", headers=H, json={"name": " ", "steps": []}).status_code == 400
    bad = client.post("/api/flows", headers=H, json={"name": "x", "steps": [{"op": "a", "captures": {"no spaces": "id"}}]})
    assert bad.status_code == 400
    (repo / "fumi" / "flows").mkdir(parents=True, exist_ok=True)
    (repo / "fumi" / "flows" / "broken.json").write_text("{")
    ws = client.post("/api/reload", headers=H).json()
    assert ws["flows"][0]["id"] == "broken" and "error" in ws["flows"][0]
    assert client.put("/api/flows/Bad.Id", headers=H, json={"name": "x"}).status_code == 400


def test_run_passes_values_between_steps(client, service):
    fake = service({("POST", "/things"): (201, {"id": "t9"}), ("GET", "/things/t9"): (200, {"id": "t9"})})
    create(client)
    run = client.post("/api/flows/make-and-read/run", headers=H, json={"env": "local"}).json()
    assert run["ok"] and run["captured"] == {"thing_id": "t9"}
    assert [s["ok"] for s in run["steps"]] == [True, True]
    assert fake.sent[1].path == "/things/t9"


def test_run_stops_at_the_first_failure(client, service):
    service({("POST", "/things"): (200, {"id": "t9"})})
    create(client)
    run = client.post("/api/flows/make-and-read/run", headers=H, json={"env": "local"}).json()
    assert not run["ok"] and len(run["steps"]) == 1 and "expected 201" in run["steps"][0]["why"]


def test_a_run_uses_and_keeps_captured_values(client, service):
    fake = service({("GET", "/things/t1"): (200, {"id": "t1", "owner": "o4"})})
    create(client, steps=[{"op": "get_thing", "params": {"thing_id": "{{thing_id}}"}, "captures": {"owner_id": "owner"}}])
    client.put("/api/captured/thing_id", headers=H, json={"value": "t1"})
    run = client.post("/api/flows/make-and-read/run", headers=H, json={"env": "local"}).json()
    assert run["ok"] and fake.sent[0].path == "/things/t1"
    assert run["captured"] == {"owner_id": "o4"}
    assert client.get("/api/session", headers=H).json()["workspace"]["captured"] == {"thing_id": "t1", "owner_id": "o4"}


def test_protected_env_asks_once_before_anything_is_sent(client, service):
    fake = service({("POST", "/things"): (201, {"id": "t9"}), ("GET", "/things/t9"): (200, {})})
    client.put("/api/envs/prod", headers=H, json={"base_url": "http://prod", "protected": True})
    create(client)
    assert client.post("/api/flows/make-and-read/run", headers=H, json={"env": "prod"}).status_code == 428
    assert fake.sent == []
    assert client.post("/api/flows/make-and-read/run", headers=H, json={"env": "prod", "confirm": "prod"}).json()["ok"]


def test_single_sends_capture_for_later(client, service):
    service({("POST", "/things"): (201, {"id": "t5"}), ("GET", "/things/t5"): (200, {"id": "t5"})})
    sent = client.post("/api/send", headers=H, json={"env": "local", "op": "make_thing", "body": "{}",
                                                     "captures": {"thing_id": "id"}}).json()
    assert sent["captured"] == {"thing_id": "t5"}
    again = client.post("/api/send", headers=H, json={"env": "local", "op": "get_thing",
                                                      "params": {"thing_id": "{{thing_id}}"}}).json()
    assert again["status"] == 200
    assert client.delete("/api/captured", headers=H).json()["captured"] == {}


def test_env_values_fill_variables(client, service):
    fake = service({("GET", "/things/e7"): (200, {})})
    client.put("/api/envs/local", headers=H, json={"base_url": "http://localhost:8000", "values": {"tid": "e7"}})
    out = client.post("/api/send", headers=H, json={"env": "local", "op": "get_thing", "params": {"thing_id": "{{tid}}"}})
    assert out.json()["status"] == 200 and fake.sent[0].path == "/things/e7"


def test_set_a_value_picked_from_a_response(client):
    assert client.put("/api/captured/payee_id", headers=H, json={"value": "p1"}).json()["captured"] == {"payee_id": "p1"}
    assert client.put("/api/captured/bad name", headers=H, json={"value": "p1"}).status_code == 400


def test_forget_one_captured_value(client):
    client.put("/api/captured/a", headers=H, json={"value": "1"})
    client.put("/api/captured/b", headers=H, json={"value": "2"})
    assert client.delete("/api/captured/a", headers=H).json()["captured"] == {"b": "2"}
    assert client.delete("/api/captured/a", headers=H).json()["captured"] == {"b": "2"}

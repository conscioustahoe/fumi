import json

from conftest import H


def put(c, name, **env):
    return c.put(f"/api/envs/{name}", headers=H, json=env)


def test_default_local_env(client):
    ws = client.get("/api/session", headers=H).json()["workspace"]
    assert ws["env"] == "local" and [e["name"] for e in ws["envs"]] == ["local"]
    assert ws["base_url"] == "http://localhost:8000"


def test_shared_half_goes_to_the_repo_and_private_half_stays_home(client, repo, tmp_path):
    put(client, "dev01", base_url="https://dev01.example.com/", auth={"type": "browser", "login_path": "superuser/login"},
        browser="arc", values={"entity_id": "ent_1"})
    shared = json.loads((repo / "fumi" / "project.json").read_text())["environments"]
    dev = next(e for e in shared if e["name"] == "dev01")
    assert dev == {"name": "dev01", "base_url": "https://dev01.example.com", "protected": False,
                   "auth": {"type": "browser", "login_path": "/superuser/login"}}
    assert "arc" not in (repo / "fumi" / "project.json").read_text()
    assert "ent_1" not in (repo / "fumi" / "project.json").read_text()
    env = next(e for e in client.get("/api/session", headers=H).json()["workspace"]["envs"] if e["name"] == "dev01")
    assert env["auth"]["browser"] == "arc" and env["values"] == {"entity_id": "ent_1"}


def test_active_env_is_personal(client, repo):
    put(client, "dev01", base_url="https://dev01.example.com")
    assert client.put("/api/env/active", headers=H, json={"name": "dev01"}).json()["env"] == "dev01"
    assert "active" not in (repo / "fumi" / "project.json").read_text()


def test_protected_env_needs_confirmation_for_writes(client, service):
    service({("POST", "/things"): (201, {"id": "t1"}), ("GET", "/things/t1"): (200, {"id": "t1"})})
    assert put(client, "prod", base_url="http://127.0.0.1:9", protected=True).status_code == 200
    req = {"env": "prod", "op": "make_thing", "body": "{}"}
    assert client.post("/api/send", headers=H, json=req).status_code == 428
    assert client.post("/api/send", headers=H, json={**req, "confirm": "wrong"}).status_code == 428
    assert client.post("/api/send", headers=H, json={**req, "confirm": "prod"}).json()["status"] == 201
    read = {"env": "prod", "op": "get_thing", "params": {"thing_id": "t1"}}
    assert client.post("/api/send", headers=H, json=read).json()["status"] == 200


def test_bad_env_input_is_rejected(client):
    assert put(client, "no spaces", base_url="http://x").status_code == 400
    assert put(client, "dev", base_url="ftp://x").status_code == 400
    assert put(client, "dev", base_url="http://x", values={"bad name": "1"}).status_code == 400
    assert client.delete("/api/envs/local", headers=H).status_code == 400  # the last one stays
    assert client.delete("/api/envs/nope", headers=H).status_code == 404


def test_secret_values_never_returned(client, repo):
    put(client, "local", base_url="http://127.0.0.1:9", auth={"type": "api_key"})
    ws = client.put("/api/envs/local/secrets/api_key", headers=H, json={"value": "sk-very-secret"}).json()
    assert ws["envs"][0]["secrets"] == ["api_key"]
    assert "sk-very-secret" not in client.get("/api/session", headers=H).text
    assert "sk-very-secret" not in (repo / "fumi" / "project.json").read_text()


def test_missing_api_key_explains(client):
    put(client, "local", base_url="http://127.0.0.1:9", auth={"type": "api_key"})
    out = client.post("/api/send", headers=H, json={"env": "local", "op": "make_thing"}).json()
    assert out["auth_error"] and "No API key" in out["error"]


def test_signed_in_at_keeps_just_the_site(client, repo):
    auth = {"type": "browser", "signed_in_at": "https://app.example.com/login"}
    assert put(client, "prod", base_url="https://api.example.com", auth=auth).status_code == 200
    shared = json.loads((repo / "fumi" / "project.json").read_text())["environments"]
    assert next(e for e in shared if e["name"] == "prod")["auth"] == {"type": "browser", "signed_in_at": "app.example.com"}
    assert put(client, "prod", base_url="https://api.example.com", auth={"type": "browser", "signed_in_at": "a b"}).status_code == 400

import json

from fastapi.testclient import TestClient

from conftest import BASE, H, SPEC, git
from fumi import project
from fumi.server import create_app


def snapshot(c):
    return c.get("/api/session", headers=H).json()["workspace"]


def test_open_folder_finds_the_spec(client, repo):
    ws = snapshot(client)
    assert ws["name"] == "svc" and ws["branch"] == "main" and ws["folder"] == str(repo)
    assert ws["spec"] == {"kind": "file", "where": "openapi.json"}
    assert sorted(o["id"] for o in ws["ops"]) == ["get_thing", "make_thing"]


def test_open_a_file_opens_its_repo(repo):
    (repo / "api").mkdir()
    (repo / "api" / "spec.json").write_text(json.dumps(SPEC))
    with TestClient(create_app(), base_url=BASE) as c:
        ws = c.post("/api/open", headers=H, json={"path": str(repo / "api" / "spec.json")}).json()
    assert ws["folder"] == str(repo) and ws["spec"]["where"] == "api/spec.json"


def test_open_rejects_missing_path(client, tmp_path):
    assert client.post("/api/open", headers=H, json={"path": str(tmp_path / "nope")}).status_code == 400


def test_folder_without_spec_says_so(tmp_path):
    (tmp_path / "empty").mkdir()
    with TestClient(create_app(), base_url=BASE) as c:
        ws = c.post("/api/open", headers=H, json={"path": str(tmp_path / "empty")}).json()
    assert ws["spec"] is None and "No OpenAPI file" in ws["error"]


def test_find_spec_skips_dependencies(tmp_path):
    (tmp_path / "node_modules" / "x").mkdir(parents=True)
    (tmp_path / "node_modules" / "x" / "openapi.json").write_text("{}")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "openapi.json").write_text("{}")
    assert project.find_spec(tmp_path) == "docs/openapi.json"


def test_broken_spec_keeps_last_good(client, repo):
    (repo / "openapi.json").write_text("{")
    ws = client.post("/api/reload", headers=H).json()
    assert "not valid JSON" in ws["error"]
    assert len(ws["ops"]) == 2 and ws["good"]["branch"] == "main"


def test_follows_branch_on_reload(client, repo):
    git(repo, "checkout", "-q", "-b", "feature")
    spec = {**SPEC, "paths": {**SPEC["paths"], "/other": {"get": {"operationId": "other"}}}}
    (repo / "openapi.json").write_text(json.dumps(spec))
    ws = client.post("/api/reload", headers=H).json()
    assert ws["branch"] == "feature" and "other" in [o["id"] for o in ws["ops"]]


def test_outside_git(tmp_path):
    (tmp_path / "plain").mkdir()
    (tmp_path / "plain" / "openapi.json").write_text(json.dumps(SPEC))
    with TestClient(create_app(), base_url=BASE) as c:
        ws = c.post("/api/open", headers=H, json={"path": str(tmp_path / "plain")}).json()
    assert ws["git"] is False and ws["branch"] == "-" and ws["name"] == "plain"


def test_spec_source_is_shared_in_the_repo(client, repo):
    (repo / "specs").mkdir()
    (repo / "specs" / "v2.json").write_text(json.dumps({**SPEC, "paths": {}}))
    ws = client.put("/api/spec-source", headers=H, json={"kind": "file", "where": "specs/v2.json"}).json()
    assert ws["spec"]["where"] == "specs/v2.json" and ws["ops"] == []
    assert json.loads((repo / "fumi" / "project.json").read_text())["spec"] == {"file": "specs/v2.json"}
    outside = client.put("/api/spec-source", headers=H, json={"kind": "file", "where": "../x.json"})
    assert outside.status_code == 400


def test_spec_from_the_service(client, service):
    fake = service({("GET", "/openapi.json"): (200, SPEC)})
    ws = client.put("/api/spec-source", headers=H, json={"kind": "url", "where": "openapi.json"}).json()
    assert ws["spec"] == {"kind": "url", "where": "/openapi.json"} and len(ws["ops"]) == 2
    assert fake.sent[-1].path == "/openapi.json"


def test_service_spec_errors_explain(client, service):
    service({("GET", "/openapi.json"): (401, {"detail": "no"})})
    ws = client.put("/api/spec-source", headers=H, json={"kind": "url", "where": "/openapi.json"}).json()
    assert "answered 401" in ws["error"] and len(ws["ops"]) == 2  # the last good spec stays


def test_broken_project_json_keeps_going(client, repo):
    (repo / "fumi").mkdir()
    (repo / "fumi" / "project.json").write_text("{")
    ws = client.post("/api/reload", headers=H).json()
    assert "not valid JSON" in ws["project_error"] and ws["env"] == "local"
    r = client.put("/api/envs/dev", headers=H, json={"base_url": "http://dev"})
    assert r.status_code == 400  # never overwrite what the team wrote


def test_branch_state_round_trip(client):
    assert client.put("/api/branch-state?branch=main", headers=H, json={"opId": "make_thing"}).status_code == 200
    assert client.get("/api/branch-state?branch=main", headers=H).json() == {"opId": "make_thing"}


def test_recent_and_clear(client, repo):
    recent = client.get("/api/session", headers=H).json()["recent"]
    assert [r["path"] for r in recent] == [str(repo)]
    assert client.delete("/api/recent", headers=H).json() == {"recent": []}
    assert client.get("/api/session", headers=H).json()["recent"] == []


def test_page_files_are_never_stale(client):
    assert client.get("/js/app.js").headers["cache-control"] == "no-cache"

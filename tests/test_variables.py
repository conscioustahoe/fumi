import pytest

from fumi.outgoing import BuildError, Draft, build
from fumi.variables import MissingVariables, capture, fill_all, pick

OP = {"method": "POST", "path": "/entities/{entity_id}/payments", "body": {"media": "application/json"},
      "params": [{"name": "entity_id", "in": "path"}, {"name": "limit", "in": "query"}, {"name": "X-Trace", "in": "header"}]}


def test_fill_reports_every_missing_name():
    assert fill_all(["a {{x}}", "{{ y }}"], {"x": "1", "y": "2"}) == ["a 1", "2"]
    with pytest.raises(MissingVariables) as e:
        fill_all(["{{x}} {{b}}", "{{a}}"], {"x": "1"})
    assert e.value.names == ["a", "b"]


@pytest.mark.parametrize("path, want", [
    ("id", "e1"), ("$.id", "e1"), ("data.0.id", "p1"), ("data[1].id", "p2"), ("meta", {"n": 2}),
])
def test_pick(path, want):
    body = {"id": "e1", "data": [{"id": "p1"}, {"id": "p2"}], "meta": {"n": 2}}
    assert pick(body, path) == want


def test_capture_says_what_is_missing():
    got, errors = capture({"id": "e1", "n": 3}, {"entity_id": "id", "count": "n", "gone": "data.0.id"})
    assert got == {"entity_id": "e1", "count": "3"}
    assert errors == ["gone: no 'data' in the response at 'data.0.id'"]
    assert capture(None, {"x": "id"})[1] == ["x: the response has no JSON body"]


def test_build_fills_and_encodes():
    draft = Draft(params={"entity_id": "{{eid}}", "limit": "5", "X-Trace": "t"},
                  headers=[("Idempotency-Key", "{{key}}")], body='{"amount": {{amount}}}')
    req = build(OP, draft, {"eid": "a/b", "key": "k1", "amount": "10"})
    assert req.path == "/entities/a%2Fb/payments"
    assert req.query == [("limit", "5")]
    assert req.headers == [("X-Trace", "t"), ("Idempotency-Key", "k1")]
    assert req.body == '{"amount": 10}'


def test_build_refuses_an_empty_path_param():
    with pytest.raises(BuildError, match="entity_id"):
        build(OP, Draft(), {})


def test_body_from_a_flow_file_can_be_json():
    assert Draft.from_dict({"body": {"a": 1}}).body == '{\n  "a": 1\n}'


def test_capture_hints_at_a_wrapper():
    _, errors = capture({"data": {"id": "p1"}}, {"payee_id": "id"})
    assert errors == ["payee_id: no 'id' in the response at 'id'. Try data.id"]

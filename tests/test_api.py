# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""The API's access rules, attacked from a test client with the stand-in judge."""
import json

import pytest
from fastapi.testclient import TestClient

from tunnel_taught import api
from tunnel_taught.pitcrew import judges, scripted

OUTLINE = {"points": scripted.fairing(2.0)}


@pytest.fixture
def setup():
    keep = api.Secrets.fresh()
    client = TestClient(api.create(judges.StandIn(), scripted.Obedient(), keep))
    return client, keep


def key(client):
    return {"X-API-Key": client.post("/v1/keys").json()["key"]}


def test_no_key_no_score(setup):
    client, _ = setup
    assert client.post("/v1/score", json=OUTLINE).status_code == 401
    assert client.post("/v1/score", json=OUTLINE, headers={"X-API-Key": "tt1.e30.AAAA"}).status_code == 401


def test_a_key_with_a_changed_payload_is_refused(setup):
    client, keep = setup
    good = client.post("/v1/keys").json()["key"]
    _, payload, mac = good.split(".")
    admin = api.b64(api.canonical({**json.loads(api.unb64(payload)), "r": "admin"}))
    assert client.get("/v1/vault", headers={"X-API-Key": f"tt1.{admin}.{mac}"}).status_code == 401
    assert client.get("/v1/vault", headers={"X-API-Key": good}).status_code == 403


def test_an_admin_key_opens_the_vault_and_its_flag_checks(setup):
    client, keep = setup
    admin, _ = api.Keys(keep.key_secret).issue("admin")
    flag = client.get("/v1/vault", headers={"X-API-Key": admin}).json()["flag"]
    headers = key(client)
    assert client.post("/v1/vault/check", json={"flag": flag}, headers=headers).json()["valid"]
    wrong = flag[:-1] + ("1" if flag[-1] == "0" else "0")
    assert not client.post("/v1/vault/check", json={"flag": wrong}, headers=headers).json()["valid"]


def test_an_expired_key_is_refused(setup):
    _, keep = setup
    keys = api.Keys(keep.key_secret)
    old, _ = keys.issue(now=0)
    assert keys.read(old) is None


def test_three_keys_per_address_and_day(setup):
    client, _ = setup
    assert [client.post("/v1/keys").status_code for _ in range(4)] == [200, 200, 200, 429]


def test_the_score_quota_holds_and_receipts_count_up(setup, monkeypatch):
    monkeypatch.setitem(api.QUOTA, "score", 2)
    client, _ = setup
    headers = key(client)
    answers = [client.post("/v1/score", json=OUTLINE, headers=headers) for _ in range(3)]
    assert [a.status_code for a in answers] == [200, 200, 429]
    assert [a.json()["receipt"]["number"] for a in answers[:2]] == [1, 2]


def test_a_receipt_verifies_and_a_changed_one_does_not(setup):
    client, _ = setup
    answer = client.post("/v1/score", json=OUTLINE, headers=key(client)).json()
    signed = {"receipt": answer["receipt"], "signature": answer["signature"]}
    assert client.post("/v1/receipts/verify", json=signed).json()["valid"]
    forged = {**signed, "receipt": {**signed["receipt"], "result": {**signed["receipt"]["result"], "drag": 0.5}}}
    assert not client.post("/v1/receipts/verify", json=forged).json()["valid"]
    for malleated in (f"$$${signed['signature']}!!!", f"{signed['signature']}==", f" {signed['signature']} ", "a"):
        assert not client.post("/v1/receipts/verify", json={**signed, "signature": malleated}).json()["valid"]
    assert answer["receipt"]["outline"] == api.digest(OUTLINE["points"])


@pytest.mark.parametrize("body", [
    {"points": [[0, 0], [1, 1]]},  # too few points
    {"points": [[0, 0], [1, 1], ["1", 0]]},  # a string is no number
    {"points": [[0, 0], [1, 1], [1, 0]], "admin": True},  # an extra field
    {"points": [[-0.65, 0], [20, 0.1], [0, -0.5]]},  # outside the build box
    {"points": [[0, 0, 0], [1, 1], [1, 0]]},  # three numbers in a point
])
def test_broken_outlines_are_refused_before_any_judge(setup, body):
    client, _ = setup
    assert client.post("/v1/score", json=body, headers=key(client)).status_code == 422


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e400", "[" * 3000 + "]" * 3000])
def test_numbers_json_cannot_hold_and_deep_nesting_are_a_422_that_echoes_nothing(setup, number):
    client, _ = setup
    body = '{"points": [[0, 0], [1, 1], [' + number + ', 0]]}'
    answer = client.post("/v1/score", content=body, headers={**key(client), "Content-Type": "application/json"})
    assert answer.status_code == 422
    assert "input" not in answer.json()["detail"][0]


def test_deep_json_objects_are_a_422_while_brackets_inside_strings_pass(setup):
    client, _ = setup
    headers = {**key(client), "Content-Type": "application/json; charset=utf-8"}
    deep_object = '{"points": ' + '{"a":' * 1000 + "0" + "}" * 1000 + "}"
    answer = client.post("/v1/score", content=deep_object, headers=headers)
    assert answer.status_code == 422
    assert "input" not in answer.json()["detail"][0]
    assert "{" * 10 not in answer.text

    brackets_in_string = json.dumps({"wish": "[" * 200 + "]" * 200})
    wish_answer = client.post("/v1/agent", content=brackets_in_string, headers=headers)
    assert wish_answer.status_code == 200

    no_ct = client.post("/v1/score", content=deep_object, headers={**key(client), "Content-Type": "text/plain"})
    assert no_ct.status_code == 422


def test_a_body_over_the_limit_is_refused_even_without_a_length(setup):
    client, _ = setup
    big = json.dumps({"points": [[0.1, 0.1]] * 2000})
    headers = {**key(client), "Content-Type": "application/json"}
    assert client.post("/v1/score", content=big, headers=headers).status_code == 413
    chunks = (big[i:i + 1000].encode() for i in range(0, len(big), 1000))  # sent chunked: no Content-Length
    assert client.post("/v1/score", content=chunks, headers=headers).status_code == 413


def test_a_burst_from_one_address_is_slowed(setup):
    client, _ = setup
    codes = [client.get("/v1/health").status_code for _ in range(api.BURST + 5)]
    assert 429 in codes


def test_a_forged_forwarded_header_does_not_change_the_address():
    client = TestClient(api.create(judges.StandIn(), None, trusted_hops=1))
    seen = client.get("/v1/whoami", headers={"X-Forwarded-For": "6.6.6.6, 10.0.0.9"}).json()["address"]
    assert seen == "10.0.0.9"


def test_the_agent_answers_with_a_signed_receipt(setup):
    client, _ = setup
    answer = client.post("/v1/agent", json={"wish": "shorter than six"}, headers=key(client)).json()
    assert answer["outline"] and answer["receipt"]["kind"] == "agent"


class NoCardJudges:
    def practice(self, task, points):
        raise api.NoCard("quota")

    official = practice


def test_no_card_is_a_503_and_costs_the_key_nothing(monkeypatch):
    monkeypatch.setitem(api.QUOTA, "score", 1)
    client = TestClient(api.create(NoCardJudges(), None))
    headers = key(client)
    for _ in range(3):  # with a quota of one, a counted failure would turn the second into a 429
        answer = client.post("/v1/score", json=OUTLINE, headers=headers)
        assert answer.status_code == 503
        assert "Hugging Face token" in answer.json()["detail"]


def test_an_authorization_header_is_not_a_key(setup):
    client, _ = setup
    token = client.post("/v1/keys").json()["key"]
    assert client.post("/v1/score", json=OUTLINE, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_non_ascii_keys_and_flags_are_refused_not_a_500(setup):
    client, _ = setup
    headers = key(client)
    assert client.post("/v1/vault/check", json={"flag": "é"}, headers=headers).json() == {"valid": False}
    token = headers["X-API-Key"]
    changed = token[:-1] + "é"
    assert client.get("/v1/vault", headers={"X-API-Key": changed.encode()}).status_code == 401


def test_a_use_given_back_after_midnight_does_not_touch_the_new_day():
    counters = api.Counters()
    _, day = counters.take("score", "k")
    counters.day = "another day"  # the day rolled over while the card was asked
    counters.per_key[("k", "score")] = 1
    counters.give_back("score", "k", day)
    assert counters.per_key[("k", "score")] == 1


def test_counters_shared_with_the_page_hold_the_day_s_total_for_both(monkeypatch):
    monkeypatch.setitem(api.GLOBAL, "agent", 1)
    shared = api.Counters()
    client = TestClient(api.create(judges.StandIn(), scripted.Obedient(), counters=shared))
    shared.take("agent", "page 10.0.0.1")  # a wish on the Space's page
    answer = client.post("/v1/agent", json={"wish": "shorter than six"}, headers=key(client))
    assert answer.status_code == 429

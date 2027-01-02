import pytest
from fastapi import HTTPException

from app.services import limits

WRONG = {"email": "nobody@example.com", "password": "wrong-password"}


def test_requests_are_allowed_again_after_the_wait(monkeypatch):
    now = 1000.0
    monkeypatch.setattr(limits, "monotonic", lambda: now)
    limit = limits.RateLimit(2, 60, "Slow down")
    limit.check("a")
    limit.check("a")
    with pytest.raises(HTTPException) as error:
        limit.check("a")
    assert error.value.status_code == 429
    limit.check("b")  # other people are not affected

    now += 61
    limit.check("a")


def test_login_is_limited(client):
    for _ in range(10):
        assert client.post("/auth/login", json=WRONG).status_code == 401
    response = client.post("/auth/login", json=WRONG)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0


def test_fake_address_header_does_not_help(client):
    for number in range(10):
        headers = {"CF-Connecting-IP": f"8.8.8.{number}"}
        client.post("/auth/login", json=WRONG, headers=headers)
    headers = {"CF-Connecting-IP": "9.9.9.9"}
    assert client.post("/auth/login", json=WRONG, headers=headers).status_code == 429


def test_visitors_are_counted_separately_on_render(client, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    for _ in range(11):
        client.post("/auth/login", json=WRONG, headers={"CF-Connecting-IP": "8.8.8.8"})
    other = {"CF-Connecting-IP": "9.9.9.9"}
    assert client.post("/auth/login", json=WRONG, headers=other).status_code == 401


def test_questions_are_limited_for_each_user(login, model):
    first, second = login("a@example.com"), login("b@example.com")
    question = {"message": "Hi"}
    for _ in range(10):
        assert first.post("/chats/ask", json=question).status_code == 200
    assert first.post("/chats/ask", json=question).status_code == 429
    assert len(model.calls) == 10  # the blocked question never reached Gemini
    assert second.post("/chats/ask", json=question).status_code == 200


def test_all_users_share_a_daily_limit(login, monkeypatch):
    monkeypatch.setattr(limits.ask_total_limit, "times", 1)
    first, second = login("a@example.com"), login("b@example.com")
    assert first.post("/chats/ask", json={"message": "Hi"}).status_code == 200
    response = second.post("/chats/ask", json={"message": "Hi"})
    assert response.status_code == 429
    assert "GAMEX has reached" in response.json()["detail"]
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.database import SessionLocal
from app.models import EmailCode, User

EMAIL = "player@example.com"
PASSWORD = "good-password-1"
DETAILS = {"email": EMAIL, "password": PASSWORD}


def other_code(code):
    return "000000" if code != "000000" else "111111"


def verify(client, code):
    return client.post("/auth/verify", json={"email": EMAIL, "code": code})


def test_full_signup_and_login(client, emails):
    assert client.post("/auth/signup", json=DETAILS).status_code == 201
    assert emails[0][0] == EMAIL
    assert client.post("/auth/login", json=DETAILS).status_code == 403

    response = verify(client, emails[0][1])
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/auth/me").json()["email"] == EMAIL

    client.post("/auth/logout")
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/login", json=DETAILS).status_code == 200


def test_password_is_not_stored_as_text(client):
    client.post("/auth/signup", json=DETAILS)
    with SessionLocal() as db:
        saved = db.scalar(select(User.password_hash))
    assert saved.startswith("$argon2")
    assert PASSWORD not in saved


def test_same_email_cannot_sign_up_twice(client):
    client.post("/auth/signup", json=DETAILS)
    again = {"email": EMAIL.upper(), "password": PASSWORD}
    assert client.post("/auth/signup", json=again).status_code == 409


def test_short_password_is_refused(client):
    details = {"email": EMAIL, "password": "short"}
    assert client.post("/auth/signup", json=details).status_code == 422


def test_wrong_password_and_unknown_email_look_the_same(client, login):
    login(EMAIL)
    wrong = client.post("/auth/login", json={"email": EMAIL, "password": "wrong-one"})
    unknown = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrong-one"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_code_stops_working_after_five_wrong_tries(client, emails):
    client.post("/auth/signup", json=DETAILS)
    code = emails[0][1]
    for _ in range(5):
        assert verify(client, other_code(code)).status_code == 400
    assert verify(client, code).status_code == 400


def test_expired_code_is_refused(client, emails):
    client.post("/auth/signup", json=DETAILS)
    with SessionLocal() as db:
        past = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.execute(update(EmailCode).values(expires_at=past))
        db.commit()
    assert verify(client, emails[0][1]).status_code == 400


def test_resend_waits_and_does_not_reveal_accounts(client, emails):
    client.post("/auth/signup", json=DETAILS)
    known = client.post("/auth/resend", json={"email": EMAIL})
    unknown = client.post("/auth/resend", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert len(emails) == 1  # less than 60 seconds since the first code
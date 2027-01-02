import socket

import pytest

from app.services.links import is_public_link


def points_to(monkeypatch, address):
    """Makes every website name point to this address, without the internet."""
    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: found)


@pytest.mark.parametrize(
    "link",
    [
        "http://localhost:8000",
        "http://127.0.0.1",
        "http://10.0.0.5",
        "http://192.168.1.1",
        "http://169.254.169.254/latest/meta-data",  # cloud server secrets
        "http://[::1]",
        "http://2130706433",  # 127.0.0.1 written as one number
        "https://user:pass@8.8.8.8",
        "https://8.8.8.8:5432",
        "ftp://8.8.8.8",
    ],
)
def test_unsafe_links_are_blocked(link):
    assert not is_public_link(link)


def test_normal_website_is_allowed(monkeypatch):
    points_to(monkeypatch, "93.184.215.14")
    assert is_public_link("https://example.com/guide")


def test_website_name_pointing_to_a_private_address_is_blocked(monkeypatch):
    points_to(monkeypatch, "192.168.1.1")
    assert not is_public_link("https://looks-normal.example.com")


def test_chat_refuses_a_private_link(login, model):
    user = login("a@example.com")
    response = user.post(
        "/chats/ask", json={"message": "Read http://192.168.1.1/admin please"}
    )
    assert "only read public web pages" in response.text
    assert model.calls == []
import json

from app.services import answer
from app.services.web_search import WebPage


def ask(client, message, **extra):
    response = client.post("/chats/ask", json={"message": message, **extra})
    assert response.status_code == 200
    lines = [json.loads(line) for line in response.text.splitlines()]
    text = "".join(line["text"] for line in lines if line["type"] == "text")
    return lines[0], text


def test_chat_needs_login(client):
    assert client.get("/chats").status_code == 401
    assert client.post("/chats/ask", json={"message": "Hi"}).status_code == 401


def test_question_and_answer_are_saved(login):
    user = login("a@example.com")
    start, text = ask(user, "What RAM does Minecraft need?")
    assert text == "A short answer."

    messages = user.get(f"/chats/{start['chat_id']}/messages").json()
    assert [(m["role"], m["content"]) for m in messages] == [
        ("user", "What RAM does Minecraft need?"),
        ("assistant", "A short answer."),
    ]


def test_other_users_cannot_open_or_use_a_chat(login):
    owner, stranger = login("a@example.com"), login("b@example.com")
    chat_id = ask(owner, "My question")[0]["chat_id"]

    assert stranger.get("/chats").json() == []
    assert stranger.get(f"/chats/{chat_id}/messages").status_code == 404
    data = {"message": "Let me in", "chat_id": chat_id}
    assert stranger.post("/chats/ask", json=data).status_code == 404


def test_editing_replaces_the_question_and_later_messages(login):
    user = login("a@example.com")
    start, _ = ask(user, "First")
    chat_id = start["chat_id"]
    ask(user, "Second", chat_id=chat_id)
    ask(user, "First, edited", chat_id=chat_id, edit_message_id=start["message_id"])

    messages = user.get(f"/chats/{chat_id}/messages").json()
    assert [m["content"] for m in messages] == ["First, edited", "A short answer."]


def test_web_search_when_the_model_asks_for_it(login, model, monkeypatch):
    page = WebPage(
        heading="Griffin guide",
        content="Hybrid oil works well.",
        source="https://example.com/griffin",
        platforms="",
    )
    queries = []
    monkeypatch.setattr(
        answer, "search_web", lambda query: queries.append(query) or [page]
    )
    model.replies = ["SEARCH: griffin weakness", "Use hybrid oil [1]."]

    _, text = ask(login("a@example.com"), "How do I beat the griffin?")
    assert queries == ["griffin weakness"]
    assert "SEARCH:" not in text
    assert text.startswith("Use hybrid oil [1].")
    assert "https://example.com/griffin" in text
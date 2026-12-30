const appView = document.getElementById("app-view");
const chatMain = document.getElementById("chat-main");
const chatList = document.getElementById("chat-list");
const messagesBox = document.getElementById("messages");
const questionInput = document.getElementById("question");
const chatError = document.getElementById("chat-error");
const sendButton = document.getElementById("send");
const stopButton = document.getElementById("stop");
const newChatButton = document.getElementById("new-chat");
const accountButton = document.getElementById("account-button");
const accountMenu = document.getElementById("account-menu");
const smallScreen = matchMedia("(max-width: 800px)");

let currentChat = null;
let busy = false;
let controller = null; // lets Stop cancel the request that is running
let session = 0; // changes at login and logout, so late answers are ignored

// ---------- Messages ----------
const SOURCES_TITLE = "\n\nSources:\n"; // must match search.py

// Shows an answer. Only addresses in the source list become links.
function showAnswer(body, text) {
  const start = text.lastIndexOf(SOURCES_TITLE);
  if (start === -1) {
    body.textContent = text;
    return;
  }
  body.replaceChildren(text.slice(0, start));
  for (const piece of text.slice(start).split(/(https?:\/\/\S+)/)) {
    if (/^https?:\/\//.test(piece)) {
      const link = document.createElement("a");
      link.href = piece;
      link.textContent = piece;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      body.append(link);
    } else {
      body.append(piece);
    }
  }
}

function addMessage(role, text, id) {
  const message = document.createElement("div");
  message.className = `message ${role}`;
  const body = document.createElement("div");
  body.className = "body";
    if (role === "assistant") showAnswer(body, text);
        else body.textContent = text;
  message.append(body);
  if (id) message.dataset.id = id;
  if (role === "user") {
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "link edit";
    edit.textContent = "Edit";
    edit.addEventListener("click", () => startEditing(message));
    message.append(edit);
  }
  messagesBox.append(message);
  chatMain.classList.remove("empty");
  messagesBox.scrollTop = messagesBox.scrollHeight;
  return message;
}

function clearMessages() {
  messagesBox.replaceChildren();
  chatMain.classList.add("empty");
  chatError.textContent = "";
}

function setQuestion(text) {
  questionInput.value = text;
  questionInput.style.height = "auto";
  questionInput.style.height = `${questionInput.scrollHeight}px`;
  sendButton.disabled = busy || !text.trim();
}

function setBusy(value) {
  busy = value;
  newChatButton.disabled = busy;
  for (const button of chatList.children) button.disabled = busy;
  sendButton.disabled = busy || !questionInput.value.trim();
  sendButton.hidden = busy;
  stopButton.hidden = !busy;
  chatMain.classList.toggle("busy", busy);
  messagesBox.setAttribute("aria-busy", String(busy));
}

// ---------- Chat list ----------

function markCurrentChat() {
  for (const button of chatList.children) {
    const isCurrent = Number(button.dataset.id) === currentChat;
    button.setAttribute("aria-current", String(isCurrent));
  }
}

function startNewChat() {
  currentChat = null;
  clearMessages();
  markCurrentChat();
}

async function loadChats() {
  const startedIn = session;
  const chats = await api("/chats");
  if (startedIn !== session) return;
  chatList.replaceChildren(
    ...chats.map((chat) => {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.id = chat.id;
      button.textContent = chat.title;
      button.title = chat.title;
      button.disabled = busy;
      button.addEventListener("click", () => openChat(chat.id));
      return button;
    })
  );
  markCurrentChat();
}

async function openChat(id) {
  if (busy) return;
  const startedIn = session;
  setBusy(true);
  try {
    const messages = await api(`/chats/${id}/messages`);
    if (startedIn !== session) return;
    clearMessages();
    currentChat = id;
    markCurrentChat();
    for (const message of messages) {
      addMessage(message.role, message.content, message.id);
    }
    if (smallScreen.matches) showSidebar(false);
  } catch (error) {
    if (startedIn === session) chatError.textContent = error.message;
  } finally {
    if (startedIn === session) setBusy(false);
  }
}

// ---------- Asking a question ----------

// The server sends one JSON object per line while the answer is being written.
async function* readLines(response) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop(); // the last piece may be incomplete
    for (const line of lines) yield JSON.parse(line);
  }
}

function showPiece(reply, text) {
  const nearBottom =
    messagesBox.scrollHeight - messagesBox.scrollTop - messagesBox.clientHeight < 80;
    showAnswer(reply.querySelector(".body"), text);
  if (nearBottom) messagesBox.scrollTop = messagesBox.scrollHeight;
}

async function ask(text, editId = null) {
  const startedIn = session;
  chatError.textContent = "";
  const question = addMessage("user", text);
  const reply = addMessage("assistant", "Thinking...");
  reply.classList.add("thinking");
  controller = new AbortController();
  setBusy(true);
  let saved = false;
  let answer = "";

  try {
    const response = await fetch("/chats/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        chat_id: currentChat,
        edit_message_id: editId,
      }),
      signal: controller.signal,
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(
        typeof data.detail === "string" ? data.detail : "Something went wrong."
      );
    }
    for await (const item of readLines(response)) {
      if (startedIn !== session) return;
      if (item.type === "start") {
        saved = true;
        currentChat = item.chat_id;
        question.dataset.id = item.message_id;
        loadChats().catch(() => {});
      } else if (item.type === "text") {
                reply.classList.remove("thinking");
        for (const word of item.text.split(/(?<=\s)/)) {
          answer += word;
          showPiece(reply, answer);
          if (!document.hidden) {
            await new Promise((resolve) => setTimeout(resolve, 25));
          }
          if (startedIn !== session) return;
          if (controller.signal.aborted) {
            throw new DOMException("Stopped", "AbortError");
          }
        }
      } else {
        throw new Error(item.detail);
      }
    }
  } catch (error) {
    if (startedIn !== session) return;
    const stopped = error.name === "AbortError";
    if (!stopped) {
      chatError.textContent = saved
        ? `${error.message} Use Edit on your question to try again.`
        : error.message;
    }
    if (!answer && stopped && saved) {
      reply.classList.remove("thinking");
      showPiece(reply, "Stopped.");
    } else if (!answer) {
      reply.remove();
    }
    if (!saved) await undoUnsaved(question, text, editId);
  } finally {
    if (startedIn === session) setBusy(false);
  }
}

// The request ended before the server confirmed it, so put the screen back.
async function undoUnsaved(question, text, editId) {
  const errorText = chatError.textContent;
  question.remove();
  if (editId) {
    setBusy(false);
    await openChat(currentChat);
  } else if (!messagesBox.children.length) {
    chatMain.classList.add("empty");
  }
  setQuestion(text);
  chatError.textContent = errorText;
  loadChats().catch(() => {});
}

function startEditing(message) {
  if (busy || messagesBox.querySelector(".edit-form")) return;
  const body = message.querySelector(".body");
  const editButton = message.querySelector(".edit");

  const form = document.createElement("form");
  form.className = "edit-form";
  const input = document.createElement("textarea");
  input.maxLength = 2000;
  input.required = true;
  input.rows = 3;
  input.value = body.textContent;
  input.setAttribute("aria-label", "Edit your question");
  const note = document.createElement("p");
  note.className = "muted";
  note.textContent = "Messages after this one will be replaced.";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "link";
  cancel.textContent = "Cancel";
  const send = document.createElement("button");
  send.type = "submit";
  send.className = "primary";
  send.textContent = "Send";
  form.append(input, note, cancel, send);

  function close() {
    form.remove();
    body.hidden = editButton.hidden = false;
  }

  cancel.addEventListener("click", close);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || busy) return;
    while (message.nextSibling) message.nextSibling.remove();
    message.remove();
    ask(text, Number(message.dataset.id));
  });

  body.hidden = editButton.hidden = true;
  message.append(form);
  input.focus();
}

document.getElementById("chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = questionInput.value.trim();
  if (!text || busy) return;
  setQuestion("");
  ask(text);
});

stopButton.addEventListener("click", () => {
  controller?.abort();
  questionInput.focus();
});

questionInput.addEventListener("input", () => setQuestion(questionInput.value));

questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    document.getElementById("chat-form").requestSubmit();
  }
});

for (const button of document.querySelectorAll("[data-start]")) {
  button.addEventListener("click", () => {
    setQuestion(button.dataset.start);
    questionInput.focus();
  });
}

newChatButton.addEventListener("click", () => {
  startNewChat();
  if (smallScreen.matches) showSidebar(false);
  questionInput.focus();
});

// ---------- Sidebar and account menu ----------

function showSidebar(open) {
  appView.classList.toggle("sidebar-closed", !open);
}

function showMenu(open) {
  accountMenu.hidden = !open;
  accountButton.setAttribute("aria-expanded", String(open));
}

for (const button of document.querySelectorAll("[data-sidebar-toggle]")) {
  button.addEventListener("click", () => {
    showMenu(false);
    showSidebar(appView.classList.contains("sidebar-closed"));
  });
}

smallScreen.addEventListener("change", () => showSidebar(!smallScreen.matches));
accountButton.addEventListener("click", () => showMenu(accountMenu.hidden));

document.addEventListener("click", (event) => {
  if (!event.target.closest(".account")) showMenu(false);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !accountMenu.hidden) {
    showMenu(false);
    accountButton.focus();
  }
});

// ---------- Login and logout ----------

function resetChatScreen() {
  session += 1;
  controller?.abort();
  chatList.replaceChildren();
  setBusy(false);
  setQuestion("");
  startNewChat();
  showMenu(false);
  showSidebar(!smallScreen.matches);
}

// app.js calls this after login
async function openChatScreen() {
  resetChatScreen();
  const email = document.getElementById("user-email").textContent;
  document.getElementById("avatar").textContent = email.charAt(0).toUpperCase();
  if (!smallScreen.matches) questionInput.focus();
  try {
    await loadChats();
  } catch (error) {
    chatError.textContent = error.message;
  }
}

document.getElementById("logout").addEventListener("click", resetChatScreen);

const byId = (id) => document.getElementById(id);
const views = [byId("auth-view"), byId("verify-view"), byId("app-view")];
const message = byId("message");
const verifyMessage = byId("verify-message");
const passwordInput = byId("password");
const confirmInput = byId("confirm");
let mode = "login";
let pendingEmail = "";

async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Please check your details and try again."
    );
    error.status = response.status;
    throw error;
  }
  return data;
}

function showView(id) {
  for (const view of views) view.hidden = view.id !== id;
}

function showUser(user) {
  byId("user-email").textContent = user ? user.email : "";
  showView(user ? "app-view" : "auth-view");
  if (user) openChatScreen();
}

function showVerify(email) {
  pendingEmail = email;
  byId("verify-email").textContent = email;
  byId("code").value = "";
  verifyMessage.textContent = "";
  showView("verify-view");
}

function setMode(newMode) {
  mode = newMode;
  const signup = mode === "signup";
  const title = signup ? "Create account" : "Log in";
  byId("auth-title").textContent = title;
  byId("auth-submit").textContent = title;
  byId("confirm-row").hidden = !signup;
  byId("switch-text").textContent =
    signup ? "Already have an account?" : "New to GAMEX?";
  byId("switch-mode").textContent = signup ? "Log in" : "Create an account";
  confirmInput.required = signup;
  passwordInput.autocomplete = signup ? "new-password" : "current-password";
  passwordInput.value = "";
  confirmInput.value = "";
  message.textContent = "";
}

async function resendCode() {
  try {
    const data = await api("/auth/resend", "POST", { email: pendingEmail });
    verifyMessage.textContent = data.message;
  } catch (error) {
    verifyMessage.textContent = error.message;
  }
}

byId("switch-mode").addEventListener("click", () => {
  setMode(mode === "login" ? "signup" : "login");
});

byId("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "";
  if (mode === "signup" && passwordInput.value !== confirmInput.value) {
    message.textContent = "Passwords do not match.";
    return;
  }
  const details = { email: byId("email").value, password: passwordInput.value };
  try {
    if (mode === "signup") {
      await api("/auth/signup", "POST", details);
      showVerify(details.email);
    } else {
      showUser(await api("/auth/login", "POST", details));
    }
    setMode("login");
  } catch (error) {
    if (error.status === 403) {
      setMode("login");
      showVerify(details.email);
      await resendCode();
    } else {
      message.textContent = error.message;
    }
  }
});

byId("verify-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  verifyMessage.textContent = "";
  try {
    const details = { email: pendingEmail, code: byId("code").value };
    showUser(await api("/auth/verify", "POST", details));
  } catch (error) {
    verifyMessage.textContent = error.message;
  }
});

byId("resend").addEventListener("click", resendCode);
byId("verify-back").addEventListener("click", () => showUser(null));

byId("logout").addEventListener("click", async () => {
  await api("/auth/logout", "POST");
  showUser(null);
});

api("/auth/me").then(showUser).catch(() => showUser(null));
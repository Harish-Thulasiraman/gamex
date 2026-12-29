const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");
const message = document.getElementById("message");
const passwordInput = document.getElementById("password");
const confirmInput = document.getElementById("confirm");
let mode = "login";

async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const text = typeof data.detail === "string"
      ? data.detail
      : "Please check your details and try again.";
    throw new Error(text);
  }
  return data;
}

function showUser(user) {
  authView.hidden = Boolean(user);
  appView.hidden = !user;
  document.getElementById("user-email").textContent = user ? user.email : "";
}

function setMode(newMode) {
  mode = newMode;
  const signup = mode === "signup";
  const title = signup ? "Create account" : "Log in";
  document.getElementById("auth-title").textContent = title;
  document.getElementById("auth-submit").textContent = title;
  document.getElementById("confirm-row").hidden = !signup;
  document.getElementById("switch-text").textContent =
    signup ? "Already have an account?" : "New to GAMEX?";
  document.getElementById("switch-mode").textContent =
    signup ? "Log in" : "Create an account";
  confirmInput.required = signup;
  passwordInput.autocomplete = signup ? "new-password" : "current-password";
  passwordInput.value = "";
  confirmInput.value = "";
  message.textContent = "";
}

document.getElementById("switch-mode").addEventListener("click", () => {
  setMode(mode === "login" ? "signup" : "login");
});

document.getElementById("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "";
  if (mode === "signup" && passwordInput.value !== confirmInput.value) {
    message.textContent = "Passwords do not match.";
    return;
  }
  const details = {
    email: document.getElementById("email").value,
    password: passwordInput.value,
  };
  try {
    if (mode === "signup") {
      await api("/auth/signup", "POST", details);
    }
    showUser(await api("/auth/login", "POST", details));
    event.target.reset();
    setMode("login");
  } catch (error) {
    message.textContent = error.message;
  }
});

document.getElementById("logout").addEventListener("click", async () => {
  await api("/auth/logout", "POST");
  showUser(null);
});

api("/auth/me").then(showUser).catch(() => showUser(null));
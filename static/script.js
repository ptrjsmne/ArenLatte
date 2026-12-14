const chatBox = document.getElementById("chat");
const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const sendBtn = form.querySelector("button[type=submit]");
const resetBtn = document.getElementById("reset-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const historyList = document.getElementById("history-list");
const sidebar = document.getElementById("sidebar");
const backdrop = document.getElementById("backdrop");
const menuBtn = document.getElementById("menu-btn");

const GREETING = "Halo! Saya Barista, teman ngopimu. Ceritakan preferensi kopi kamu — manis atau strong, es atau panas, dari 12 brand kopi lokal Indonesia. Contoh: \"Aku mau es kopi susu yang manis\"";

let activeSessionId = localStorage.getItem("coffeeBotSessionId") || null;

// Render ringan: **tebal** dan baris baru, sisanya teks biasa.
function render(text) {
  const safe = String(text == null ? "" : text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  return safe.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
}

const BARISTA_AVATAR_URL = "/static/barista-avatar.jpg";

function addMessage(text, who) {
  const div = document.createElement("div");
  div.className = "msg " + who;
  div.innerHTML = render(text);
  // Pesan Barista: foto profil kucing di samping bubble chat.
  if (who.indexOf("bot") === 0) {
    const row = document.createElement("div");
    row.className = "msg-row bot-row";
    const avatar = document.createElement("img");
    avatar.className = "msg-avatar";
    avatar.src = BARISTA_AVATAR_URL;
    avatar.alt = "Barista";
    row.append(avatar, div);
    chatBox.appendChild(row);
    chatBox.scrollTop = chatBox.scrollHeight;
    return row;
  }
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
  return div;
}

function showGreeting() {
  chatBox.innerHTML = "";
  addMessage(GREETING, "bot");
}

function renderSessionMessages(messages) {
  chatBox.innerHTML = "";
  if (!messages || messages.length === 0) {
    showGreeting();
    return;
  }
  for (const m of messages) {
    if (m.role === "user") addMessage(m.content, "user");
    else if (m.role === "assistant") {
      addMessage(m.content, m.error ? "bot error" : "bot");
    }
  }
}

// ---- Sidebar riwayat ----
function formatHistoryDate(iso) {
  try {
    const d = new Date(iso);
    if (isNaN(d)) return "";
    const today = new Date();
    const sameDay = (a, b) =>
      a.getFullYear() === b.getFullYear() &&
      a.getMonth() === b.getMonth() &&
      a.getDate() === b.getDate();
    const yesterday = new Date(today);
    yesterday.setDate(today.getDate() - 1);
    if (sameDay(d, today)) {
      return d.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
    }
    if (sameDay(d, yesterday)) return "Kemarin";
    return d.toLocaleDateString("id-ID", { day: "numeric", month: "short" });
  } catch (err) {
    return "";
  }
}

function renderHistory(groups) {
  historyList.innerHTML = "";
  let any = false;
  for (const group of groups || []) {
    if (!group.sessions || group.sessions.length === 0) continue;
    any = true;
    const label = document.createElement("div");
    label.className = "history-group-label";
    label.textContent = group.label;
    historyList.appendChild(label);
    for (const s of group.sessions) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "history-item" + (s.id === activeSessionId ? " active" : "");
      const titleEl = document.createElement("span");
      titleEl.className = "history-item-title";
      titleEl.textContent = s.title;
      const dateEl = document.createElement("span");
      dateEl.className = "history-item-date";
      dateEl.textContent = formatHistoryDate(s.updated_at);
      btn.append(titleEl, dateEl);
      btn.title = s.title;
      btn.addEventListener("click", () => openSession(s.id));
      historyList.appendChild(btn);
    }
  }
  if (!any) {
    const empty = document.createElement("div");
    empty.className = "history-empty";
    empty.textContent = "Belum ada riwayat. Kirim pesan pertamamu!";
    historyList.appendChild(empty);
  }
}

async function loadHistory() {
  try {
    const res = await fetch("/api/history");
    const data = await res.json();
    renderHistory(data.groups);
  } catch (err) {
    // Riwayat gagal dimuat: chat tetap bisa dipakai.
  }
}

async function openSession(id) {
  try {
    const res = await fetch("/api/history/" + encodeURIComponent(id));
    if (!res.ok) return;
    const data = await res.json();
    activeSessionId = data.session.id;
    localStorage.setItem("coffeeBotSessionId", activeSessionId);
    renderSessionMessages(data.session.messages);
    closeSidebar();
    loadHistory();
    input.focus();
  } catch (err) {
    // Biarkan chat seperti semula kalau gagal.
  }
}

async function newChat() {
  try {
    const res = await fetch("/api/new", { method: "POST" });
    const data = await res.json();
    activeSessionId = data.session_id || null;
    if (activeSessionId) localStorage.setItem("coffeeBotSessionId", activeSessionId);
    else localStorage.removeItem("coffeeBotSessionId");
  } catch (err) {
    activeSessionId = null;
    localStorage.removeItem("coffeeBotSessionId");
  }
  showGreeting();
  closeSidebar();
  loadHistory();
  input.focus();
}

// ---- Sidebar di mobile ----
function closeSidebar() {
  sidebar.classList.remove("open");
  backdrop.classList.remove("show");
}
menuBtn.addEventListener("click", () => {
  sidebar.classList.add("open");
  backdrop.classList.add("show");
});
backdrop.addEventListener("click", closeSidebar);

// ---- Kirim pesan ----
async function sendMessage(text) {
  addMessage(text, "user");
  const typing = addMessage("Barista sedang berpikir...", "bot typing");
  input.value = "";
  input.disabled = true;
  sendBtn.disabled = true;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await res.json();
    typing.remove();
    if (data.session_id) {
      activeSessionId = data.session_id;
      localStorage.setItem("coffeeBotSessionId", activeSessionId);
    }
    if (!res.ok) {
      addMessage(data.error || "Maaf, ada kendala teknis.", "bot error");
    } else {
      addMessage(data.reply, "bot");
    }
    loadHistory();
  } catch (err) {
    typing.remove();
    addMessage("Maaf, tidak bisa terhubung ke server. Coba lagi ya.", "bot error");
  } finally {
    input.disabled = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (text) sendMessage(text);
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    if (!input.disabled) sendMessage(chip.textContent.trim());
  });
});

resetBtn.addEventListener("click", newChat);
newChatBtn.addEventListener("click", newChat);

// ---- Muat awal: pulihkan session aktif terakhir kalau ada ----
(async function init() {
  await loadHistory();
  if (activeSessionId) {
    try {
      const res = await fetch("/api/history/" + encodeURIComponent(activeSessionId));
      if (res.ok) {
        const data = await res.json();
        renderSessionMessages(data.session.messages);
        return;
      }
    } catch (err) {
      // Abaikan, tampilkan sapaan saja.
    }
    activeSessionId = null;
    localStorage.removeItem("coffeeBotSessionId");
  }
  showGreeting();
})();

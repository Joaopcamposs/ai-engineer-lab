"use strict";

const $ = (id) => document.getElementById(id);
const chat = $("chat"), form = $("form"), input = $("input"), sendButton = $("send");
const SETTINGS_KEY = "lana.settings";
const USER_KEY = "lana.user";
let userId = localStorage.getItem(USER_KEY);
let subjectId = null; // null = sobre o próprio usuário
const headers = (extra = {}) => ({ "X-User-Id": userId || "", ...extra });
const JSON_HEADERS = () => headers({ "Content-Type": "application/json" });
const PROVIDER_ERROR = "O provedor do modelo falhou. Tente de novo.";
let controller = null; // AbortController da resposta em andamento

/* ---------- Ajustes (persistidos no navegador) ---------- */
const defaults = { temperature: 0.7, system: "", stream: true };
const settings = { ...defaults, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}") };
function saveSettings() { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); }
function renderSettings() {
  $("temperature").value = settings.temperature;
  $("temperature-value").textContent = Number(settings.temperature).toFixed(1);
  $("system").value = settings.system;
  $("stream").checked = settings.stream;
}
$("temperature").addEventListener("input", (e) => {
  settings.temperature = Number(e.target.value);
  $("temperature-value").textContent = settings.temperature.toFixed(1);
  saveSettings();
});
$("system").addEventListener("input", (e) => { settings.system = e.target.value; saveSettings(); });
$("stream").addEventListener("change", (e) => { settings.stream = e.target.checked; saveSettings(); });
$("open-settings").addEventListener("click", () => $("settings").showModal());
renderSettings();

/* ---------- Renderização segura (texto escapado; só markdown básico) ---------- */
function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function renderInline(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*(?!\s)([^*]+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}
function renderMarkdown(text) {
  const blocks = [];
  let items = [];
  const closeList = () => { if (items.length) { blocks.push(`<ul>${items.join("")}</ul>`); items = []; } };
  for (const line of text.split("\n")) {
    const item = line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)$/);
    if (item) { items.push(`<li>${renderInline(item[1])}</li>`); continue; }
    closeList();
    const heading = line.match(/^\s{0,3}#{1,6}\s+(.*)$/);
    if (heading) blocks.push(`<h4>${renderInline(heading[1])}</h4>`);
    else if (/^\s*([-*_])\1{2,}\s*$/.test(line)) blocks.push("<hr>");
    else if (line.trim()) blocks.push(`<p>${renderInline(line)}</p>`);
  }
  closeList();
  return blocks.join("");
}

/* ---------- Mensagens ---------- */
function scrollToEnd() { chat.scrollTop = chat.scrollHeight; }
function addMessage(kind, text = "") {
  $("empty")?.remove();
  const el = document.createElement("div");
  el.className = `msg ${kind}`;
  if (kind === "user") el.textContent = text;
  else if (text) el.innerHTML = renderMarkdown(text);
  chat.appendChild(el);
  scrollToEnd();
  return el;
}
function addNotice(text) {
  const el = document.createElement("div");
  el.className = "notice";
  el.textContent = text;
  chat.appendChild(el);
  scrollToEnd();
}
function showTyping(el) { el.innerHTML = '<span class="typing" aria-label="Lana está digitando"><i></i><i></i><i></i></span>'; }
function showError(el, text) { el.className = "msg bot error"; el.textContent = text; }

/* ---------- Sessão e contexto ---------- */
const SESSION_KEY = "lana.session";
let sessionId = sessionStorage.getItem(SESSION_KEY);
let contextLimit = null;

function setSession(id) {
  sessionId = id;
  if (id) sessionStorage.setItem(SESSION_KEY, id);
  else sessionStorage.removeItem(SESSION_KEY);
}
function renderContext(context) {
  const el = $("context");
  if (!context) { el.hidden = true; return; }
  contextLimit = context.limit_tokens;
  const pct = Math.min(100, Math.round((context.estimated_tokens / context.limit_tokens) * 100));
  $("context-text").textContent = `${context.messages} msgs · ~${context.estimated_tokens}/${context.limit_tokens} tokens`;
  $("context-fill").style.width = `${pct}%`;
  $("context-summary").hidden = !context.summary_active;
  el.hidden = false;
}
async function restoreHistory() {
  if (!sessionId) return;
  const res = await fetch(`/v1/chat/${sessionId}`, { headers: headers() });
  if (!res.ok) { setSession(null); return; }
  const data = await res.json();
  for (const m of data.messages) addMessage(m.role === "user" ? "user" : "bot", m.text);
  renderContext(data.context);
}

/* ---------- Chamadas à API ---------- */
function requestBody(message) {
  const body = { message, temperature: settings.temperature };
  if (sessionId) body.session_id = sessionId;
  if (subjectId && subjectId !== userId) body.employee_id = subjectId;
  if (settings.system.trim()) body.system = settings.system.trim();
  return JSON.stringify(body);
}
async function post(path, message, signal) {
  let res = await fetch(path, { method: "POST", headers: JSON_HEADERS(), body: requestBody(message), signal });
  if (res.status === 404 && sessionId) { // sessão perdida (ex.: servidor reiniciou)
    setSession(null);
    addNotice("A conversa anterior expirou; começando uma nova.");
    res = await fetch(path, { method: "POST", headers: JSON_HEADERS(), body: requestBody(message), signal });
  }
  if (res.status === 401) { localStorage.removeItem(USER_KEY); location.reload(); }
  if (res.status === 403) throw new Error("Você não tem acesso aos dados deste funcionário.");
  if (res.status === 409) throw new Error("A Lana ainda está respondendo. Aguarde um instante.");
  if (res.status === 502) throw new Error(PROVIDER_ERROR);
  if (!res.ok) throw new Error(`Erro ${res.status}`);
  return res;
}

async function fetchFullAnswer(message, el, signal) {
  const data = await (await post("/v1/chat", message, signal)).json();
  setSession(data.session_id);
  el.innerHTML = data.text ? renderMarkdown(data.text) : "<p><em>(resposta vazia)</em></p>";
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.textContent = `${data.model} · ${data.total_tokens} tokens · ${data.latency_s.toFixed(2)}s · ${data.stop_reason}`;
  el.appendChild(meta);
  renderContext(data.context);
}

async function fetchStreamedAnswer(message, el, signal) {
  const res = await post("/v1/chat/stream", message, signal);
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "", text = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop();
    for (const raw of events) {
      const type = (raw.match(/^event: (.*)$/m) || [])[1];
      const data = (raw.match(/^data: (.*)$/m) || [])[1];
      if (type === "error") throw new Error(PROVIDER_ERROR);
      if (!data) continue;
      const payload = JSON.parse(data);
      if (type === "session") setSession(payload.session_id);
      else if (type === "done") renderContext(payload.context);
      else if (!type) {
        text += payload.text;
        el.innerHTML = renderMarkdown(text);
        scrollToEnd();
      }
    }
  }
  if (!text) el.innerHTML = "<p><em>(resposta vazia)</em></p>";
}

/* ---------- Envio ---------- */
function setBusy(busy) {
  sendButton.textContent = busy ? "Parar" : "Enviar";
  sendButton.classList.toggle("primary", !busy);
}
async function ask(question) {
  addMessage("user", question);
  const el = addMessage("bot");
  showTyping(el);
  controller = new AbortController();
  setBusy(true);
  try {
    await (settings.stream ? fetchStreamedAnswer : fetchFullAnswer)(question, el, controller.signal);
  } catch (e) {
    if (e.name === "AbortError") { if (el.querySelector(".typing")) el.remove(); }
    else showError(el, e.message || "Falha de rede.");
  } finally {
    controller = null;
    setBusy(false);
    input.focus();
  }
}

function growInput() { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 160)}px`; }

form.addEventListener("submit", (e) => {
  e.preventDefault();
  if (controller) { controller.abort(); return; }
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  growInput();
  ask(question);
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
});
input.addEventListener("input", growInput);
document.querySelectorAll(".chip").forEach((chip) => chip.addEventListener("click", () => ask(chip.textContent)));
async function resetConversation() {
  controller?.abort();
  if (sessionId) await fetch(`/v1/chat/${sessionId}`, { method: "DELETE", headers: headers() }).catch(() => {});
  setSession(null);
  location.reload();
}
$("new-chat").addEventListener("click", resetConversation);

/* ---------- Quem sou eu / sobre quem pergunto (login simulado da fase 4) ---------- */
const ROLES = { employee: "funcionário", manager: "gestor", hr: "RH" };
function fillSelect(select, people, selected) {
  select.replaceChildren(...people.map((p) => {
    const option = document.createElement("option");
    option.value = p.id;
    option.textContent = p.role ? `${p.name} (${ROLES[p.role] || p.role})` : p.name;
    option.selected = p.id === selected;
    return option;
  }));
}
async function loadWho() {
  const demo = await (await fetch("/v1/demo-users")).json();
  if (!demo.some((u) => u.id === userId)) userId = demo[0].id;
  localStorage.setItem(USER_KEY, userId);
  fillSelect($("user-select"), demo, userId);
  const visible = await (await fetch("/v1/employees", { headers: headers() })).json();
  subjectId = sessionStorage.getItem("lana.subject") || userId;
  if (!visible.some((e) => e.id === subjectId)) subjectId = userId;
  fillSelect($("subject-select"), visible, subjectId);
}
async function switchWho(change) {
  // A conversa é de um usuário e de um assunto: trocar qualquer um começa outra.
  controller?.abort();
  if (sessionId) await fetch(`/v1/chat/${sessionId}`, { method: "DELETE", headers: headers() }).catch(() => {});
  setSession(null);
  change();
  location.reload();
}
$("user-select").addEventListener("change", (e) => switchWho(() => {
  localStorage.setItem(USER_KEY, e.target.value);
  sessionStorage.removeItem("lana.subject");
}));
$("subject-select").addEventListener("change", (e) => switchWho(() => sessionStorage.setItem("lana.subject", e.target.value)));

loadWho().then(restoreHistory).finally(() => input.focus());

"use strict";

const $ = (id) => document.getElementById(id);
const chat = $("chat"), form = $("form"), entrada = $("entrada"), enviar = $("enviar");
const AJUSTES = "lana.ajustes";
let controlador = null; // AbortController da resposta em andamento

/* ---------- Ajustes (persistidos no navegador) ---------- */
const padrao = { temperatura: 0.7, system: "", stream: true };
const ajustes = { ...padrao, ...JSON.parse(localStorage.getItem(AJUSTES) || "{}") };
function salvarAjustes() { localStorage.setItem(AJUSTES, JSON.stringify(ajustes)); }
function pintarAjustes() {
  $("temperatura").value = ajustes.temperatura;
  $("temp-valor").textContent = Number(ajustes.temperatura).toFixed(1);
  $("system").value = ajustes.system;
  $("stream").checked = ajustes.stream;
}
$("temperatura").addEventListener("input", (e) => {
  ajustes.temperatura = Number(e.target.value);
  $("temp-valor").textContent = ajustes.temperatura.toFixed(1);
  salvarAjustes();
});
$("system").addEventListener("input", (e) => { ajustes.system = e.target.value; salvarAjustes(); });
$("stream").addEventListener("change", (e) => { ajustes.stream = e.target.checked; salvarAjustes(); });
$("abrir-ajustes").addEventListener("click", () => $("ajustes").showModal());
pintarAjustes();

/* ---------- Renderização segura (texto escapado; só **negrito**, `código` e listas) ---------- */
function escapar(t) {
  return t.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function inline(t) {
  return escapar(t)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*(?!\s)([^*]+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}
function markdown(texto) {
  const blocos = [];
  let lista = [];
  const fecharLista = () => { if (lista.length) { blocos.push(`<ul>${lista.join("")}</ul>`); lista = []; } };
  for (const linha of texto.split("\n")) {
    const item = linha.match(/^\s*(?:[-*]|\d+\.)\s+(.*)$/);
    if (item) { lista.push(`<li>${inline(item[1])}</li>`); continue; }
    fecharLista();
    const titulo = linha.match(/^\s{0,3}#{1,6}\s+(.*)$/);
    if (titulo) blocos.push(`<h4>${inline(titulo[1])}</h4>`);
    else if (/^\s*([-*_])\1{2,}\s*$/.test(linha)) blocos.push("<hr>");
    else if (linha.trim()) blocos.push(`<p>${inline(linha)}</p>`);
  }
  fecharLista();
  return blocos.join("");
}

/* ---------- Mensagens ---------- */
function rolar() { chat.scrollTop = chat.scrollHeight; }
function mensagem(tipo, texto = "") {
  $("vazio")?.remove();
  const el = document.createElement("div");
  el.className = `msg ${tipo}`;
  if (tipo === "user") el.textContent = texto;
  else if (texto) el.innerHTML = markdown(texto);
  chat.appendChild(el);
  rolar();
  return el;
}
function digitando(el) { el.innerHTML = '<span class="typing" aria-label="Lana está digitando"><i></i><i></i><i></i></span>'; }
function erro(el, texto) { el.className = "msg bot erro"; el.textContent = texto; }

/* ---------- Chamadas à API ---------- */
function corpo(pergunta) {
  const c = { pergunta, temperatura: ajustes.temperatura };
  if (ajustes.system.trim()) c.system = ajustes.system.trim();
  return JSON.stringify(c);
}
const CABECALHOS = { "Content-Type": "application/json" };

async function respostaCompleta(pergunta, el, sinal) {
  const r = await fetch("/v1/perguntar", { method: "POST", headers: CABECALHOS, body: corpo(pergunta), signal: sinal });
  if (!r.ok) throw new Error(r.status === 502 ? "O provedor do modelo falhou. Tente de novo." : `Erro ${r.status}`);
  const d = await r.json();
  el.innerHTML = d.texto ? markdown(d.texto) : "<p><em>(resposta vazia)</em></p>";
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.textContent = `${d.modelo} · ${d.tokens_total} tokens · ${d.latencia_s.toFixed(2)}s · ${d.motivo_parada}`;
  el.appendChild(meta);
}

async function respostaStream(pergunta, el, sinal) {
  const r = await fetch("/v1/perguntar/stream", { method: "POST", headers: CABECALHOS, body: corpo(pergunta), signal: sinal });
  if (!r.ok) throw new Error(`Erro ${r.status}`);
  const leitor = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "", texto = "";
  for (;;) {
    const { value, done } = await leitor.read();
    if (done) break;
    buffer += value;
    const eventos = buffer.split("\n\n");
    buffer = eventos.pop();
    for (const ev of eventos) {
      const tipo = (ev.match(/^event: (.*)$/m) || [])[1];
      const dados = (ev.match(/^data: (.*)$/m) || [])[1];
      if (tipo === "erro") throw new Error("O provedor do modelo falhou. Tente de novo.");
      if (tipo || !dados) continue;
      texto += JSON.parse(dados).texto;
      el.innerHTML = markdown(texto);
      rolar();
    }
  }
  if (!texto) el.innerHTML = "<p><em>(resposta vazia)</em></p>";
}

/* ---------- Envio ---------- */
function ocupado(sim) {
  enviar.textContent = sim ? "Parar" : "Enviar";
  enviar.classList.toggle("primary", !sim);
}
async function perguntar(pergunta) {
  mensagem("user", pergunta);
  const el = mensagem("bot");
  digitando(el);
  controlador = new AbortController();
  ocupado(true);
  try {
    await (ajustes.stream ? respostaStream : respostaCompleta)(pergunta, el, controlador.signal);
  } catch (e) {
    if (e.name === "AbortError") { if (el.querySelector(".typing")) el.remove(); }
    else erro(el, e.message || "Falha de rede.");
  } finally {
    controlador = null;
    ocupado(false);
    entrada.focus();
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  if (controlador) { controlador.abort(); return; }
  const pergunta = entrada.value.trim();
  if (!pergunta) return;
  entrada.value = "";
  crescer();
  perguntar(pergunta);
});
entrada.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
});
function crescer() { entrada.style.height = "auto"; entrada.style.height = `${Math.min(entrada.scrollHeight, 160)}px`; }
entrada.addEventListener("input", crescer);
document.querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => perguntar(c.textContent)));
$("novo").addEventListener("click", () => { controlador?.abort(); location.reload(); });
entrada.focus();

"use strict";

const chat = document.querySelector("#chat");
const welcome = document.querySelector("#welcome");
const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const consent = document.querySelector("#consent");
const send = document.querySelector("#send");
const clear = document.querySelector("#clear");
const formStatus = document.querySelector("#form-status");
const storageKey = "interview-archive-chat-v1";
let turns = [];

try {
  const saved = JSON.parse(sessionStorage.getItem(storageKey) || "[]");
  if (Array.isArray(saved)) turns = saved;
} catch {
  // Chat remains available when session storage is blocked.
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function inline(node, line) {
  for (const part of line.split(/(\x60[^\x60]+\x60|\*\*[^*]+\*\*)/)) {
    if (part.startsWith("\x60") && part.endsWith("\x60") && part.length > 2) {
      node.append(element("code", part.slice(1, -1)));
    } else if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      node.append(element("strong", part.slice(2, -2)));
    } else {
      node.append(document.createTextNode(part));
    }
  }
}

function markdown(node, text) {
  let list = null;
  let code = null;
  for (const line of text.split("\n")) {
    if (/^\s*\x60{3}/.test(line)) {
      if (code !== null) {
        const pre = element("pre");
        pre.append(element("code", code.join("\n")));
        node.append(pre);
        code = null;
      } else {
        code = [];
      }
      list = null;
      continue;
    }
    if (code !== null) {
      code.push(line);
      continue;
    }
    const item = line.match(/^\s*([-*]|\d+\.)\s+(.+)$/);
    if (item) {
      const tag = item[1].endsWith(".") ? "ol" : "ul";
      if (list?.localName !== tag) {
        list = element(tag);
        node.append(list);
      }
      const li = element("li");
      inline(li, item[2]);
      list.append(li);
    } else {
      list = null;
      if (!line.trim()) continue;
      const heading = line.match(/^#{1,6}\s+(.+)$/);
      const block = element(heading ? "h2" : "p");
      inline(block, heading ? heading[1] : line);
      node.append(block);
    }
  }
  if (code !== null) {
    const pre = element("pre");
    pre.append(element("code", code.join("\n")));
    node.append(pre);
  }
}

function showAnswer(node, reply) {
  node.replaceChildren();
  node.classList.remove("pending");
  if (reply.error) {
    node.classList.add("error");
    node.append(element("p", reply.error));
    return;
  }

  const citations = new Map();
  if (reply.sources.length) {
    const panel = element("details", undefined, "sources");
    panel.append(element("summary", "Sources (" + reply.sources.length + ")"));
    for (const source of reply.sources) {
      const entry = element("details");
      const label = [source.id, source.company, source.year, source.role,
        source.page_number == null ? null : "Page " + source.page_number].filter(Boolean);
      entry.append(element("summary", label.join(" · ")));
      if (source.source) entry.append(element("p", source.source, "filename"));
      entry.append(element("blockquote", source.excerpt));
      panel.append(entry);
      citations.set(source.id, { entry, panel });
    }
  }
  if (!reply.claims.length) markdown(node, reply.answer);
  for (const claim of reply.claims) {
    markdown(node, claim.text);
    const links = element("div", undefined, "citations");
    for (const id of claim.source_ids) {
      if (!citations.has(id)) continue;
      const button = element("button", id);
      button.type = "button";
      button.setAttribute("aria-label", "Show source " + id);
      button.addEventListener("click", () => {
        const { entry, panel } = citations.get(id);
        panel.open = true;
        entry.open = true;
        entry.querySelector("summary").focus();
      });
      links.append(button);
    }
    node.append(links);
  }
  if (reply.limitations.length) {
    const limitations = element("ul", undefined, "limitations");
    for (const item of reply.limitations) limitations.append(element("li", item));
    node.append(limitations);
  }
  if (reply.sources.length) node.append(citations.values().next().value.panel);
}

function storeTurns() {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(turns.slice(-25)));
  } catch {
    // In-memory messages still display.
  }
}

function renderTurn(turn) {
  welcome.hidden = true;
  const user = element("div", turn.question, "message user");
  user.setAttribute("aria-label", "Your question");
  const assistant = element("article", "Checking interview reports…", "message assistant pending");
  assistant.setAttribute("aria-label", "Archive answer");
  chat.append(user, assistant);
  if (turn.reply) showAnswer(assistant, turn.reply);
  chat.scrollTop = chat.scrollHeight;
  return assistant;
}

for (const turn of turns) renderTurn(turn);
for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    question.value = button.dataset.example;
    question.focus();
  });
}
clear.addEventListener("click", () => {
  turns = [];
  storeTurns();
  chat.replaceChildren(welcome);
  welcome.hidden = false;
  formStatus.hidden = true;
  question.focus();
});

question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || send.disabled) return;
  formStatus.hidden = true;
  if (!consent.checked) {
    formStatus.textContent = "Allow NVIDIA to process the question before sending.";
    formStatus.hidden = false;
    consent.focus();
    return;
  }

  const turn = { question: text };
  turns.push(turn);
  const assistant = renderTurn(turn);
  question.value = "";
  send.disabled = true;
  clear.disabled = true;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: text, cloud_consent: true }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || "The request could not be completed.");
    turn.reply = data;
  } catch (error) {
    turn.reply = { error: error instanceof TypeError
      ? "Could not reach the local application. Check that Flask is running."
      : error.message };
    if (!question.value) question.value = text;
  } finally {
    showAnswer(assistant, turn.reply);
    storeTurns();
    send.disabled = false;
    clear.disabled = false;
    chat.scrollTop = chat.scrollHeight;
    question.focus();
  }
});

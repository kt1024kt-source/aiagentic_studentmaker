const body = document.body;
const isFull = body.dataset.aiFull === "1";
const fab = document.getElementById("ai-fab");
const panel = document.getElementById("ai-panel");
const messages = document.getElementById("ai-messages");
const form = document.getElementById("ai-form");
const statusBox = document.getElementById("ai-status");
const history = [];

function openPanel() {
  panel.hidden = false;
  fab.hidden = true;
  form.elements.message.focus();
}

function closePanel() {
  panel.hidden = true;
  fab.hidden = false;
}

if (isFull) {
  panel.classList.add("full");
  panel.hidden = false;
  fab.hidden = true;
  document.querySelector(".ai-head #ai-close").hidden = true;
} else {
  fab.addEventListener("click", openPanel);
  document.getElementById("ai-close").addEventListener("click", closePanel);
}

function addBubble(role, text) {
  const div = document.createElement("div");
  div.className = `bubble ${role}`;
  div.textContent = text;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
  return div;
}

function addSources(sources) {
  if (!sources.length) return;
  const details = document.createElement("details");
  details.className = "sources";
  const summary = document.createElement("summary");
  summary.textContent = "참조한 데이터";
  const list = document.createElement("ul");
  sources.forEach((source) => {
    const li = document.createElement("li");
    li.textContent = source;
    list.appendChild(li);
  });
  details.append(summary, list);
  messages.appendChild(details);
}

function addProposal(proposal) {
  const card = document.createElement("div");
  card.className = "proposal";
  const title = document.createElement("div");
  title.className = "proposal-title";
  const body = document.createElement("div");
  body.className = "proposal-body";
  const actions = document.createElement("div");
  actions.className = "actions";

  if (proposal.kind === "assignment") {
    title.textContent = `과제 등록 제안: ${proposal.title}`;
    body.textContent = `마감 ${proposal.due} · 체크리스트 ${proposal.task_count}개`;
  } else {
    title.textContent = `작업 일정 제안: ${proposal.title}`;
    body.textContent = proposal.blocks.map((b) => `${b.label} ${b.title}`).join("\n");
    body.style.whiteSpace = "pre-line";
  }

  const apply = document.createElement("button");
  apply.type = "button";
  apply.className = "btn primary";
  apply.textContent = "반영";
  const ignore = document.createElement("button");
  ignore.type = "button";
  ignore.className = "btn";
  ignore.textContent = "무시";

  apply.addEventListener("click", async () => {
    apply.disabled = true;
    try {
      if (proposal.kind === "assignment") {
        const res = await fetch("/api/assignments", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(proposal.payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);
      } else {
        const blocks = proposal.blocks.map((b) => ({ task_id: b.task_id, start: b.start, end: b.end }));
        const res = await fetch(`/api/assignments/${proposal.assignment_id}/plan/apply`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ blocks }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);
      }
      await feedback(proposal, true);
      card.classList.add("done");
      actions.textContent = "반영했습니다.";
    } catch (error) {
      apply.disabled = false;
      statusBox.textContent = error.message;
    }
  });

  ignore.addEventListener("click", async () => {
    await feedback(proposal, false);
    card.classList.add("done");
    actions.textContent = "무시했습니다.";
  });

  actions.append(ignore, apply);
  card.append(title, body, actions);
  messages.appendChild(card);
}

async function feedback(proposal, approved) {
  const title = proposal.title;
  await fetch("/api/ai/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind: proposal.kind, title, approved }),
  });
}

async function send(text) {
  statusBox.textContent = "";
  addBubble("user", text);
  history.push({ role: "user", text });
  const pending = addBubble("model pending", "생각 중...");

  try {
    const res = await fetch("/api/ai/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history.slice(-10) }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error ?? "답변을 받지 못했습니다.");

    pending.remove();
    addBubble("model", data.reply);
    history.push({ role: "model", text: data.reply });
    addSources(data.sources);
    data.proposals.forEach(addProposal);
  } catch (error) {
    pending.remove();
    history.pop();
    statusBox.textContent = error.message;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = form.elements.message.value.trim();
  if (!text) return;
  form.elements.message.value = "";
  send(text);
});

document.querySelectorAll(".ai-suggest .chip").forEach((chip) => {
  chip.addEventListener("click", () => send(chip.dataset.q));
});

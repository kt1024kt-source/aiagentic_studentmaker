const planner = document.getElementById("planner");
const assignmentId = planner.dataset.assignmentId;
const plannerError = document.getElementById("planner-error");
const proposal = document.getElementById("proposal");
const proposalList = document.getElementById("proposal-list");
const reasonList = document.getElementById("reason-list");

let currentBlocks = [];

async function call(url, method = "POST", body) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = res.status === 204 ? null : await res.json();
  if (!res.ok) throw new Error(data?.error ?? "요청에 실패했습니다.");
  return data;
}

function renderProposal(plan) {
  currentBlocks = plan.blocks;
  proposalList.innerHTML = "";
  reasonList.innerHTML = "";

  // AI 설명이 있으면 먼저 보여 주고, 계산 근거는 아래에 함께 둔다
  if (plan.explanation) {
    const summary = document.createElement("li");
    summary.innerHTML = "<strong>AI 설명</strong>";
    reasonList.appendChild(summary);
    [plan.explanation.summary, ...plan.explanation.reasons].forEach((text) => {
      const li = document.createElement("li");
      li.textContent = text;
      reasonList.appendChild(li);
    });
    const divider = document.createElement("li");
    divider.innerHTML = "<strong>계산 근거</strong>";
    reasonList.appendChild(divider);
  }

  if (!plan.blocks.length) {
    const li = document.createElement("li");
    li.textContent = "배치할 빈 시간이 없습니다.";
    proposalList.appendChild(li);
  }

  plan.blocks.forEach((block, index) => {
    const li = document.createElement("li");
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = true;
    box.dataset.index = index;
    label.append(box, ` ${block.label} · ${block.title} (${block.minutes}분)`);
    li.appendChild(label);
    proposalList.appendChild(li);
  });

  plan.reasons.forEach((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    reasonList.appendChild(li);
  });

  plan.shortfall.forEach((item) => {
    const li = document.createElement("li");
    li.className = "warn";
    li.textContent = `「${item.title}」 ${item.minutes}분이 모자랍니다.`;
    reasonList.appendChild(li);
  });

  proposal.hidden = false;
}

document.getElementById("plan-btn").addEventListener("click", async () => {
  plannerError.textContent = "";
  try {
    const plan = await call(`/api/assignments/${assignmentId}/plan`);
    renderProposal(plan);
  } catch (error) {
    plannerError.textContent = error.message;
  }
});

document.getElementById("apply-btn").addEventListener("click", async () => {
  const chosen = [...proposalList.querySelectorAll("input:checked")].map((box) => {
    const block = currentBlocks[Number(box.dataset.index)];
    return { task_id: block.task_id, start: block.start, end: block.end };
  });
  try {
    await call(`/api/assignments/${assignmentId}/plan/apply`, "POST", { blocks: chosen });
    window.location.reload();
  } catch (error) {
    plannerError.textContent = error.message;
  }
});

// 작업 블록 완료 체크
document.querySelectorAll(".block-done").forEach((box) => {
  box.addEventListener("change", async () => {
    const row = box.closest(".block-row");
    try {
      await call(`/api/work-blocks/${row.dataset.blockId}`, "PATCH", { done: box.checked });
      row.classList.toggle("done", box.checked);
    } catch (error) {
      box.checked = !box.checked;
      plannerError.textContent = error.message;
    }
  });
});

document.getElementById("clear-btn").addEventListener("click", async () => {
  if (!confirm("추천으로 잡아 둔 작업 블록을 모두 지울까요?")) return;
  try {
    await call(`/api/assignments/${assignmentId}/work-blocks`, "DELETE");
    window.location.reload();
  } catch (error) {
    plannerError.textContent = error.message;
  }
});

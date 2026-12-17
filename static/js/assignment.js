const checklist = document.getElementById("checklist");
const assignmentId = checklist.dataset.assignmentId;
const list = checklist.querySelector(".task-list");
const errorBox = document.getElementById("task-error");

async function api(url, options = {}) {
  const res = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json" },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const body = res.status === 204 ? null : await res.json();
  if (!res.ok) throw new Error(body?.error ?? "저장에 실패했습니다.");
  return body;
}

function showError(error) {
  errorBox.textContent = error.message;
}

function updateProgress() {
  const items = [...list.querySelectorAll(".task")];
  const done = items.filter((item) => item.querySelector(".task-done").checked).length;
  const total = items.length;
  const percent = total ? Math.round((done * 100) / total) : 0;
  document.getElementById("progress-text").textContent = `${percent}%`;
  document.getElementById("progress-count").textContent = `(${done}/${total})`;
  document.getElementById("progress-bar").style.width = `${percent}%`;
}

list.addEventListener("change", async (event) => {
  const item = event.target.closest(".task");
  const taskId = item.dataset.taskId;
  try {
    if (event.target.classList.contains("task-done")) {
      await api(`/api/tasks/${taskId}`, { method: "PUT", body: { done: event.target.checked } });
      item.classList.toggle("done", event.target.checked);
      updateProgress();
    } else if (event.target.classList.contains("task-title")) {
      await api(`/api/tasks/${taskId}`, { method: "PUT", body: { title: event.target.value } });
    } else if (event.target.classList.contains("task-minutes")) {
      await api(`/api/tasks/${taskId}`, {
        method: "PUT",
        body: { estimated_minutes: Number(event.target.value) },
      });
    }
    errorBox.textContent = "";
  } catch (error) {
    showError(error);
  }
});

list.addEventListener("click", async (event) => {
  if (!event.target.classList.contains("task-delete")) return;
  const item = event.target.closest(".task");
  try {
    await api(`/api/tasks/${item.dataset.taskId}`, { method: "DELETE" });
    item.remove();
    updateProgress();
  } catch (error) {
    showError(error);
  }
});

document.getElementById("task-add").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  try {
    // 항목을 추가하면 서버 상태(순서·진행률)를 다시 맞추기 위해 새로 불러온다
    await api(`/api/assignments/${assignmentId}/tasks`, {
      method: "POST",
      body: {
        title: form.elements.title.value,
        estimated_minutes: Number(form.elements.estimated_minutes.value),
      },
    });
    window.location.reload();
  } catch (error) {
    showError(error);
  }
});

let dragging = null;

list.addEventListener("dragstart", (event) => {
  dragging = event.target.closest(".task");
  dragging.classList.add("dragging");
});

list.addEventListener("dragover", (event) => {
  event.preventDefault();
  const target = event.target.closest(".task");
  if (!dragging || !target || target === dragging) return;
  const rect = target.getBoundingClientRect();
  const after = event.clientY > rect.top + rect.height / 2;
  list.insertBefore(dragging, after ? target.nextSibling : target);
});

list.addEventListener("dragend", async () => {
  if (!dragging) return;
  dragging.classList.remove("dragging");
  dragging = null;
  const ids = [...list.querySelectorAll(".task")].map((item) => Number(item.dataset.taskId));
  try {
    await api(`/api/assignments/${assignmentId}/tasks/order`, { method: "PUT", body: { ids } });
    errorBox.textContent = "";
  } catch (error) {
    showError(error);
  }
});
